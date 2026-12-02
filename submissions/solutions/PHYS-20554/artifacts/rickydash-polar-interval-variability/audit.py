"""Measure agreement between raw Polar RR variability and expert-annotated ECG."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import wfdb

BASE = "https://physionet.org/files/simultaneous-measurements/1.0.2/"
SUMS_SHA = "a7c582a35f2bed3564dd6baa6611fdecb3d9ecae719d29945570754a2ccddc37"
RECORDS = [f"x{i:03d}" for i in range(1, 14)]
PHASES = {
    "standing": "FAROS_Marker/Rest",
    "walking": "Manual/Walking",
    "two_back": "FAROS_Marker/2-Back",
    "uphill": "Manual/Running",
}


def validated(root, name, expected, fetch):
    path = root / name
    if not path.exists() and fetch:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            candidate = Path(tmp) / "download"
            subprocess.run(["curl", "-fsSL", "--retry", "3", BASE + name, "-o", str(candidate)], check=True)
            with candidate.open("rb") as handle:
                if hashlib.file_digest(handle, "sha256").hexdigest() != expected:
                    raise ValueError(f"Download checksum mismatch for {name}")
            candidate.replace(path)
    with path.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {name}")
    return path


def inputs(root, fetch):
    sums = validated(root, "SHA256SUMS.txt", SUMS_SHA, fetch)
    hashes = {name: digest for digest, name in (row.split() for row in sums.read_text().splitlines())}
    for record in RECORDS:
        names = [f"generated_data/{record}.{ext}" for ext in ["dat", "hea", "atr", "aux"]]
        for name in [*names, f"raw_data/{record}_POLAR.hrm"]:
            validated(root, name, hashes[name], fetch)


def match_count(reference, device, tolerance_samples):
    """Maximum one-to-one cardinality for sorted event times and a common tolerance."""
    i = j = hits = 0
    while i < len(reference) and j < len(device):
        error = device[j] - reference[i]
        if error < -tolerance_samples:
            j += 1
        elif error > tolerance_samples:
            i += 1
        else:
            hits += 1
            i += 1
            j += 1
    return hits


def raw_excerpt(raw_ms, synced_ms):
    """Locate the contiguous native intervals corresponding to the aligned Polar events."""
    candidates = np.lib.stride_tricks.sliding_window_view(raw_ms, len(synced_ms))
    deviations = np.abs(candidates - synced_ms)
    scores = np.mean(np.minimum(deviations, 50.0), axis=1)
    first, second = np.argsort(scores, kind="stable")[:2]
    if scores[second] <= scores[first]:
        raise ValueError("Tied native interval alignment")
    return candidates[first], int(first), float(scores[first]), float(scores[second] - scores[first])


def rmssd(intervals):
    return float(np.sqrt(np.mean(np.diff(intervals) ** 2)))


def window(reference, synced, raw_ms, start, end, fs):
    ref = reference[(reference >= start) & (reference < end)]
    pol = synced[(synced >= start) & (synced < end)]
    ref_ms, synced_ms = [np.diff(times) * (1000.0 / fs) for times in (ref, pol)]
    raw, position, score, margin = raw_excerpt(raw_ms, synced_ms)
    # Raw and synced refer to the same device. ECG is used only after excerpt selection.
    hits = match_count(ref, pol, 0.05 * fs)
    rounded_hits = match_count(ref, pol, round(0.05 * fs))
    return {
        "n_ecg": len(ref), "n_polar": len(pol), "hits_50ms": hits,
        "hits_nearest_sample_tolerance": rounded_hits,
        "f1": 2 * hits / (len(pol) + len(ref)),
        "ecg_rmssd_ms": rmssd(ref_ms), "polar_raw_rmssd_ms": rmssd(raw),
        "polar_aligned_rmssd_ms": rmssd(synced_ms),
        "ecg_mean_hr_bpm": 60000 / np.mean(ref_ms),
        "polar_raw_mean_hr_bpm": 60000 / np.mean(raw),
        "raw_start_interval_zero_based": position, "alignment_clipped_mae_ms": score,
        "next_best_minus_best_ms": margin,
    }


def summarize(rows):
    absolute = np.array([abs(r["polar_raw_rmssd_ms"] - r["ecg_rmssd_ms"]) for r in rows])
    rate = [abs(r["polar_raw_mean_hr_bpm"] - r["ecg_mean_hr_bpm"]) for r in rows]
    references = [r["ecg_rmssd_ms"] for r in rows]
    return {
        "windows": len(rows), "participants": len({r["record"] for r in rows}),
        "reference_beats": sum(r["n_ecg"] for r in rows),
        "false_positive": sum(r["n_polar"] - r["hits_50ms"] for r in rows),
        "false_negative": sum(r["n_ecg"] - r["hits_50ms"] for r in rows),
        "rmssd_absolute_error_ms_median": float(np.median(absolute)),
        "rmssd_absolute_error_ms_max": float(max(absolute)),
        "over_ms": {str(t): int(sum(absolute > t)) for t in (5, 10, 20)},
        "people_over_10ms": len({r["record"] for r, err in zip(rows, absolute) if err > 10}),
        "over_10percent_reference_rmssd": int(sum(absolute / references > 0.1)),
        "mean_hr_absolute_error_bpm_max": float(max(rate)),
    }


def analyze(root):
    output = {"paper_table4_reference_beats": [5623, 6235, 6106, 9222],
              "paper_table4_polar_fp_fn": [[14, 17], [40, 34], [201, 203], [1, 1]]}
    sets = {"five_minutes": [], "central_four_minutes": []}
    for record in RECORDS:
        prefix = str(root / "generated_data" / record)
        polar = wfdb.rdrecord(prefix, channel_names=["POLAR/RR_filtered"], physical=True)
        if polar.fs != 256 or set(np.unique(polar.p_signal)) != {0.0, 1.0}:
            raise ValueError(f"Unexpected Polar signal for {record}")
        synced = np.flatnonzero(polar.p_signal[:, 0])
        annotation = wfdb.rdann(prefix, "atr")
        if Counter(annotation.symbol).keys() != {"N"}:
            raise ValueError("Reference contains unexpected annotation codes")
        aux = wfdb.rdann(prefix, "aux")
        markers = dict(zip(aux.aux_note, aux.sample))
        native = (root / "raw_data" / f"{record}_POLAR.hrm").read_text().split("[HRData]")[1]
        raw_ms = np.array([int(line) for line in native.splitlines() if line.strip()], dtype=float)
        for phase, label in PHASES.items():
            origin = markers[label]
            if origin + 300 * polar.fs > polar.sig_len:
                raise ValueError(f"Incomplete phase for {record} {phase}")
            for key, trim_seconds in [("five_minutes", 0), ("central_four_minutes", 30)]:
                metrics = window(annotation.sample, synced, raw_ms, origin + trim_seconds * polar.fs,
                                 origin + (300 - trim_seconds) * polar.fs, polar.fs)
                sets[key].append({"record": record, "phase": phase, **metrics})
    for key, rows in sets.items():
        output[key] = {
            "all": summarize(rows),
            "f1_at_least_099": summarize([r for r in rows if r["f1"] >= 0.99]),
            "by_phase": {p: summarize([r for r in rows if r["phase"] == p]) for p in PHASES},
            "windows": rows,
        }
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fetch", action="store_true", help="Download missing public source files")
    parser.add_argument("--out", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    inputs(args.directory, args.fetch)
    args.out.write_text(json.dumps(analyze(args.directory), indent=2, allow_nan=False) + "\n")
