"""Check WSMF against successive recorded bedside grades in the DOSE-I archive."""

import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zipfile import ZipFile

import numpy as np

ARCHIVE = "https://zenodo.org/records/18483292/files/"
MD5 = {
    "data.zip": "beb566c4050347ec5a935eaaff11a851",
    "pEEG.zip": "3c94abf259adac9f5d84fefd7d589933",
    "metadata.zip": "3eaccc9f381035c440d86fc212c4d38f",
}
SPECS = [("WSMF30", 10), ("WSMF30", 0), ("WSMF30", 20), ("WSMF_Klimpel", 10)]
SEED = 10043
N_BOOT = 5000
MILLISECOND = timedelta(milliseconds=1)
ORIGIN = datetime(2022, 1, 1)
POSSIBLE = np.ones((5, 3), dtype=float)
POSSIBLE[0, 0] = POSSIBLE[4, 2] = 0


def sources(root, fetch):
    root.mkdir(parents=True, exist_ok=True)
    digest = {}
    for name, expected in MD5.items():
        path = root / name
        if fetch and not path.exists():
            temporary = path.with_suffix(".zip.partial")
            with (
                urllib.request.urlopen(ARCHIVE + name, timeout=150) as response,
                temporary.open("wb") as output,
            ):
                shutil.copyfileobj(response, output)
            with temporary.open("rb") as file:
                if hashlib.file_digest(file, "md5").hexdigest() != expected:
                    raise ValueError(f"Incomplete or changed download: {name}")
            temporary.replace(path)
        with path.open("rb") as file:
            if hashlib.file_digest(file, "md5").hexdigest() != expected:
                raise ValueError(f"Archive mismatch: {name}")
        with path.open("rb") as file:
            digest[name] = hashlib.file_digest(file, "sha256").hexdigest()
    return digest


def millis(value):
    return (datetime.fromisoformat(value) - ORIGIN) // MILLISECOND


def members(archive, pattern):
    return {int(m[1]): path for path in archive.namelist() if (m := re.fullmatch(pattern, path))}


def observed(archive, name):
    times, levels = [], []
    with archive.open(name) as raw:
        header = raw.readline().decode().strip().split(",")
        assert header[-7:] == [
            "EVENT",
            "Misc",
            "SOC",
            "MOAAS",
            "Propofol",
            "Midazolam",
            "Endoscopy",
        ]
        # Avoid parsing the high-rate waveform fields on the millions of rows with no annotation.
        for line in io.BufferedReader(raw, buffer_size=1 << 20):
            if line.endswith((b",,,,,,,\n", b",,,,,,,\r\n")):
                continue
            fields = line.rstrip(b"\r\n").rsplit(b",", 7)
            if fields[-4]:
                text = fields[-4].decode()
                g = int(float(text))
                assert 1 <= g <= 5 and g == float(text)
                times.append(millis(line.split(b",", 1)[0].decode()))
                levels.append(g)
    assert all(b > a for a, b in zip(times, times[1:]))
    return np.array(times, dtype=np.int64), np.array(levels, dtype=int)


def series(archive, name):
    with archive.open(name) as file:
        rows = csv.DictReader(io.TextIOWrapper(file, encoding="utf-8-sig", newline=""))
        stamps, original, optimized, held_grade = [], [], [], []
        for row in rows:
            stamps.append(millis(row["Time"]))
            original.append(float(row["WSMF30"] or "nan"))
            optimized.append(float(row["WSMF_Klimpel"] or "nan"))
            held_grade.append(float(row["MOAAS"] or "nan"))
    assert np.all(np.diff(stamps) > 0)
    return (
        np.array(stamps),
        {"WSMF30": np.array(original), "WSMF_Klimpel": np.array(optimized)},
        np.array(held_grade),
    )


