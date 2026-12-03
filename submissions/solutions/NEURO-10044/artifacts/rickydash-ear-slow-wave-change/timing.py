"""Measure interpolation residuals at withheld, paired EESM23 trigger landmarks."""

import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path

import numpy as np

from epochs import rows, schedule, synchrony
from waveio import Store


def landmark_errors(store, night_results):
    groups = defaultdict(list)
    for person in store.catalog["EESM23"]["subjects"]:
        for session in ("ses-001", "ses-002"):
            prefix = f"{person}/{session}/"
            pairs = []
            for device in ("PSG", "earEEG"):
                events = rows(store, "EESM23", prefix + device + "trigger_events.tsv")
                pairs.append([int(row["onset"]) for row in events])
            scalp, ear = pairs
            if len(scalp) != len(ear) or len(scalp) < 3:
                continue
            if any(b <= a for series in pairs for a, b in zip(series, series[1:])):
                continue
            residuals = []
            for j in range(1, len(scalp) - 1):
                fraction = Fraction(
                    scalp[j] - scalp[j - 1], scalp[j + 1] - scalp[j - 1]
                )
                predicted = ear[j - 1] + fraction * (ear[j + 1] - ear[j - 1])
                residuals.append(float(abs(predicted - ear[j]) / 250))
            groups["all_matched_nights"].append(residuals)
            key = f"EESM23/{person}/{session}"
            if night_results[key]["status"] != "alignment":
                groups["passed_primary_alignment"].append(residuals)
    result = {}
    for key, samples in groups.items():
        maximums = [max(s) for s in samples]
        result[key] = {
            "nights": len(samples),
            "interior_landmarks": sum(map(len, samples)),
            "median_nightly_maximum_absolute_seconds": float(np.median(maximums)),
            "largest_absolute_seconds": max(maximums),
            "nights_exceeding_nine_seconds": sum(v > 9 for v in maximums),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    store = Store(args.cache, None)
    tested = {}
    for person in store.catalog["EESM23"]["subjects"]:
        for session in ("ses-001", "ses-002"):
            prefix = f"{person}/{session}/"
            origin, windows, _ = schedule(store, "EESM23", prefix)
            alignment, _, _ = synchrony(store, "EESM23", prefix, origin, windows)
            tested[f"EESM23/{person}/{session}"] = {
                "status": "alignment" if alignment is False else "passed"
            }
    args.output.write_text(
        json.dumps(landmark_errors(store, tested), indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
