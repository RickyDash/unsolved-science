"""Does automatic headband scoring track between-night changes in recorded wake?"""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from sources import label_files

SEED = 20772
N_BOOT = 10_000


@dataclass(frozen=True)
class Night:
    index: int
    start: datetime
    # Columns represent automatic and expert-corrected scoring, respectively.
    wake_percent: np.ndarray
    wake_minutes: np.ndarray
    error_range: tuple
    matched_length: bool


def read_nights(files):
    people = defaultdict(list)
    table = np.zeros((6, 6), dtype=np.int64)
    counts = Counter()
    mismatches = []
    for path in files:
        data = loadmat(path, squeeze_me=True)
        automatic = np.asarray(data["dreem_label"])
        expert = np.asarray(data["expert_label"])
        if automatic.ndim != 1 or expert.ndim != 1:
            raise ValueError(f"Expected stage vectors in {path}")
        if any(a.dtype.kind not in "ui" or a.min() < 0 or a.max() > 5 for a in (automatic, expert)):
            raise ValueError(f"Unrecognized stage values in {path}")
        matched = len(automatic) == len(expert)
        if matched:
            np.add.at(table, (automatic, expert), 1)
        else:
            mismatches.append([len(automatic), len(expert)])
            n_common = min(len(automatic), len(expert))
            automatic, expert = automatic[:n_common], expert[:n_common]
        known = (automatic < 5) & (expert < 5)
        n_epochs = len(automatic)
        if not known.any():
            raise ValueError(f"No jointly classified epochs in {path}")
        awake = np.array([(a[known] == 0).sum() for a in (automatic, expert)])
        lo = ((automatic == 0).sum() - ((expert == 0) | (expert == 5)).sum()) * 100 / n_epochs
        hi = (((automatic == 0) | (automatic == 5)).sum() - (expert == 0).sum()) * 100 / n_epochs
        if matched:
            counts["same_wake_count_nights"] += int(awake[0] == awake[1])
            counts["same_binary_sequence_nights_on_common_epochs"] += int(np.array_equal(automatic[known] == 0, expert[known] == 0))
            counts["same_full_stage_sequence_nights"] += int(np.array_equal(automatic, expert))
            counts["nights_with_any_unknown"] += int(not known.all())
        start = datetime.strptime(str(data["recStart"]), "%Y-%m-%d %H:%M:%S")
        people[path.parent.parent.name].append(
            Night(int(path.parent.name), start, awake * 100 / known.sum(), awake * 0.5, (lo, hi), matched)
        )
    for nights in people.values():
        nights.sort(key=lambda n: n.index)
    return people, table, counts, sorted(mismatches)


def choose_pairs(nights, mode):
    if mode == "all":
        pairs = list(combinations(nights, 2))
    elif mode == "first_last":
        pairs = [(nights[0], nights[-1])]
    else:
        pairs = list(zip(nights, nights[1:]))
    if mode != "shared_prefix":
        pairs = [(a, b) for a, b in pairs if a.matched_length and b.matched_length]
    if mode == "overnight_day":
        # Noon to noon groups post-midnight starts with their preceding evening.
        def sleep_date(night):
            return (night.start - timedelta(hours=12)).date()
        pairs = [(a, b) for a, b in pairs if (sleep_date(b) - sleep_date(a)).days == 1]
    return pairs


