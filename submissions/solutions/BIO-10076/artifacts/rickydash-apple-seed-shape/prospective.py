"""Score a preregistered future multi-orchard test of seed arrangement and fruit shape."""

import argparse
import csv
import json
from collections import defaultdict
from math import isfinite
from statistics import mean


def group(pattern):
    if len(pattern) != 5 or set(pattern) - set("01") or pattern.count("1") != 3:
        return None
    return "C" if "111" in pattern + pattern[:2] else "F"


def evaluate(registry, rows):
    orchard_ids = list(registry["orchards"])
    if len(set(orchard_ids)) != len(orchard_ids) or any(not i for i in orchard_ids):
        raise ValueError("Registered orchard IDs must be unique and nonempty")
    registered = set(orchard_ids)
    roster = [(r["orchard"], r["tree"], r["fruit"]) for r in registry["fruit"]]
    planned = set(roster)
    if len(roster) != len(planned) or any(
        o not in registered or not t or not f for o, t, f in planned
    ):
        raise ValueError("Invalid or duplicate preregistered fruit")
    missing = False
    collections = defaultdict(lambda: defaultdict(list))
    trees = defaultdict(lambda: defaultdict(set))
    seen = set()
    for row in rows:
        orchard = row["orchard"]
        tree = row["tree"]
        fruit = row["fruit"]
        if orchard not in registered or not tree or not fruit:
            raise ValueError("Unknown orchard or empty identifier")
        key = (orchard, tree, fruit)
        if key not in planned:
            raise ValueError("Fruit absent from preregistered roster")
        if key in seen:
            raise ValueError("Duplicate fruit identifier")
        seen.add(key)
        if row["status"] == "anatomically_unscorable":
            continue
        if row["status"] == "missing_measurement":
            missing = True
            continue
        if row["status"] != "measured":
            raise ValueError("Unknown measurement status")
        pattern = row["carpels"]
        if len(pattern) != 5 or set(pattern) - set("01"):
            raise ValueError("Expected a cyclic five-digit seed pattern")
        score = float(row["height_ratio"])
        if not isfinite(score) or not 0 < score <= 1:
            raise ValueError("Height ratio outside (0,1]")
        clazz = group(pattern)
        if clazz:
            collections[orchard][clazz].append(score)
            trees[orchard][clazz].add(tree)
    if missing or planned - seen:
        return {
            "status": "inconclusive",
            "reason": "Missing registered measurements",
            "omitted_fruit": len(planned - seen),
        }
    eligible = len(registered) >= 4
    record = {}
    for orchard in sorted(registered):
        counts = {k: len(collections[orchard][k]) for k in "CF"}
        tree_counts = {k: len(trees[orchard][k]) for k in "CF"}
        valid = min(counts.values()) >= 10 and min(tree_counts.values()) >= 5
        eligible = eligible and valid
        d = (
            (mean(collections[orchard]["F"]) - mean(collections[orchard]["C"]))
            if valid
            else None
        )
        record[orchard] = {
            "fruit": counts,
            "trees": tree_counts,
            "difference_F_minus_C": d,
        }
    if not eligible:
        return {
            "status": "inconclusive",
            "orchards": record,
            "reason": "Insufficient registered coverage",
        }
    effect = mean(x["difference_F_minus_C"] for x in record.values())
    return {
        "status": "meets_prediction" if round(effect, 12) >= 0.010 else "falsified",
        "orchards": record,
        "equal_orchard_difference": effect,
        "threshold": 0.010,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("registry_json")
    p.add_argument("fruit_csv")
    args = p.parse_args()
    with open(args.registry_json, encoding="utf8") as f:
        registry = json.load(f)
    with open(args.fruit_csv, newline="", encoding="utf8") as f:
        result = evaluate(registry, csv.DictReader(f))
    print(json.dumps(result, indent=2, allow_nan=False))
