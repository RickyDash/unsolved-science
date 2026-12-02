"""Validate a fixed camera chair-rise timer against clinician-timed final attempts."""
import argparse
from collections import defaultdict
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import savgol_filter
import xlrd

from source import ROOT, verified_archive


FPS = 30
MAPS = ("literal", "named", "eight")
CLIP = re.compile(r"Pt(\d+)_(PD|C)_n_(\d+)\.csv$")
WINDOWS = ("aligned", "whole_clip")


def one_member(bundle, suffix):
    hits = [p for p in bundle.namelist() if p.endswith(suffix) and "__MACOSX" not in p]
    assert len(hits) == 1, suffix
    return hits[0]


def reference(bundle):
    member = one_member(bundle, "STS_human_labels/SitToStand_human_labels.xls")
    sheet = xlrd.open_workbook(file_contents=bundle.read(member)).sheet_by_index(0)
    header = sheet.row_values(0)
    names = ["Participant ID number", "PD_or_C", "Transition ID", "sts_final_attempt_duration"]
    fields = [header.index(name) for name in names]
    out = {}
    for row in range(1, sheet.nrows):
        person, cohort, event, seconds = [sheet.cell_value(row, col) for col in fields]
        key = (int(person), cohort.strip(), int(event))
        assert key not in out and key[1] in ("PD", "C") and seconds > 0
        out[key] = float(seconds)
    return out