def pair_record(times, grades, grid, values, offset):
    target = times - offset * 1000
    index = np.searchsorted(grid, target, side="right") - 1
    valid = (index >= 0) & (target - grid[index] <= 1100)
    readings = np.where(valid, values[index], np.nan)
    valid_gap = (np.diff(times) >= 15000) & (np.diff(times) <= 90000)
    old = grades[:-1][valid_gap] - 1
    change = np.diff(grades)[valid_gap]
    delta = np.diff(readings)[valid_gap]
    present = np.isfinite(delta)
    sign = np.full(len(delta), 3, dtype=int)
    sign[present] = np.sign(delta[present]).astype(int) + 1
    outcome = np.sign(change).astype(int) + 1
    counts = np.zeros((5, 4, 3), dtype=int)
    np.add.at(counts, (old, sign, outcome), 1)
    # For one-step reference changes, record lower boundary, direction and EEG comparison.
    order = np.zeros((4, 2, 4), dtype=int)  # reverse, tie, correct, absent
    single = abs(change) == 1
    lower = np.minimum(old, old + change)
    ordered = np.full(len(change), 3, dtype=int)
    ordered[present] = 1 + np.sign(change[present] * delta[present]).astype(int)
    np.add.at(order, (lower[single], (change[single] > 0).astype(int), ordered[single]), 1)
    means = np.full(5, np.nan)
    for grade in range(1, 6):
        observed_values = readings[(grades == grade) & np.isfinite(readings)]
        if len(observed_values):
            means[grade - 1] = observed_values.mean()
    return counts, order, np.diff(means), int(np.isfinite(readings).sum())


