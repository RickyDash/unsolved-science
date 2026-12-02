#!/usr/bin/env python3
"""Compare session-level wrist calorie errors with paired MetaMax visit differences."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median, NormalDist, stdev

from openpyxl import load_workbook


DIGEST = "50cae0d20ded94e43b956fc9f86a286cdf227eafe549906442fe21445570fcff"
DEVICES = ("Apple", "Fitbit", "Samsung", "Alpha")


def load_sessions(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected SHA-256 for the PLOS S1 XLSX")
    book = load_workbook(path, data_only=True, read_only=True)
    try:
        header, *rows = book["Energy_Expenditure"].values
    finally:
        book.close()
    expected = ["ID"]
    for name in DEVICES:
        expected.extend([f"{name}_device", f"{name}_metamax", "Trial_number"])
    if list(header) != expected:
        raise ValueError("Unexpected worksheet header")

    people = {}
    for row in rows:
        pid = row[0]
        if pid is None or pid in people:
            raise ValueError("Missing or repeated participant key")
        observations = {}
        visit_values = {1: [], 2: []}
        for offset, name in enumerate(DEVICES):
            start = 1 + 3 * offset
            device, reference, visit = row[start:start + 3]
            if visit not in (1, 2):
                raise ValueError("Missing or invalid visit")
            if not isinstance(reference, (int, float)) or not 0 < reference < math.inf:
                raise ValueError("Missing or invalid reference energy")
            if device is not None and not (isinstance(device, (int, float)) and 0 <= device < math.inf):
                raise ValueError("Invalid watch energy")
            visit_values[visit].append(reference)
            observations[name] = device, reference
        for values in visit_values.values():
            if len(values) != 2 or values[0] != values[1]:
                raise ValueError("A visit lacks two identical MetaMax entries")
        repeat_difference = abs(visit_values[1][0] - visit_values[2][0])
        people[pid] = observations, repeat_difference
    return people


def wilson_interval(count, total):
    z = NormalDist().inv_cdf(0.975)
    p = count / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    half_width = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denominator
    return [round(max(0, center - half_width), 5), round(min(1, center + half_width), 5)]


def device_summary(people, device):
    watches, references, signed, repeat, excess = [], [], [], [], []
    for observations, difference in people.values():
        watch, ref = observations[device]
        if watch is None:
            continue
        watches.append(watch)
        references.append(ref)
        error = watch - ref
        signed.append(error)
        repeat.append(difference)
        excess.append(abs(error) - difference)
    n = len(signed)
    above = sum(d > 0 for d in excess)
    return {
        "n_paired": n,
        "mean_watch_kcal": round(mean(watches), 4),
        "mean_reference_kcal": round(mean(references), 4),
        "mean_signed_error_kcal": round(mean(signed), 4),
        "sd_signed_error_kcal": round(stdev(signed), 4),
        "median_absolute_error_kcal": median(map(abs, signed)),
        "median_repeat_difference_kcal": median(repeat),
        "median_paired_excess_kcal": median(excess),
        "strict_exceedances": above,
        "ties": excess.count(0),
        "wilson_95_proportion": wilson_interval(above, n),
        "all_participants_exceedance_count_bounds": [above, above + len(people) - n],
    }


def analyze(path):
    people = load_sessions(path)
    common = {pid: pair for pid, pair in people.items()
              if all(watch is not None for watch, ref in pair[0].values())}
    return {
        "participants": len(people),
        "two_entry_concordant_visits": 2 * len(people),
        "median_absolute_metamax_visit_difference_kcal": median(d for obs, d in people.values()),
        "by_device": {name: device_summary(people, name) for name in DEVICES},
        "complete_case_participants": len(common),
        "all_four_devices_present": {name: device_summary(common, name) for name in DEVICES},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.workbook), indent=2, allow_nan=False))
