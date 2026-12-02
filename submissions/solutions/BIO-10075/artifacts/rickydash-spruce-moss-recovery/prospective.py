"""Score the first registered qualifying water rise per plot at independent bogs."""
import argparse
import csv
from collections import defaultdict
from fractions import Fraction as Q
import json
from pathlib import Path
from statistics import mean


def read_rows(path, required):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = set(required) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing columns in {path.name}: {sorted(missing)}")
        return list(reader)


def cover_value(text):
    value = Q(text)
    if not 0 <= value <= 100:
        raise ValueError("Cover must be a percentage between 0 and 100")
    return value


def score(roster, followup):
    key_fields = ("bog", "plot", "year")
    counts = ("prior_jul_days", "prior_aug_days", "jul_days", "aug_days")
    roots = read_rows(roster, key_fields + ("warming_c", "baseline_cover", "prior_summer_m", "current_summer_m") + counts)
    outcomes = read_rows(followup, key_fields + ("autumn_cover", "next_autumn_cover"))
    enrolled = {}
    plots = set()
    for row in roots:
        key = row["bog"], row["plot"], int(row["year"])
        if not all(key[:2]) or key[:2] in plots:
            raise ValueError("The dated roster must contain one first qualifying event per identified bog and plot")
        plots.add(key[:2])
        baseline = cover_value(row["baseline_cover"])
        if baseline >= 50 or Q(row["warming_c"]) <= 0:
            raise ValueError(f"Ineligible cover or warming at {key}")
        if any(not 25 <= int(row[k]) <= 31 for k in counts):
            raise ValueError(f"Insufficient or invalid daily water coverage at {key}")
        if Q(row["current_summer_m"]) - Q(row["prior_summer_m"]) < Q(1,10):
            raise ValueError(f"Summer water rise below 10 cm at {key}")
        enrolled[key] = baseline
    observed = {}
    for row in outcomes:
        key = row["bog"], row["plot"], int(row["year"])
        if key not in enrolled or key in observed:
            raise ValueError(f"Unregistered or duplicate observation at {key}")
        observed[key] = [None if not row[k].strip() else cover_value(row[k])
                         for k in ("autumn_cover", "next_autumn_cover")]
    groups = defaultdict(list)
    for key, baseline in enrolled.items():
        follow = observed.get(key, [None,None])
        if any(v is not None and v-baseline < 10 for v in follow):
            status = 0
        elif None in follow:
            status = None
        else:
            status = 1
        groups[key[0]].append(status)
    counts_by_bog = {k:len(v) for k,v in sorted(groups.items())}
    adequate = len(enrolled) >= 12 and len(groups) >= 3 and min(counts_by_bog.values(),default=0) >= 2
    bounds = []
    for fill in (0,1):
        rates = [Q(sum(fill if v is None else v for v in group),len(group)) for group in groups.values()]
        bounds.append(mean(rates) if rates else None)
    label = "unresolved"
    if adequate and bounds[1] <= Q(1,4):
        label = "supported in registered panel"
    if adequate and bounds[0] > Q(1,4):
        label = "falsified in registered panel"
    return {"plots":len(enrolled),"plots_by_bog":counts_by_bog,"design_coverage_met":adequate,
            "unknown_sustained":sum(v is None for group in groups.values() for v in group),
            "equal_bog_frequency_bounds":[None if b is None else float(b) for b in bounds],"result":label}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster",type=Path)
    parser.add_argument("followup",type=Path)
    a=parser.parse_args()
    print(json.dumps(score(a.roster,a.followup),indent=2))
