"""Summarize the preregistered, fruit-level shape comparison from the archived ledger."""

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean, median

SHAPES = ["primary", "inner", "outer", "coarse", "transverse", "transverse_photo"]


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def summary(values):
    return {
        "n": len(values),
        "mean": mean(values),
        "median": median(values),
        "minimum": min(values),
        "maximum": max(values),
    }


def score(ledger, measures):
    ids = [int(r["apple"]) for r in ledger]
    if len(ids) != 104 or len(set(ids)) != len(ids) or set(ids) & {9, 65, 120}:
        raise ValueError("Unexpected analysis frame")
    groups = {int(r["apple"]): r["class"] for r in ledger}
    if not set(groups.values()) <= {"C", "F", "outside", "unresolved"}:
        raise ValueError("Unfinished classifications")
    expected = {i for i, cl in groups.items() if cl in {"C", "F"}}
    got = [int(r["apple"]) for r in measures]
    if set(got) != expected or len(got) != len(expected):
        raise ValueError("Measurement-eligibility mismatch")
    results = {}
    for key in SHAPES:
        sets = {"C": [], "F": []}
        for r in measures:
            value = float(r[key])
            if not math.isfinite(value) or not 0 < value <= 1:
                raise ValueError("Invalid exterior shape ratio")
            sets[groups[int(r["apple"])]].append(value)
        c, f = sets["C"], sets["F"]
        if not c or not f:
            raise ValueError("Both arrangements are required")
        pairs = len(f) * len(c)
        wins = sum(v > w for v in f for w in c)
        ties = sum(v == w for v in f for w in c)
        delta = mean(f) - mean(c)
        differences = []
        for cs, fs in [(c[:j] + c[j + 1 :], f) for j in range(len(c))] + [
            (c, f[:j] + f[j + 1 :]) for j in range(len(f))
        ]:
            if cs and fs:
                differences.append(mean(fs) - mean(cs))
        results[key] = {
            "C": summary(c),
            "F": summary(f),
            "mean_F_minus_C": delta,
            "median_F_minus_C": median(f) - median(c),
            "cross_class_pairs": pairs,
            "F_higher": wins,
            "ties": ties,
            "P_F_higher_ties_half": (wins + 0.5 * ties) / pairs,
            "leave_one_fruit_out_range": [min(differences), max(differences)]
            if differences
            else None,
        }
    return {
        "eligible_frame": len(ledger),
        "coverage": dict(Counter(groups.values())),
        "decisions": dict(Counter(r["decision"] for r in ledger)),
        "measurement_summaries": results,
        "max_pairwise_absolute_CT_vs_photo_transverse": max(
            abs(float(r["transverse"]) - float(r["transverse_photo"])) for r in measures
        ),
        "mean_absolute_CT_vs_photo_transverse": mean(
            abs(float(r["transverse"]) - float(r["transverse_photo"])) for r in measures
        ),
        "max_primary_fine_vs_coarse": max(
            abs(float(r["primary"]) - float(r["coarse"])) for r in measures
        ),
        "source_harvests": 1,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    value = score(read(args.input / "roster.csv"), read(args.input / "shape.csv"))
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
