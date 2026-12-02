"""Independent DOSE-I readback: master EVENT strings, pandas time join, direct Brier losses."""

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd


def raw_marks(blob):
    stamps, levels = [], []
    # Read the master keyboard event, independently of the numeric MOAAS column used in grades.py.
    for hit in re.finditer(rb"MOAAS([1-5])", blob):
        start = blob.rfind(b"\n", 0, hit.start()) + 1
        stamps.append(blob[start : blob.index(b",", start)].decode())
        levels.append(int(hit[1]))
    times = pd.to_datetime(stamps, format="ISO8601")
    assert times.is_unique and times.is_monotonic_increasing
    return pd.DataFrame({"Time": times, "grade": levels})


def near(marks, features, key, seconds):
    marks = marks.copy()
    marks["lookup"] = marks.Time - pd.Timedelta(seconds=seconds)
    eeg = features[["Time", key]].rename(columns={"Time": "lookup"})
    merged = pd.merge_asof(marks, eeg, on="lookup", tolerance=pd.Timedelta(milliseconds=1100))
    gaps = merged.Time.diff().dt.total_seconds()
    prev = merged.grade.shift()
    change = merged.grade - prev
    measured = merged[key] - merged[key].shift()
    trials = pd.DataFrame(
        {"prev": prev, "y": np.sign(change), "signal": np.sign(measured).fillna(2), "step": change}
    )
    trials = trials[gaps.between(15, 90)].astype(int)
    freq = np.zeros((5, 4, 3), int)
    one_step = np.zeros((4, 2, 4), int)
    for (g, y, s, d), n in trials.value_counts(sort=False).items():
        freq[g - 1, s + 1, y + 1] += n
        if abs(d) == 1:
            category = 3 if s == 2 else 1 + y * s
            one_step[min(g, g + d) - 1, int(d > 0), category] += n
    means = merged.groupby("grade")[key].mean().reindex(range(1, 6)).to_numpy()
    return freq, one_step, np.diff(means), int(merged[key].count())


def source_tables(root):
    series = collections.defaultdict(dict)
    tallies = {}
    meta_match = 0
    aligned = np.zeros(2, dtype=int)
    with (
        ZipFile(root / "pEEG.zip") as f,
        ZipFile(root / "metadata.zip") as met,
        ZipFile(root / "data.zip") as raw,
    ):
        with met.open("metadata/DOSE-I_metadata.csv") as mr:
            meta = pd.read_csv(mr).set_index("ID")
        for name in sorted(raw.namelist()):
            if not name.endswith(".csv"):
                continue
            code = Path(name).stem
            record = int(code.split("-")[-1])
            marks = raw_marks(raw.read(name))
            tallies[record] = (
                marks.grade.value_counts().reindex(range(1, 6), fill_value=0).to_numpy()
            )
            expected = np.nan_to_num(
                meta.loc[record, [f"MOAAS{i}" for i in range(1, 6)]].to_numpy(float), nan=0
            ).astype(int)
            meta_match += int(np.array_equal(expected, tallies[record]))
            with f.open(f"pEEG/pEEG/{code}_pEEG.csv") as eeg:
                table = pd.read_csv(eeg, usecols=["Time", "WSMF30", "WSMF_Klimpel", "MOAAS"])
            table.Time = pd.to_datetime(table.Time, format="ISO8601")
            linked = pd.merge_asof(
                marks,
                table[["Time", "MOAAS"]],
                on="Time",
                direction="forward",
                tolerance=pd.Timedelta(milliseconds=1100),
            )
            aligned += [int(linked.MOAAS.count()), int((linked.grade == linked.MOAAS).sum())]
            for key, seconds in [
                ("WSMF30", 10),
                ("WSMF30", 0),
                ("WSMF30", 20),
                ("WSMF_Klimpel", 10),
            ]:
                series[f"{key}_minus_{seconds}s"][record] = near(marks, table, key, seconds)
    return tallies, series, meta_match, aligned


def loss_table(train, accuracy=False):
    errors = np.empty((2, 5, 4, 3))
    for g in range(5):
        mask = np.array([int(g > 0), 1, int(g < 4)])
        marginal = train[g].sum(axis=0) + mask
        marginal = marginal / marginal.sum()
        for s in range(4):
            cell = train[g, s]
            updated = marginal if s == 3 or cell.sum() == 0 else (cell + mask) / (cell + mask).sum()
            for k, prob in enumerate((marginal, updated)):
                if accuracy:
                    choice = max((1, 0, 2), key=lambda y: prob[y])
                    errors[k, g, s] = np.eye(3)[choice]
                else:
                    errors[k, g, s] = ((np.eye(3) - prob) ** 2).sum(axis=1)
    return errors


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=2.0e-12)


