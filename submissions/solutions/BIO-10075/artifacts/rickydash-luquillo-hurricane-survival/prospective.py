"""Score a registered future three-storm field trial of the Hugo injury probabilities."""

import argparse
from calendar import monthrange
from collections import defaultdict
import csv
from datetime import date
from fractions import Fraction
import json
import math

RISKS = {"Break": Fraction(115, 384), "Uprooting": Fraction(213, 384)}
POOLED = Fraction(328, 768)
THRESHOLD = Fraction(5, 1000)


def months_after(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    month += 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def evaluate(registry, outcomes):
    sites = {}
    events = set()
    for record in registry["sites"]:
        site, event = record["site"], record["event"]
        if not site or not event or site in sites or event in events:
            raise ValueError(
                "Distinct registered sites and cyclone events are required"
            )
        sites[site] = date.fromisoformat(record["storm_date"])
        events.add(event)
    planned = {}
    protocol_gap = False
    for row in registry["trees"]:
        key = row["site"], row["tag"]
        if (
            row["site"] not in sites
            or not row["tag"]
            or key in planned
            or row["injury"] not in RISKS
        ):
            raise ValueError("Invalid or duplicate tag in the registry")
        baseline = date.fromisoformat(row["baseline_date"])
        d = float(row["dbh_cm"])
        if not math.isfinite(d):
            raise ValueError("Nonfinite tree diameter")
        event = sites[row["site"]]
        if d < 10 or not event <= baseline <= months_after(event, 12):
            protocol_gap = True
        planned[key] = (row["injury"], baseline)
    seen = set()
    by = defaultdict(lambda: defaultdict(list))
    for row in outcomes:
        key = row["site"], row["tag"]
        if key not in planned or key in seen:
            raise ValueError("Unregistered or duplicate follow-up")
        seen.add(key)
        injury, baseline = planned[key]
        if row["status"] == "unascertained":
            protocol_gap = True
            continue
        if row["status"] not in {"alive", "dead"}:
            raise ValueError("Invalid tree status")
        if not row["followup_date"]:
            protocol_gap = True
            continue
        followup = date.fromisoformat(row["followup_date"])
        if not months_after(baseline, 57) <= followup <= months_after(baseline, 63):
            protocol_gap = True
            continue
        death = int(row["status"] == "dead")
        by[key[0]][injury].append((death - POOLED) ** 2 - (death - RISKS[injury]) ** 2)
    if protocol_gap or planned.keys() - seen:
        return {
            "status": "inconclusive",
            "reason": "Missing or out-of-protocol registered observations",
            "missing_tags": len(planned.keys() - seen),
        }
    scores = {}
    sizes = {}
    for site in sorted(sites):
        sizes[site] = {cls: len(by[site][cls]) for cls in RISKS}
        if min(sizes[site].values()) >= 30:
            scores[site] = (
                sum(sum(by[site][cls]) / n for cls, n in sizes[site].items()) / 2
            )
    if len(sites) < 3 or len(scores) != len(sites):
        return {
            "status": "inconclusive",
            "reason": "Insufficient independent events or injury coverage",
            "counts": sizes,
        }
    gain = sum(scores.values()) / len(scores)
    return {
        "status": "meets_prediction" if gain >= THRESHOLD else "falsified",
        "threshold": float(THRESHOLD),
        "balanced_gain": float(gain),
        "site_gains": {k: float(v) for k, v in scores.items()},
        "counts": sizes,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("registry_json")
    p.add_argument("outcomes_csv")
    args = p.parse_args()
    with open(args.registry_json, encoding="utf-8") as f:
        registry = json.load(f)
    with open(args.outcomes_csv, newline="", encoding="utf-8") as f:
        r = evaluate(registry, csv.DictReader(f))
    print(json.dumps(r, indent=2, allow_nan=False))