def summarize(pairs_by_person, field, bootstrap=False):
    groups = [np.array([getattr(b, field) - getattr(a, field) for a, b in pairs])
              for pairs in pairs_by_person if pairs]
    if not groups:
        raise ValueError("No participant has a pair for this analysis.")
    person_mse = []
    person_mae = []
    device_power = []
    signs = Counter()
    for changes in groups:
        device, expert = changes.T
        error = device - expert
        person_mse.append([np.mean(error ** 2), np.mean(expert ** 2)])
        device_power.append(np.mean(device ** 2))
        person_mae.append(np.mean(abs(error)))
        for a, b in zip(device, expert):
            if a == 0 or b == 0:
                name = "both_tied" if a == 0 and b == 0 else ("device_tied" if a == 0 else "expert_tied")
            else:
                name = "same" if np.sign(a) == np.sign(b) else "opposite"
            signs[name] += 1
    person_mse = np.array(person_mse)
    device_rmse, constant_rmse = np.sqrt(person_mse.mean(axis=0))
    rms_device_change = float(np.sqrt(np.mean(device_power)))
    squared_error_advantage = constant_rmse ** 2 - device_rmse ** 2
    out = {
        "rms_device_change": rms_device_change,
        "reference_perturbation_radius": squared_error_advantage / (2 * rms_device_change),
        "people": len(groups), "pairs": sum(map(len, groups)),
        "device_rmse": device_rmse, "zero_change_rmse": constant_rmse,
        "rmse_improvement": constant_rmse - device_rmse, "mae": float(np.mean(person_mae)),
        "direction_pairs": dict(sorted(signs.items())),
    }
    if bootstrap:
        samples = np.random.default_rng(SEED).integers(len(groups), size=(N_BOOT, len(groups)))
        values = np.sqrt(person_mse[samples].mean(axis=1))
        for key, sample in [("device_rmse", values[:, 0]), ("zero_change_rmse", values[:, 1]),
                            ("rmse_improvement", values[:, 1] - values[:, 0])]:
            out[key + "_interval95"] = np.quantile(sample, [0.025, 0.975]).tolist()
    return out


def all_epoch_bounds(groups):
    ms = []
    for pairs in groups:
        extrema = []
        for a, b in pairs:
            lo, hi = b.error_range[0] - a.error_range[1], b.error_range[1] - a.error_range[0]
            extrema.append([max(lo, -hi, 0) ** 2, max(abs(lo), abs(hi)) ** 2])
        ms.append(np.mean(extrema, axis=0))
    return np.sqrt(np.mean(ms, axis=0)).tolist()


def analyze(files):
    people, table, counts, mismatches = read_nights(files)
    successive = [choose_pairs(nights, "adjacent") for nights in people.values()]
    gaps = [(b.start - a.start).total_seconds() / 3600 for ns in people.values() for a, b in zip(ns, ns[1:])]
    raw_pairs = [pair for ns in people.values() for pair in zip(ns, ns[1:])]
    sleep_day_gaps = [((b.start - timedelta(hours=12)).date() - (a.start - timedelta(hours=12)).date()).days for a, b in raw_pairs]
    result = {
        "all_successive_record_pairs": len(raw_pairs),
        "successive_pairs_one_stored_sleep_day_apart_before_exclusions": sleep_day_gaps.count(1),
        "stored_sleep_day_gap_median": float(np.median(sleep_day_gaps)),
        "source": "PhysioNet BIDSleep 1.0.1", "people": len(people), "nights": len(files),
        "nights_per_person_histogram": dict(sorted(Counter(map(len, people.values())).items())),
        "unequal_label_lengths_auto_expert": mismatches,
        "equal_length_nights": len(files) - len(mismatches),
        "epochs_in_equal_length_files": int(table.sum()), "epochs_jointly_staged": int(table[:5, :5].sum()),
        "expert_wake_when_automatic_unknown": int(table[5, 0]),
        "automatic_wake_when_expert_unknown": int(table[0, 5]),
        "both_unknown": int(table[5, 5]), "stage_table_auto_rows_expert_columns": table.tolist(),
        **counts, "nonincreasing_start_times_in_index_order": int(sum(gap <= 0 for gap in gaps)),
        "adjacent_start_separation_hours_range": [min(gaps), max(gaps)],
        "all_epoch_change_rmse_outer_bounds_pp": all_epoch_bounds([pairs for pairs in successive if pairs]), "analyses": {},
    }
    for mode in ("adjacent", "all", "first_last", "overnight_day", "shared_prefix"):
        pairs = [choose_pairs(nights, mode) for nights in people.values()]
        result["analyses"][mode] = {field: summarize(pairs, field, mode == "adjacent")
                                     for field in ("wake_percent", "wake_minutes")}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = analyze(label_files(args.data, args.fetch))
    args.out.write_text(json.dumps(output, indent=2, sort_keys=True, allow_nan=False) + "\n")