def vertical(data, method):
    if method == "eight":
        joints = np.array([0, 15, 16, 17, 18, 1, 2, 5])
        vals = data[:, 2*joints + 3]
        good = vals != 0
        count = good.sum(axis=1)
        trace = np.divide(vals.sum(axis=1), count, where=count > 0, out=np.zeros(len(vals)))
        return trace, count > 0, None
    desired = np.array([2, 1, 5])
    indices = 2*desired + (1 if method == "literal" else 3)
    vals = data[:, indices]
    best = np.argmin((vals == 0).sum(axis=0))
    source_joint = int((indices[best] - 3) // 2)
    return vals[:,best], vals[:,best] != 0, source_joint


def timers(time, trace, good):
    empty = {window: None for window in WINDOWS}
    if 1 - good.mean() > 0.8486 or good.sum() < 2:
        return empty
    grid = time[0] + np.arange(int(np.floor((time[-1]-time[0])*FPS + 1e-6)) + 1) / FPS
    if len(grid) < 13:
        return empty
    upward = -np.interp(grid, time[good], trace[good])
    smooth = median_filter(upward, size=25, mode="nearest")
    speed = savgol_filter(smooth, 11, 1, deriv=1, delta=1/FPS)[5:-5]
    centers = grid[5:-5]
    positive = speed > 1e-8
    out = {}
    for window in WINDOWS:
        eligible = positive.copy()
        if window == "aligned":
            eligible &= (centers >= 2) & (centers <= 6)
        if not eligible.any():
            out[window] = None
            continue
        best = speed[eligible].max()
        # Select the earliest peak for numerical ties on flat or exactly linear runs.
        peak = np.flatnonzero(eligible & (speed >= best - 1e-9))[0]
        left = np.flatnonzero(~positive[:peak])
        right = np.flatnonzero(~positive[peak+1:])
        out[window] = float((peak + right[0] - left[-1]) / FPS) if len(left) and len(right) else None
    return out


def camera_records(bundle):
    gold = reference(bundle)
    records = []
    seen = set()
    for path in sorted(bundle.namelist()):
        if "/STS_2D_skeletons_coarsened/" not in "/" + path:
            continue
        match = CLIP.fullmatch(Path(path).name)
        if match is None or "__MACOSX" in path:
            continue
        identity, cohort, event = match.groups()
        key = int(identity), cohort, int(event)
        assert key in gold and key not in seen
        seen.add(key)
        raw = bundle.read(path)
        assert b"frame number, time (s), x0, y0, x1, y1" in raw.splitlines()[0]
        data = np.loadtxt(io.BytesIO(raw), delimiter=",", comments="#", ndmin=2)
        assert data.shape[1] == 52 and np.isfinite(data).all()
        assert np.all(np.diff(data[:,1]) > 0) and np.all(np.diff(data[:,0]) > 0)
        item = {"person": key[0], "cohort": cohort, "event": key[2], "gold": gold[key], "trace": {}}
        for window in WINDOWS:
            item[window] = {}
        for method in MAPS:
            series, good, joint = vertical(data, method)
            item["trace"][method] = joint
            for window, duration in timers(data[:,1], series, good).items():
                item[window][method] = duration
        records.append(item)
    assert seen == set(gold)
    return records


def refit_median_gain(samples, people, medians, common, named_mae):
    """Retrain the median comparator on each resample, holding out every test copy."""
    assert set(people) == set(medians)
    sampled_values = np.array([medians[p] for p in people])[samples]
    total = np.zeros(len(samples))
    valid = np.ones(len(samples), dtype=bool)
    for i, person in enumerate(people):
        test = samples == i
        weights = test.sum(axis=1)
        train_exists = weights < len(people)
        valid &= train_exists
        use = (weights > 0) & train_exists
        train_values = np.where(test[use], np.nan, sampled_values[use])
        predicted = np.nanmedian(train_values, axis=1)
        observed = np.array([r["gold"] for r in common[person]])
        error = np.mean(abs(predicted[:, None] - observed), axis=1)
        total[use] += weights[use] * (error - named_mae[i])
    return np.percentile(total[valid]/len(people), [2.5,97.5]).tolist(), int(valid.sum())


def common_result(group, window, methods):
    per_person = defaultdict(list)
    for row in group:
        if all(row[window][method] is not None for method in methods):
            per_person[row["person"]].append(row)
    people = sorted(per_person)
    assert len(people) > 1
    manual_median = {p: np.median([r["gold"] for r in group if r["person"] == p])
                     for p in sorted({r["person"] for r in group})}
    all_errors = {}
    for method in (*methods, "held_out_median"):
        absolute, signed = [], []
        for person in people:
            baseline = np.median([value for p,value in manual_median.items() if p != person])
            errors = [(baseline if method == "held_out_median" else row[window][method]) - row["gold"]
                      for row in per_person[person]]
            absolute.append(np.mean(np.abs(errors)))
            signed.append(np.mean(errors))
        all_errors[method] = (np.array(absolute), np.array(signed))
    gain = all_errors["literal"][0] - all_errors["named"][0]
    baseline_gain = all_errors["held_out_median"][0] - all_errors["named"][0]
    rng = np.random.Generator(np.random.PCG64(10044))
    samples = rng.integers(0, len(gain), size=(20_000, len(gain)))
    baseline_interval, valid_draws = refit_median_gain(
        samples, people, manual_median, per_person, all_errors["named"][0])
    deleted = [(gain.sum()-g)/(len(gain)-1) for g in gain]
    rows = [r for p in people for r in per_person[p]]
    timing_changes = [abs(r[window]["literal"] - r[window]["named"]) for r in rows]
    return {
        "people": len(people), "paired_episodes": len(rows),
        "episodes_with_different_timing": sum(delta > 0.5/FPS for delta in timing_changes),
        "absolute_timing_change_median_p90_seconds": np.percentile(timing_changes, [50,90]).tolist(),
        "episodes_selecting_different_joint": sum(r["trace"]["literal"] != r["trace"]["named"] for r in rows),
        "errors_seconds": {m: {"mae": float(abs_error.mean()), "signed": float(signed.mean())}
                           for m,(abs_error,signed) in all_errors.items()},
        "mae_gain_seconds": float(gain.mean()),
        "gain_percentile_95": np.percentile(gain[samples].mean(axis=1), [2.5,97.5]).tolist(),
        "gain_over_held_out_median_seconds": float(baseline_gain.mean()),
        "gain_over_held_out_median_percentile_95": baseline_interval,
        "refitted_median_valid_draws": valid_draws,
        "delete_one_gain_range": [float(min(deleted)), float(max(deleted))],
    }


def summarise(records):
    report = {}
    for cohort in ("PD", "C"):
        group = [r for r in records if r["cohort"] == cohort]
        report[cohort] = {"people": len({r["person"] for r in group}), "labeled_episodes": len(group)}
        for window in WINDOWS:
            report[cohort][window] = {
                "timed_episodes": {m: sum(r[window][m] is not None for r in group) for m in MAPS},
                "shoulder_comparison": common_result(group, window, ("literal", "named")),
                "three_way_comparison": common_result(group, window, MAPS),
            }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / ".data" / "remap-open.zip")
    parser.add_argument("--out", type=Path, default=ROOT / "result.json")
    args = parser.parse_args()
    with ZipFile(verified_archive(args.archive)) as bundle:
        results = summarise(camera_records(bundle))
    args.out.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