def summarize_directions(m, target):
    close(m.sum(axis=0), target["reversed_tied_concordant_missing"])
    hit = m[:, 2] + m[:, 1] / 2
    valid = m[:, :3].sum(axis=1)
    total = m.sum(axis=1)
    available = valid > 0
    any_pair = total > 0
    close(
        [any_pair.sum(), available.sum()],
        [target["patients_with_pair"], target["patients_with_readout"]],
    )
    score = np.divide(hit, valid, out=np.full(len(hit), np.nan), where=available)
    close(np.nanmean(score), target["mean_person_concordance"])
    close(
        [
            np.mean(hit[any_pair] / total[any_pair]),
            np.mean((hit + m[:, 3])[any_pair] / total[any_pair]),
        ],
        target["all_pair_bounds"],
    )
    return score


def verify_results(values, target, order, bootstrap):
    records = [values[k] for k in order]
    freq, one, means, available = map(np.asarray, zip(*records))
    cut = len(order) * 2 // 3
    train, test = freq[:cut], freq[cut:]
    total = test.sum(axis=(1, 2, 3))
    avg = (test / total[:, None, None, None]).mean(axis=0)
    close([len(train), len(test)], target["records_train_test"])
    close([train.sum(), test.sum()], target["pairs_train_test"])
    close(available[cut:].sum(), target["test_readable_assessments"])
    close(test[:, :, :3].sum(), target["test_signal_pairs"])
    close(test.sum(axis=(0, 1, 2)), target["test_direction_counts_down_stable_up"])
    loss = (loss_table(train.sum(axis=0)) * avg).sum(axis=(1, 2, 3))
    close(
        [*loss, loss[0] - loss[1]],
        [target["brier_baseline"], target["brier_with_eeg"], target["brier_gain"]],
    )
    close(
        (loss_table(train.sum(axis=0), True) * test.sum(axis=0)).sum(axis=(1, 2, 3)) / test.sum(),
        target["modal_pair_accuracy"],
    )
    held = one[cut:]
    score = summarize_directions(held.sum(axis=(1, 2)), target["one_grade"])
    for i, k in enumerate(["down", "up"]):
        summarize_directions(held[:, :, i].sum(axis=1), target["one_grade_by_direction"][k])
    for j, diff in enumerate(means[cut:].T):
        summarize_directions(held[:, j].sum(axis=1), target["one_grade_by_boundary"][j])
        summary = target["grade_mean_order"][j]
        close(
            [np.isfinite(diff).sum(), (diff > 0).sum(), (diff == 0).sum()],
            [summary["graded_patients"], summary["higher"], summary["tied"]],
        )
    if bootstrap:
        rng = np.random.Generator(np.random.PCG64(10043))
        n = 5000
        draw_t = rng.choice(len(train), size=(n, len(train)), replace=True)
        draw_v = rng.choice(len(test), size=(n, len(test)), replace=True)
        weights = test / total[:, None, None, None]
        gains = []
        for t, v in zip(draw_t, draw_v):
            a, b = loss_table(np.tensordot(np.bincount(t, minlength=len(train)), train, axes=1))
            per_person = (weights * (a - b)).sum(axis=(1, 2, 3))
            gains.append(per_person[v].mean())
        close(np.percentile(gains, [2.5, 97.5]), target["brier_gain_refit_95"])
        close(
            np.percentile(np.nanmean(score[draw_v], axis=1), [2.5, 97.5]),
            target["one_grade"]["concordance_95"],
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("result", type=Path)
    a = p.parse_args()
    saved = json.loads(a.result.read_text())
    counts, series, meta_match, aligned = source_tables(a.cache)
    ids = sorted(
        counts,
        key=lambda i: hashlib.sha256(("DOSE-I-ordinal-v1|" + str(i).zfill(3)).encode()).hexdigest(),
    )
    audit = saved["assessment_audit"]
    arr = np.array([counts[i] for i in ids])
    close(arr.sum(axis=0), audit["raw_by_grade"])
    close(arr.sum(), audit["raw_markers"])
    close(arr[len(ids) * 2 // 3 :].sum(), audit["heldout_raw_markers"])
    close(meta_match, audit["records_matching_all_metadata_grade_counts"])
    close(aligned, audit["aligned_grade_available_matches_on_next_grid_row"])
    assert len(ids) == 171
    for key, values in series.items():
        verify_results(values, saved["results"][key], ids, key == "WSMF30_minus_10s")
    print(
        "Verified 171 master-event streams, time joins, four configurations, predictions, direction scores, and both bootstrap intervals."
    )


if __name__ == "__main__":
    main()
