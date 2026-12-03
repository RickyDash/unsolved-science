"""Score a registered two-species field harvest against the frozen five-point prediction."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
from fractions import Fraction
from itertools import product
import json
from pathlib import Path

SPECIES = ("Sapindus saponaria", "Cymbopetalum baillonii")
TREATMENTS = tuple(product(("Covered", "Exposed"), ("Protected", "Unprotected")))
REGISTER = ("site", "parent", "subplot", "aboveground", "belowground", "species", "tag", "sown_date")
CENSUS = ("site", "tag", "survey_date", "status")


def read_csv(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None or sorted(reader.fieldnames) != sorted(fields):
            raise ValueError(f"Expected columns {', '.join(fields)} in {path.name}")
        for line, row in enumerate(reader, 2):
            if None in row or any(not row.get(k, "").strip() for k in fields):
                raise ValueError(f"Missing or extra value in {path.name} at line {line}")
            yield row


def enroll(register):
    tags = {}
    lots = Counter()
    plots = defaultdict(dict)
    for row in register:
        site, parent, subplot, species, tag = (row[k] for k in ("site", "parent", "subplot", "species", "tag"))
        treatment = row["aboveground"], row["belowground"]
        if not all((site, parent, subplot, tag)) or (site, tag) in tags:
            raise ValueError("Missing or duplicate registered identity")
        if species not in SPECIES or treatment not in TREATMENTS:
            raise ValueError("Unknown species or treatment")
        if plots[site].setdefault(parent, subplot) != subplot:
            raise ValueError("A selected parent has multiple physical subplots")
        lot = site, parent, treatment, species
        tags[site, tag] = lot, date.fromisoformat(row["sown_date"])
        lots[lot] += 1
    if len(plots) < 2 or any(len(parents) < 8 for parents in plots.values()):
        raise ValueError("At least two sites and eight distinct parents per site are required")
    for site, parents in plots.items():
        for parent, treatment, species in product(parents, TREATMENTS, SPECIES):
            if lots[site, parent, treatment, species] != 10:
                raise ValueError("Every registered lot must have exactly ten seed tags")
    return tags, plots


def assess(register, census):
    tags, plots = enroll(register)
    recovered = Counter()
    seen = set()
    for row in census:
        key = row["site"], row["tag"]
        if key not in tags or key in seen:
            raise ValueError("Unregistered or duplicate terminal observation")
        lot, start = tags[key]
        elapsed = (date.fromisoformat(row["survey_date"]) - start).days
        if abs(elapsed - 712) > 14 or row["status"] not in ("recovered", "checked_empty"):
            raise ValueError("An outcome is unresolved or outside the registered harvest window")
        seen.add(key)
        recovered[lot] += row["status"] == "recovered"
    if set(tags) != seen:
        raise ValueError("At least one registered seed lacks a terminal observation")
    gains = []
    site_scores = {}
    for site, parents in sorted(plots.items()):
        same = different = 0
        n = len(parents)
        for treatment in TREATMENTS:
            left = {p for p in parents if recovered[site, p, treatment, SPECIES[0]] == 0}
            right = {p for p in parents if recovered[site, p, treatment, SPECIES[1]] == 0}
            both = len(left & right)
            same += both
            different += len(left) * len(right) - both
        observed = Fraction(100 * same, len(TREATMENTS) * n)
        reference = Fraction(100 * different, len(TREATMENTS) * n * (n - 1))
        excess = observed - reference
        gains.append(excess)
        site_scores[site] = {"parents":n, "same_empty_percent":float(observed),
                             "reference_empty_percent":float(reference), "excess_pp":float(excess)}
    average = sum(gains) / len(gains)
    return {"outcome":"met" if average >= 5 else "falsified", "equal_site_excess_pp":float(average),
            "sites":site_scores, "registered_seeds":len(tags)}


def score(register, census):
    try:
        return assess(register, census)
    except (ValueError, KeyError) as error:
        return {"outcome":"inconclusive", "reason":str(error)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registration", type=Path)
    parser.add_argument("census", type=Path)
    args = parser.parse_args()
    print(json.dumps(score(read_csv(args.registration, REGISTER), read_csv(args.census, CENSUS)),
                     indent=2, allow_nan=False))
