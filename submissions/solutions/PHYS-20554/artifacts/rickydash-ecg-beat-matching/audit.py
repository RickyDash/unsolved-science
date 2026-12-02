#!/usr/bin/env python3
"""Audit the 150 ms optical-beat scoring rule on the released PPG-DaLiA recordings."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.io import loadmat
from scipy.signal import butter, find_peaks, sosfiltfilt


# ECG is sampled at 700 Hz, wrist PPG at 64 Hz. Both clocks have exact integer
# coordinates on a 11200-Hz time grid. The matching radius is 150 ms.
CLOCK = 11200
RADIUS = 1680
PPG_FILTER = butter(3, [0.5, 5.0], fs=64, btype="bandpass", output="sos")


def input_files(folder, download=False):
    manifest = json.loads(Path(__file__).with_name("repro.json").read_text())
    folder.mkdir(parents=True, exist_ok=True)
    for item in manifest["datasets"]:
        path = folder / item["name"]
        if not path.exists() and download:
            temporary = path.with_suffix(".partial")
            subprocess.run(["curl", "-fLsS", "--retry", "2", item["url"], "-o", str(temporary)], check=True)
            with temporary.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
                    raise ValueError(f"Download checksum mismatch for {path.name}")
            temporary.replace(path)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(f"Unexpected SHA-256 for {path.name}")
        yield path


def disjoint_count(times, closed=False):
    """Maximum number of disjoint equal-radius intervals, in ECG samples."""
    first = None
    count = 0
    for time in times:
        # Two open intervals are disjoint when their centers are 210 samples apart.
        if first is None or int(time) - first >= 210 + int(closed):
            count += 1
            first = int(time)
    return count


def counts(ref, test):
    """Reference-centered hits and maximum-cardinality one-to-one hits, strict radius."""
    if not len(test):
        return 0, 0
    idx = np.searchsorted(test, ref)
    left = test[np.maximum(idx - 1, 0)]
    right = test[np.minimum(idx, len(test) - 1)]
    covered = int((np.minimum(abs(ref - left), abs(ref - right)) < RADIUS).sum())
    i = j = paired = 0
    while i < len(ref) and j < len(test):
        if test[j] <= ref[i] - RADIUS:
            j += 1
        elif ref[i] <= test[j] - RADIUS:
            i += 1
        else:
            paired += 1
            i += 1
            j += 1
    return covered, paired


def analyze_record(rec):
    if rec["ecg"]["fs"] != 700 or rec["ppg"]["fs"] != 64:
        raise ValueError("Unexpected sampling rates")
    raw = np.asarray(rec["ecg"]["rpeaks"]).ravel()
    if not np.all(np.isfinite(raw) & (raw == np.floor(raw)) & (raw >= 1) &
                  (raw <= np.size(rec["ecg"]["v"]))):
        raise ValueError("Invalid ECG annotation index")
    ref = np.unique(raw.astype(np.int64))
    ppg = np.asarray(rec["ppg"]["v"]).ravel()
    if not np.isfinite(ppg).all():
        raise ValueError("Nonfinite wrist PPG")
    # A transparent signal-based illustration. This detector has no ECG input.
    filtered = sosfiltfilt(PPG_FILTER, ppg)
    peaks, _ = find_peaks(filtered, distance=20)
    test_ticks = peaks * (CLOCK // 64)
    ref_ticks = (ref - 1) * (CLOCK // 700)  # MATLAB one-based R peaks
    deficit = len(ref) - disjoint_count(ref)
    row = {
        "records": 1,
        "unique_ecg_beats": len(ref),
        "removed_exact_duplicate_annotations": len(raw) - len(ref),
        "records_with_overlap": int(deficit > 0),
        "adjacent_gaps_lt_300ms": int((np.diff(ref) < 210).sum()),
        "adjacent_gaps_eq_300ms": int((np.diff(ref) == 210).sum()),
        "maximum_extra_hits": deficit,
        "maximum_extra_hits_inclusive_radius": len(ref) - disjoint_count(ref, closed=True),
        "illustration_ppg_peaks": len(peaks),
    }
    for lag_ms in (0, 250):
        hits, matches = counts(ref_ticks + lag_ms * CLOCK // 1000, test_ticks)
        if not 0 <= hits - matches <= deficit:
            raise ValueError("Scoring difference exceeds interval bound")
        row[f"reference_hits_lag_{lag_ms}ms"] = hits
        row[f"one_to_one_lag_{lag_ms}ms"] = matches
    return row


def summarize(rows):
    totals = {k: sum(r[k] for r in rows) for k in rows[0]}
    n = totals["unique_ecg_beats"]
    m = totals["illustration_ppg_peaks"]
    totals["full_reference_f1_upper_bound_pp"] = round(200 * totals["maximum_extra_hits"] / n, 6)
    totals["largest_full_record_f1_upper_bound_pp"] = round(max(200 * r["maximum_extra_hits"] / r["unique_ecg_beats"] for r in rows), 6)
    for lag_ms in (0, 250):
        hits = totals[f"reference_hits_lag_{lag_ms}ms"]
        matches = totals[f"one_to_one_lag_{lag_ms}ms"]
        totals[f"illustration_extra_hits_lag_{lag_ms}ms"] = hits - matches
        totals[f"illustration_f1_change_pp_lag_{lag_ms}ms"] = round(200 * (hits - matches) / (n + m), 6)
    return totals


def analyze(folder, download):
    grouped = {}
    all_rows = []
    for path in input_files(folder, download):
        activity = path.name.removeprefix("ppg_dalia_").removesuffix("_data.mat")
        records = loadmat(path, simplify_cells=True, variable_names=["data"])["data"]
        rows = [analyze_record(r) for r in records]
        grouped[activity] = summarize(rows)
        all_rows.extend(rows)
    return {"activities": grouped, "pooled": summarize(all_rows)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data_dir", type=Path)
    p.add_argument("--download", action="store_true", help="Fetch missing versioned inputs from Zenodo.")
    args = p.parse_args()
    print(json.dumps(analyze(args.data_dir, args.download), indent=2, allow_nan=False))
