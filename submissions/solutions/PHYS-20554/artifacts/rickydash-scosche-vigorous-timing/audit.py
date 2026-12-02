"""Audit simultaneous vigorous-zone classification in the Scosche release."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

SHA256 = "10139902a56ae6fb0cd932a2db209ac6053faf27a9471e2934f7ea38035ff5ce"
SESSION = "Source.Name"
TREADMILL = "treadmill_running"
SEED = 20554


def ratio(numer, denom):
    return np.divide(numer, denom, out=np.full(np.shape(numer), np.nan), where=denom > 0)


def measures(counts):
    tp, fp, fn, tn = counts.T
    reference = tp + fn
    return {
        "net_volume_error_pct": 100 * ratio(fp - fn, reference),
        "absolute_volume_error_pct": 100 * ratio(abs(fp - fn), reference),
        "disagreement_per_reference_positive_pct": 100 * ratio(fp + fn, reference),
        "sensitivity_pct": 100 * ratio(tp, reference),
        "precision_pct": 100 * ratio(tp, tp + fp),
        "jaccard_pct": 100 * ratio(tp, tp + fp + fn),
    }


def nullable(value):
    return float(value) if np.isfinite(value) else None


def summarize(rows, rounded=False, lower_only=False):
    low = rows.peak * 0.77
    high = rows.peak * 0.95
    if rounded:
        low = np.floor(low + 0.5)
        high = np.floor(high + 0.5)

    ref = rows.ecg >= low
    dev = rows.device >= low
    if not lower_only:
        ref &= rows.ecg <= high
        dev &= rows.device <= high
    flags = pd.DataFrame(
        {"tp": ref & dev, "fp": ~ref & dev, "fn": ref & ~dev, "tn": ~ref & ~dev}
    )
    counts = flags.groupby(rows[SESSION]).sum().to_numpy()
    # Independent arithmetic controls for the confusion counts.
    assert counts.sum() == len(rows)
    assert counts[:, [0, 2]].sum() == ref.sum()
    assert counts[:, [0, 1]].sum() == dev.sum()
    pooled = counts.sum(axis=0)
    per_person = {}
    rng = np.random.default_rng(SEED)
    for name, values in measures(counts).items():
        valid = values[np.isfinite(values)]
        intervals = None
        if len(valid) > 1:
            bootstrap = rng.choice(valid, size=(10000, len(valid)), replace=True).mean(axis=1)
            intervals = np.quantile(bootstrap, [0.025, 0.975]).tolist()
        per_person[name] = {
            "eligible": len(valid),
            "mean": float(valid.mean()) if len(valid) else None,
            "median": float(np.median(valid)) if len(valid) else None,
            "bootstrap_95_pct": intervals,
        }

    return {
        "sessions": len(counts),
        "paired_seconds": len(rows),
        "pooled_counts": dict(zip(flags.columns, map(int, pooled))),
        "pooled_metrics": {name: nullable(value) for name, value in measures(pooled).items()},
        "equal_participant_metrics": per_person,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != SHA256:
        parser.error("archive SHA-256 differs from the analyzed Zenodo release")

    data, _ = pyreadstat.read_sav(
        args.archive, usecols=[SESSION, "second", "ecg", "device", "activities"]
    )
    assert not data.duplicated([SESSION, "second"]).any()
    treadmill = data.activities.eq(TREADMILL)
    day1_label = data.activities.str.endswith("_day1") | treadmill
    day2_label = data.activities.str.endswith("_day2")
    day1_sessions = set(data.loc[day1_label, SESSION])
    assert day1_sessions == set(data.loc[treadmill, SESSION])
    assert day1_sessions.isdisjoint(data.loc[day2_label, SESSION])
    peak = data.loc[treadmill].groupby(SESSION).ecg.max().rename("peak")
    session_rows = data.join(peak, on=SESSION, how="inner")
    paired = session_rows.dropna(subset=["ecg", "device"])
    assert paired["second"].notna().all()
    assert (paired[["ecg", "device", "peak"]] > 0).all().all()
    tagged = paired.loc[day1_label.reindex(paired.index)]
    results = {
        "archive_sha256": SHA256,
        "source_rows": len(data),
        "day1_session_rows": len(session_rows),
        "day1_missing_pairs": len(session_rows) - len(paired),
        "treadmill_ecg_peak_mean_bpm": float(peak.mean()),
        "treadmill_ecg_peak_sd_bpm": float(peak.std()),
        "tagged_day1": summarize(tagged),
        "full_day1_files": summarize(paired),
        "full_day1_rounded_cutoffs": summarize(paired, rounded=True),
        "tagged_day1_rounded_cutoffs": summarize(tagged, rounded=True),
        "tagged_day1_at_least_77pct": summarize(tagged, lower_only=True),
        "tagged_day1_by_activity": {
            name: summarize(rows)
            for name, rows in tagged.groupby("activities")
        },
    }
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
