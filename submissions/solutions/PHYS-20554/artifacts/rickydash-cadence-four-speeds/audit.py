#!/usr/bin/env python3
"""Compare pooled step MAPE with each participant's accuracy at four normal speeds."""
import argparse
from collections import defaultdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from statistics import mean

from openpyxl import load_workbook


DIGEST = "816038aa223629c73a2028a046cdf57786f8c97aedc3fb0e2235cb46511f0a96"
SPEEDS = (2.5, 3.0, 3.5, 4.0)
PUBLISHED = {
    "ActiCal", "ActiGraph_Waist", "ActivPAL", "AppleWatch", "Ionic", "One", "Zip",
    "VivoActive3", "Vivofit3", "GeneActiv_Waist", "NL1000", "PiezoRx", "GearFit",
    "Samsung", "StepWatch",
}


def read_counts(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected SHA-256 for Additional file 4")
    data = defaultdict(dict)
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book["Analytic dataset"].values
        header = next(rows)
        if header[:5] != ("ID", "Monitor", "TreadmillSpeed_MPH", "Age_years", "Steps"):
            raise ValueError("Unexpected worksheet header")
        for pid, name, speed, _, steps, *unused in rows:
            key = pid, speed
            if key in data[name]:
                raise ValueError("Duplicate participant, monitor and speed")
            value = None if steps in (None, "NA") else Decimal(str(steps))
            if value is not None and (not value.is_finite() or value < 0):
                raise ValueError("Invalid step count")
            data[name][key] = value
    finally:
        book.close()
    reference = {key: n for key, n in data.pop("Hand_Count").items() if n is not None}
    if min(reference.values()) <= 0:
        raise ValueError("Directly observed step counts must be positive")
    return reference, data


def summarize(observed, device):
    grouped = defaultdict(dict)
    by_speed = defaultdict(list)
    for (person, speed), ref in observed.items():
        count = device.get((person, speed))
        if speed not in SPEEDS or count is None:
            continue
        difference = abs(count - ref)
        below = 20 * difference < ref
        on_or_below = 20 * difference <= ref
        grouped[person][speed] = (below, on_or_below)
        by_speed[speed].append(100 * difference / ref)

    complete = {p: all(ok for ok, inclusive in visits.values()) for p, visits in grouped.items()
                if len(visits) == len(SPEEDS)}
    all_pass = sum(complete.values())
    any_fail = sum(any(not ok for ok, inclusive in visits.values()) for visits in grouped.values())
    total = len(grouped)
    per_speed_mape = {s: mean(by_speed[s]) for s in SPEEDS}
    pooled_mape = mean(x for values in by_speed.values() for x in values)
    normal = {
        "paired_bouts": sum(map(len, by_speed.values())),
        "pooled_bout_mape_percent": round(float(pooled_mape), 5),
        "pooled_below_5": pooled_mape < 5,
        "equal_speed_mape_percent": round(float(mean(per_speed_mape.values())), 5),
        "per_speed_mape_percent": {s: round(float(v), 5) for s, v in per_speed_mape.items()},
        "paired_bouts_at_each_speed": {s: len(by_speed[s]) for s in SPEEDS},
        "participants_any_pair": total,
        "participants_four_criterion_bouts_among_any_pair":
            sum(all((p, s) in observed for s in SPEEDS) for p in grouped),
        "complete_four_pairs": len(complete),
        "all_four_strictly_below_5": all_pass,
        "all_four_at_or_below_5": sum(len(v) == len(SPEEDS) and all(inc for ok, inc in v.values())
                                      for v in grouped.values()),
        "at_least_one_observed_failure": any_fail,
        "partial_with_no_observed_failure": total - any_fail - all_pass,
        "all_four_pass_count_bounds_among_any_pair": [all_pass, total - any_fail],
    }
    return normal, complete


def analyze(path):
    reference, devices = read_counts(path)
    results = {}
    completions = {}
    for name in sorted(devices):
        results[name], completions[name] = summarize(reference, devices[name])
    first, second = completions["Samsung"], completions["VivoActive3"]
    shared = first.keys() & second.keys()
    paired = {
        "both_pass": sum(first[p] and second[p] for p in shared),
        "samsung_only": sum(first[p] and not second[p] for p in shared),
        "garmin_only": sum(second[p] and not first[p] for p in shared),
        "neither_pass": sum(not first[p] and not second[p] for p in shared),
    }
    empirical = {name for name, row in results.items() if row["pooled_below_5"]}
    return {
        "criterion_participants": len({p for p, s in reference}),
        "criterion_bouts_all_walking_speeds": len(reference),
        "criterion_bouts_at_each_normal_mph": {s: sum(v == s for p, v in reference) for s in SPEEDS},
        "device_configurations": len(results),
        "number_with_pooled_mape_below_5": len(empirical),
        "published_membership_reproduced": empirical == PUBLISHED,
        "normal_speed_device_results": results,
        "samsung_fit2_pro_vs_garmin_vivoactive3_complete_paired": {
            "same_participants": first.keys() == second.keys(), "n_shared": len(shared), **paired},
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workbook", type=Path)
    args = ap.parse_args()
    print(json.dumps(analyze(args.workbook), indent=2, allow_nan=False))
