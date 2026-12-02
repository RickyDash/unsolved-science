"""Apply the Study One hard-clip correction to the Study Two ECG-only task."""
import argparse
import hashlib
import json
import statistics
import urllib.request
from pathlib import Path

import numpy as np
import pyreadstat


SOURCES = (
    ("study1.sav", "4mknq", "285cca831cd7ad6e81b8393d3e659eb41e99ebc6a87b0d888c79fdb2e520e2b7", "PulseOX_ACC"),
    ("study2.sav", "wkv4q", "68de723817640c9cfb6f8ba99d8a8419cc69281d8c9cf96654fa132a8c31a3b2", "HardClip_ACC"),
)
SEED = 20772
DRAWS = 9999


def read_scores(directory, source, fetch):
    filename, guid, digest, clip_name = source
    path = directory / filename
    if path.is_file():
        content = path.read_bytes()
    elif fetch:
        url = f"https://osf.io/download/{guid}/?direct&mode=render"
        request = urllib.request.Request(url, headers={"User-Agent": "clip-ecg-calibration/1.0"})
        with urllib.request.urlopen(request, timeout=40) as response:
            content = response.read()
    else:
        raise FileNotFoundError(f"Supply {path} or use --fetch")
    if hashlib.sha256(content).hexdigest() != digest:
        raise ValueError(f"OSF version 1 checksum mismatch for {filename}")
    if not path.exists():
        path.write_bytes(content)
    columns, _ = pyreadstat.read_sav(path, usecols=[clip_name, "ECG_ACC"], output_format="dict")
    clip = np.asarray(columns[clip_name], dtype=float)
    ecg = np.asarray(columns["ECG_ACC"], dtype=float)
    keep = np.isfinite(clip) & np.isfinite(ecg)
    return clip[keep], ecg[keep], len(clip)


def paired_summary(clip, ecg, rows):
    diff = clip - ecg
    dz = diff.mean() / diff.std(ddof=1)
    return {
        "source_rows": rows, "paired_n": len(diff),
        "clip_mean": clip.mean(), "ecg_only_mean": ecg.mean(),
        "mean_gap": diff.mean(), "sd_gap": diff.std(ddof=1),
        "paired_t": dz * np.sqrt(len(diff)), "paired_dz": dz,
        "spearman": statistics.correlation(clip, ecg, method="ranked"),
    }


def evaluate(train_clip, train_ecg, test_clip, test_ecg):
    """Each row is a sample, with the two conditions paired within each column."""
    offset = (train_clip - train_ecg).mean(axis=1, keepdims=True)
    mean_ecg = train_ecg.mean(axis=1, keepdims=True)
    centered = train_clip - train_clip.mean(axis=1, keepdims=True)
    ss_clip = (centered ** 2).sum(axis=1, keepdims=True)
    if np.any(ss_clip == 0):
        raise ValueError("Cannot fit a slope to a constant training sample")
    slope = (centered * (train_ecg - mean_ecg)).sum(axis=1, keepdims=True) / ss_clip
    intercept = mean_ecg - slope * train_clip.mean(axis=1, keepdims=True)

    raw_error = test_clip - test_ecg
    offset_prediction = test_clip - offset
    corrected = offset_prediction - test_ecg
    constant = mean_ecg - test_ecg
    fitted = intercept + slope * test_clip - test_ecg

    def rmse(error):
        return np.sqrt(np.mean(error ** 2, axis=1))

    raw_rmse, corrected_rmse = rmse(raw_error), rmse(corrected)
    raw_abs, corrected_abs = np.abs(raw_error), np.abs(corrected)
    return {
        "training_offset": offset[:, 0],
        "raw_rmse": raw_rmse, "offset_rmse": corrected_rmse,
        "rmse_gain": raw_rmse - corrected_rmse,
        "raw_mae": raw_abs.mean(axis=1), "offset_mae": corrected_abs.mean(axis=1),
        "mae_gain": (raw_abs - corrected_abs).mean(axis=1),
        "raw_bias": raw_error.mean(axis=1), "offset_bias": corrected.mean(axis=1),
        "fraction_closer": (corrected_abs < raw_abs).mean(axis=1),
        "fraction_equal": (corrected_abs == raw_abs).mean(axis=1),
        "fraction_further": (corrected_abs > raw_abs).mean(axis=1),
        "constant_rmse": rmse(constant),
        "offset_gain_over_constant": rmse(constant) - corrected_rmse,
        "slope": slope[:, 0], "intercept": intercept[:, 0], "fitted_rmse": rmse(fitted),
        "fitted_gain_over_offset": corrected_rmse - rmse(fitted),
        "negative_offset_predictions": (offset_prediction < 0).sum(axis=1),
        "zero_floored_offset_rmse": rmse(np.maximum(offset_prediction, 0) - test_ecg),
    }


def analyze(train, test):
    x1, y1, _ = train
    x2, y2, _ = test
    point = {k: float(v[0]) for k, v in evaluate(
        x1[None, :], y1[None, :], x2[None, :], y2[None, :]
    ).items()}
    rng = np.random.default_rng(SEED)
    i = rng.integers(len(x1), size=(DRAWS, len(x1)))
    j = rng.integers(len(x2), size=(DRAWS, len(x2)))
    boot = evaluate(x1[i], y1[i], x2[j], y2[j])
    interval_keys = ("training_offset", "rmse_gain", "mae_gain", "offset_bias",
                     "fraction_closer", "offset_gain_over_constant", "fitted_gain_over_offset")
    intervals = {k: np.quantile(boot[k], [0.025, 0.975]).tolist() for k in interval_keys}
    counts = {k: round(len(x2) * point["fraction_" + k]) for k in ("closer", "equal", "further")}
    return {
        "study1": paired_summary(*train), "study2": paired_summary(*test),
        "held_out": point, "people": counts, "two_sample_percentile_95": intervals,
        "seed": SEED, "bootstrap_draws": DRAWS,
    }


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(v) for v in value]
    return round(float(value), 8) if isinstance(value, (float, np.floating)) else value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.fetch:
        args.source_dir.mkdir(parents=True, exist_ok=True)
    studies = [read_scores(args.source_dir, source, args.fetch) for source in SOURCES]
    result = rounded(analyze(*studies))
    args.out.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
