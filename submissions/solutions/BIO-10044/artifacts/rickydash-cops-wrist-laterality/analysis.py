"""Evaluate wrist-band laterality against independent clinical rest-tremor arm ratings."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from cohort import selected_hours, selection
from fetch import fetch_pinned
from signals import bilateral

SEED = 10044
DRAWS = 10_000


def resamples(n):
    return np.random.default_rng(SEED).integers(0, n, size=(DRAWS, n))


def summarize(values):
    a = np.asarray(values, dtype=float)
    if not len(a):
        return {"participants": 0}
    above, non_ties = int(np.sum(a > 0)), int(np.sum(a != 0))
    interval = binomtest(above, non_ties).proportion_ci() if non_ties else None
    boot = np.median(a[resamples(len(a))], axis=1)
    ci = np.quantile(boot, [0.025, 0.975])
    return {
        "participants": len(a),
        "positive": above,
        "ties": len(a) - non_ties,
        "positive_fraction": above / non_ties if non_ties else None,
        "exact95_fraction": list(interval) if interval else None,
        "median_log2": float(np.median(a)),
        "median_fold": float(2 ** np.median(a)),
        "bootstrap95_median_log2": ci.tolist(),
        "bootstrap95_median_fold": (2**ci).tolist(),
    }


def paired_accuracy(a, b):
    a, b = np.asarray(a), np.asarray(b)
    keep = (a != 0) & (b != 0)
    if not keep.any():
        return {"participants": 0}
    x, y = a[keep] > 0, b[keep] > 0
    difference = x.astype(int) - y.astype(int)
    ci = np.quantile(difference[resamples(len(x))].mean(axis=1), [0.025, 0.975])
    return {
        "participants": len(x),
        "first_only": int(sum(x & ~y)),
        "second_only": int(sum(y & ~x)),
        "both_positive": int(sum(x & y)),
        "both_negative": int(sum(~x & ~y)),
        "difference_fraction": float(difference.mean()),
        "bootstrap95_difference": ci.tolist(),
    }


def compute(cache, workers=2):
    subjects = selection(cache)
    jobs = [(who, h) for who, entry in subjects.items() for h in selected_hours(entry)]

    def run(job):
        who, hour = job
        return bilateral(cache / who, hour)

    with ThreadPoolExecutor(workers) as pool:
        data = dict(zip(jobs, pool.map(run, jobs)))
    return aggregate(subjects, data)


def aggregate(subjects, data):
    flow = Counter()
    flow["participants_in_archive"] = len(subjects)
    flow["distinct_bilateral_hours_read"] = len(data)
    hist = Counter(n for n, _ in data.values())
    signature = []
    for who, entry in subjects.items():
        for hour in selected_hours(entry):
            n, measures = data[who, hour]
            signature.append(
                (
                    who,
                    hour.key,
                    n,
                    None if measures is None else np.rint(measures * 1e6).astype(int).tolist(),
                )
            )
    digest = sha256(json.dumps(signature, separators=(",", ":")).encode()).hexdigest()
    high, movement, normalized, central, treatment, recent = [], [], [], [], [], []
    side = {"right": [], "left": []}
    pair_yes, pair_no, pair_general = [], [], []
    days = []
    on_reference = Counter()
    used_counts = Counter()
    setting = Counter()
    for who, entry in subjects.items():
        off, on = entry["off"], entry["on"]
        if off is None:
            flow["no_valid_off_arm_pair"] += 1
            continue
        if off["left"] == off["right"]:
            flow["equal_off_arm_grades"] += 1
            continue
        flow["unequal_off_arm_grades"] += 1
        if not entry["primary"]:
            flow["no_eligible_diary_tremor_hour"] += 1
            continue
        flow["eligible_positive_participant"] += 1
        flow["matched_before_waveform_qc"] += int(entry["pair"] is not None)
        align = 1 if off["right"] > off["left"] else -1

        def ratio(hour):
            value = data[who, hour][1]
            return value * align if value is not None else None

        valid = [v for hour in entry["primary"] if (v := ratio(hour)) is not None]
        flow["selected_primary_hours"] += len(entry["primary"])
        flow["valid_primary_hours"] += len(valid)
        if valid:
            flow["primary_after_qc"] += 1
            used_counts[len(valid)] += 1
            for h in entry["primary"]:
                if ratio(h) is not None:
                    setting[h.visit] += 1
            arr = np.stack(valid)
            h, m = np.median(arr, axis=0)
            high.append(h)
            movement.append(m)
            normalized.append(np.median(arr[:, 0] - arr[:, 1]))
            side["right" if align == 1 else "left"].append(h)
            value = ratio(entry["center"])
            if value is not None:
                central.append(value[0])
            if off["med"] == 0 and off["dbs"] == 0:
                treatment.append(h)
            if off["days"] is not None:
                days.append(abs(off["days"]))
                if abs(off["days"]) <= 180:
                    recent.append(h)
            if on is None:
                on_reference["missing"] += 1
            else:
                difference = on["right"] - on["left"]
                label = (
                    "tied"
                    if difference == 0
                    else ("same_side" if difference * align > 0 else "opposite_side")
                )
                on_reference[label] += 1
        if entry["pair"] is not None:
            yes, no = (ratio(h) for h in entry["pair"])
            if yes is not None and no is not None:
                pair_yes.append(yes[0])
                pair_no.append(no[0])
                pair_general.append(yes[1] - no[1])
    yes, no = np.asarray(pair_yes), np.asarray(pair_no)
    flow["matched_after_qc"] = len(yes)
    return {
        "flow": dict(flow),
        "quality": {
            "aligned_windows_histogram": dict(sorted(hist.items())),
            "usable_primary_hours_per_participant": dict(sorted(used_counts.items())),
            "valid_primary_hours_by_setting": dict(setting),
            "feature_sha256_micro_log2": digest,
        },
        "reference": {
            "separate_on_exam": dict(on_reference),
            "absolute_exam_days": {
                "known": len(days),
                "min": min(days),
                "median": float(np.median(days)),
                "max": max(days),
            }
            if days
            else {"known": 0},
            "left_worse": len(side["left"]),
            "right_worse": len(side["right"]),
            "majority_side_correct": max(map(len, side.values())),
        },
        "primary": {
            "tremor_band": summarize(high),
            "general_movement": summarize(movement),
            "tremor_minus_movement_accuracy": paired_accuracy(high, movement),
            "by_clinical_side": {s: summarize(v) for s, v in side.items()},
        },
        "matched": {
            "tremor_hour": summarize(yes),
            "no_tremor_hour": summarize(no),
            "change_in_log_ratio": summarize(yes - no),
            "concordance_change": paired_accuracy(yes, no),
            "general_movement_change": summarize(pair_general),
        },
        "sensitivities": {
            "activity_normalized": summarize(normalized),
            "middle_hour_only": summarize(central),
            "explicit_med_off_and_dbs_off": summarize(treatment),
            "within_180_days": summarize(recent),
        },
        "bootstrap": {"draws": DRAWS, "seed": SEED, "unit": "participant"},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--workers", default=2, type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    fetch_pinned(args.cache, args.workers)
    rendered = (
        json.dumps(compute(args.cache, args.workers), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
    if args.output:
        args.output.write_text(rendered)
    else:
        print(rendered, end="")