def feature_counts(root):
    with (
        ZipFile(root / "data.zip") as raw,
        ZipFile(root / "pEEG.zip") as features,
        ZipFile(root / "metadata.zip") as meta,
    ):
        wave_names = members(raw, r"data/10-(\d{3})\.csv")
        p_names = members(features, r"pEEG/pEEG/10-(\d{3})_pEEG\.csv")
        with meta.open("metadata/DOSE-I_metadata.csv") as table:
            rows = {int(row["ID"]): row for row in csv.DictReader(io.TextIOWrapper(table))}
        assert len(wave_names) == 171 and wave_names.keys() == p_names.keys() == rows.keys()
        keys = sorted(
            rows, key=lambda k: hashlib.sha256(f"DOSE-I-ordinal-v1|{k:03d}".encode()).digest()
        )
        records = {spec: [] for spec in SPECS}
        totals = np.zeros((len(keys), 5), int)
        expected = totals.copy()
        aligned = np.zeros(2, dtype=int)
        for i, key in enumerate(keys):
            times, grades = observed(raw, wave_names[key])
            grid, values, held_grade = series(features, p_names[key])
            after = np.searchsorted(grid, times).clip(max=len(grid) - 1)
            overlap = (
                (grid[after] >= times)
                & (grid[after] - times <= 1100)
                & np.isfinite(held_grade[after])
            )
            aligned += [
                int(overlap.sum()),
                int((grades[overlap] == held_grade[after[overlap]]).sum()),
            ]
            totals[i] = np.bincount(grades, minlength=6)[1:]
            expected[i] = [int(float(rows[key][f"MOAAS{g}"] or "0")) for g in range(1, 6)]
            assert int(float(rows[key]["MOAAS_sum"])) == expected[i].sum()
            for spec in SPECS:
                name, offset = spec
                records[spec].append(pair_record(times, grades, grid, values[name], offset))
    audit = {
        "raw_by_grade": totals.sum(axis=0).tolist(),
        "metadata_by_grade": expected.sum(axis=0).tolist(),
        "records_matching_all_metadata_grade_counts": int(np.all(expected == totals, axis=1).sum()),
        "aligned_grade_available_matches_on_next_grid_row": aligned.tolist(),
        "raw_markers": int(totals.sum()),
        "heldout_raw_markers": int(totals[2 * len(keys) // 3 :].sum()),
        "recording_ids_hash_order_sha256": hashlib.sha256(
            ",".join(f"{k:03d}" for k in keys).encode()
        ).hexdigest(),
    }
    return records, audit


def probabilities(training):
    # Leading axes index resamples. Last axes are prior grade, EEG sign, and actual response.
    baseline_counts = training.sum(axis=-2) + POSSIBLE
    base = baseline_counts / baseline_counts.sum(axis=-1, keepdims=True)
    base = np.broadcast_to(base[..., None, :], training.shape)
    smoothed = training + POSSIBLE[:, None, :]
    augmented = smoothed / smoothed.sum(axis=-1, keepdims=True)
    empty = training.sum(axis=-1) == 0
    empty[..., 3] = True
    augmented = np.where(empty[..., None], base, augmented)
    return base, augmented


def brier(prob):
    return 1 + np.square(prob).sum(axis=-1, keepdims=True) - 2 * prob


def modal_accuracy(prob, counts):
    # Stable, downward, upward is the tie order for this descriptive score.
    priority = np.array([1, 0, 2])
    decision = priority[np.argmax(prob[..., priority], axis=-1)]
    return float(np.take_along_axis(counts, decision[..., None], axis=-1).sum()) / counts.sum()


def average_valid(x):
    v = np.asarray(x, float)
    v = v[np.isfinite(v)]
    return float(v.mean()) if v.size else None


def distribution(vals):
    return np.quantile(vals, [0.025, 0.975]).tolist()


def direction_summary(rows):
    # counts per held-out person: reversed, tied, concordant, missing
    present = rows[:, :3].sum(axis=1)
    total = rows.sum(axis=1)
    success = rows[:, 2] + 0.5 * rows[:, 1]

    def rate(n, d):
        ok = d > 0
        return average_valid(n[ok] / d[ok])

    return {
        "patients_with_pair": int((total > 0).sum()),
        "patients_with_readout": int((present > 0).sum()),
        "reversed_tied_concordant_missing": rows.sum(axis=0).tolist(),
        "mean_person_concordance": rate(success, present),
        "all_pair_bounds": [rate(success, total), rate(success + rows[:, 3], total)],
    }


def analyze(records, with_boot):
    counts, directions, averages, readings = map(np.asarray, zip(*records))
    split = len(counts) * 2 // 3
    train, test = counts[:split], counts[split:]
    pair_count = test.sum(axis=(1, 2, 3))
    assert np.all(pair_count > 0)
    test_weights = test / pair_count[:, None, None, None]
    base, plus = probabilities(train.sum(axis=0))
    primary = [float((test_weights.mean(axis=0) * brier(p)).sum()) for p in (base, plus)]
    ordered = directions[split:]
    all_d = ordered.sum(axis=(1, 2))
    final = {
        "records_train_test": [len(train), len(test)],
        "pairs_train_test": [int(train.sum()), int(test.sum())],
        "test_direction_counts_down_stable_up": test.sum(axis=(0, 1, 2)).tolist(),
        "test_signal_pairs": int(test[:, :, :3].sum()),
        "test_readable_assessments": int(readings[split:].sum()),
        "brier_baseline": primary[0],
        "brier_with_eeg": primary[1],
        "brier_gain": primary[0] - primary[1],
        "modal_pair_accuracy": [modal_accuracy(p, test.sum(axis=0)) for p in (base, plus)],
        "one_grade": direction_summary(all_d),
        "one_grade_by_direction": {
            k: direction_summary(ordered[:, :, j].sum(axis=1)) for j, k in enumerate(["down", "up"])
        },
        "one_grade_by_boundary": [direction_summary(ordered[:, j].sum(axis=1)) for j in range(4)],
        "grade_mean_order": [
            {
                "graded_patients": int(np.isfinite(diff).sum()),
                "higher": int(np.sum(diff > 0)),
                "tied": int(np.sum(diff == 0)),
            }
            for diff in averages[split:].T
        ],
    }
    if with_boot:
        rng = np.random.default_rng(SEED)
        train_draws = rng.integers(len(train), size=(N_BOOT, len(train)))
        test_draws = rng.integers(len(test), size=(N_BOOT, len(test)))
        gains, concord = [], []
        for i in range(0, N_BOOT, 50):
            tr = train_draws[i : i + 50]
            te = test_draws[i : i + 50]
            p0, p1 = probabilities(train[tr].sum(axis=1))
            gains.extend(
                (test_weights[te].mean(axis=1) * (brier(p0) - brier(p1))).sum(axis=(1, 2, 3))
            )
            for sample in te:
                concord.append(direction_summary(all_d[sample])["mean_person_concordance"])
        final["brier_gain_refit_95"] = distribution(gains)
        final["one_grade"]["concordance_95"] = distribution(concord)
    return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    hashes = sources(args.cache, args.fetch)
    data, audit = feature_counts(args.cache)
    output = {
        "source_sha256": hashes,
        "assessment_audit": audit,
        "results": {f"{k}_minus_{t}s": analyze(data[k, t], (k, t) == SPECS[0]) for k, t in SPECS},
    }
    args.out.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
