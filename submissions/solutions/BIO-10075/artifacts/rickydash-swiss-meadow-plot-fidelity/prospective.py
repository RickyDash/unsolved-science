"""Score the registered four-year hay-transfer trial at new sites from two permanent plots."""

import argparse
from collections import defaultdict
import csv
from datetime import date
from fractions import Fraction
import json
from pathlib import Path

PLOTS = ("site", "arm", "meadow", "plot_a", "plot_b", "treatment_date")
BASELINE = ("site", "meadow", "taxon", "origin", "baseline_date")
FOLLOWUP = ("site", "meadow", "taxon", "plot", "survey_date", "status")
ARMS = ("harrow", "plough")


def table(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or sorted(reader.fieldnames) != sorted(columns):
            raise ValueError(f"Expected {', '.join(columns)} in {path.name}")
        for i, row in enumerate(reader,2):
            if None in row or any(not row[k] or not row[k].strip() for k in columns):
                raise ValueError(f"Blank or extra field in {path.name} at line {i}")
            yield {k:row[k].strip() for k in columns}


def enroll(roster):
    meadows = {}
    assignment = defaultdict(dict)
    for row in roster:
        site, arm, meadow = row["site"], row["arm"], row["meadow"]
        key = (site, meadow)
        plots = (row["plot_a"], row["plot_b"])
        if arm not in ARMS or len(set(plots)) != 2 or key in meadows or arm in assignment[site]:
            raise ValueError("Inconsistent site, treatment or physical plot registration")
        meadows[key] = (plots, date.fromisoformat(row["treatment_date"]))
        assignment[site][arm]=meadow
    if len(assignment) < 12 or any(set(v)!=set(ARMS) for v in assignment.values()):
        raise ValueError("The registered trial requires both meadows at every site and at least twelve sites")
    for site, arms in assignment.items():
        if len({meadows[site,m][1].year for m in arms.values()}) != 1:
            raise ValueError("The two meadows within a site must have the same restoration year")
    return meadows, assignment


def score_trial(roster, baseline, followup):
    meadows, assignment = enroll(roster)
    origins = {}
    baseline_dates = {}
    taxa_by_meadow = defaultdict(list)
    for row in baseline:
        meadow = row["site"], row["meadow"]
        taxon = row["taxon"]
        key = (*meadow,taxon)
        if meadow not in meadows or key in origins:
            raise ValueError("Unregistered meadow or duplicate baseline taxon")
        points, start = meadows[meadow]
        day = date.fromisoformat(row["baseline_date"])
        if day >= start or day.month not in (5,6) or row["origin"] not in points:
            raise ValueError("Invalid baseline date or physical origin")
        if baseline_dates.setdefault(meadow,day) != day:
            raise ValueError("Baseline dates disagree within the registered meadow survey")
        origins[key]=row["origin"]
        taxa_by_meadow[meadow].append(taxon)
    if set(taxa_by_meadow) != set(meadows):
        raise ValueError("Missing baseline taxon cohort in a registered meadow")
    for site, arms in assignment.items():
        if len({baseline_dates[site,m].year for m in arms.values()}) != 1:
            raise ValueError("Baseline years differ between the two meadows of a site")
    terminal = {}
    survey_dates = {}
    for row in followup:
        meadow = row["site"],row["meadow"]
        key = (*meadow,row["taxon"])
        observation = (*key,row["plot"])
        if key not in origins or observation in terminal:
            raise ValueError("Unregistered or duplicate follow-up observation")
        points, start = meadows[meadow]
        day = date.fromisoformat(row["survey_date"])
        if (row["plot"] not in points or row["status"] not in ("present","absent")
                or day.year != start.year+4 or day.month not in (5,6)):
            raise ValueError("Unresolved, out-of-window or unmatched terminal observation")
        if survey_dates.setdefault((*meadow,row["plot"]),day) != day:
            raise ValueError("Follow-up dates disagree within a physical plot")
        terminal[observation] = row["status"] == "present"
    if len(terminal) != 2*len(origins):
        raise ValueError("A registered taxon is missing an assessment at one or both positions")
    differences = []
    by_site = {}
    for site, arms in sorted(assignment.items()):
        arm_scores = {}
        for arm, meadow_id in arms.items():
            meadow = site, meadow_id
            lhs, rhs = meadows[meadow][0]
            total = 0
            for taxon in taxa_by_meadow[meadow]:
                key = (*meadow,taxon)
                d = terminal[*key,lhs] - terminal[*key,rhs]
                total += d if origins[key] == lhs else -d
            arm_scores[arm] = Fraction(100*total,len(taxa_by_meadow[meadow]))
        diff=arm_scores["harrow"]-arm_scores["plough"]
        differences.append(diff)
        by_site[site]={"harrow_pp":float(arm_scores["harrow"]), "plough_pp":float(arm_scores["plough"]),
                       "harrow_minus_plough_pp":float(diff)}
    value = sum(differences)/len(differences)
    return {"outcome":"met" if value>=5 else "falsified", "equal_site_difference_pp":float(value),
            "sites":len(differences), "registered_taxon_origins":len(origins), "by_site":by_site}


def score(roster, baseline, followup):
    try:
        return score_trial(roster,baseline,followup)
    except (ValueError, KeyError) as error:
        return {"outcome":"inconclusive","reason":str(error)}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("plots", "baseline", "followup"):
        parser.add_argument(name, type=Path)
    args=parser.parse_args()
    print(json.dumps(score(table(args.plots,PLOTS), table(args.baseline,BASELINE),
                           table(args.followup,FOLLOWUP)),indent=2,allow_nan=False))
