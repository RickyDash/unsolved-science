"""Score fixed single-visit pollen medians in two later watermelon field seasons."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from statistics import mean, median

from openpyxl import load_workbook

ARMS = ("control", "extracted")
MODELS = ("external", "local_pooled", "local_protocol")
BASELINE = 21
YEARS = (2012, 2013)


def read_visits(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book["Apis"].values
        cols = next(rows)
        visits, keys = [], set()
        for cells in rows:
            if not any(value is not None for value in cells):
                continue
            src = dict(zip(cols, cells))
            year, farm, flower = src["year"], src["farm"], src["flower.id"]
            arm = src["treatment"]
            if year not in (2011, *YEARS) or arm not in ARMS or not farm or flower is None:
                raise ValueError("Incomplete or unrecognized field design")
            if (src["bee.genus"], src["bee.sex"]) != ("Apis", "F"):
                raise ValueError("The Apis worksheet contains a different visitor class")
            key = (year, farm, flower)
            if key in keys:
                raise ValueError(f"Repeated flower in one farm-year: {key}")
            keys.add(key)
            pollen = src["stigma.pollen"]
            if pollen is not None and (
                not isinstance(pollen, (int, float)) or pollen < 0 or not float(pollen).is_integer()
            ):
                raise ValueError(f"Invalid pollen count in {key}: {pollen!r}")
            day = src["date"]
            if day is not None and (not isinstance(day, (date, datetime)) or day.year != year):
                raise ValueError(f"Invalid calendar date for {key}")
            visits.append(
                {
                    "year": year,
                    "farm": farm,
                    "flower": flower,
                    "protocol": arm,
                    "date": day.strftime("%Y-%m-%d") if day else "",
                    "pollen": int(pollen) if pollen is not None else None,
                }
            )
        return visits
    finally:
        book.close()


def calibrate(rows):
    known = [r for r in rows if r["pollen"] is not None]
    if not known or any(r["year"] != 2011 for r in known):
        raise ValueError("Calibration requires 2011 counts")
    return {
        "external": BASELINE,
        "local_pooled": median(r["pollen"] for r in known),
        "local_protocol": {a: median(r["pollen"] for r in known if r["protocol"] == a) for a in ARMS},
    }


def forecast(rows, frozen):
    return [
        dict(
            r,
            external=frozen["external"],
            local_pooled=frozen["local_pooled"],
            local_protocol=frozen["local_protocol"][r["protocol"]],
        )
        for r in rows
    ]


def errors(rows):
    known = [r for r in rows if r["pollen"] is not None]
    if not known:
        raise ValueError("Cannot score a group with no observed counts")
    values = {m: mean(abs(r["pollen"] - r[m]) for r in known) for m in MODELS}
    values["protocol_minus_pooled"] = values["local_protocol"] - values["local_pooled"]
    values["protocol_minus_external"] = values["local_protocol"] - values["external"]
    values["pooled_minus_external"] = values["local_pooled"] - values["external"]
    return values


def average(items):
    return {k: mean(v[k] for v in items) for k in items[0]}


def evaluate(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["year"], r["protocol"])].append(r)
    if set(groups) != {(y, a) for y in YEARS for a in ARMS}:
        raise ValueError("Missing later year or protocol")
    table, cell_scores = [], {}
    for (yr, arm), group in sorted(groups.items()):
        scores = errors(group)
        cell_scores[yr, arm] = scores
        observed = [r["pollen"] for r in group if r["pollen"] is not None]
        center = median(observed)
        sites = {r["farm"] for r in group}
        if len(sites) != 1:
            raise ValueError("The published year/protocol design has multiple farm codes in one cell")
        entry = {
            "year": yr,
            "farm": next(iter(sites)),
            "protocol": arm,
            "observed_n": len(observed),
            "missing_n": len(group) - len(observed),
            "observed_median": center,
            "cell_median_mae": mean(abs(p - center) for p in observed),
            **scores,
        }
        for m in MODELS:
            target = group[0][m]
            entry[m + "_forecast"] = target
            entry[m + "_below"] = sum(p < target for p in observed)
            entry[m + "_equal"] = sum(p == target for p in observed)
            entry[m + "_above"] = sum(p > target for p in observed)
        table.append(entry)
    by_year = {str(y): average([cell_scores[y, a] for a in ARMS]) for y in YEARS}
    by_arm = {a: average([cell_scores[y, a] for y in YEARS]) for a in ARMS}
    return {
        "equal_year_and_protocol": average(list(by_year.values())),
        "by_year": by_year,
        "by_protocol": by_arm,
        "flower_weighted": errors(rows),
        "cells": table,
    }


def difference_bounds(rows, other):
    groups = defaultdict(list)
    for r in rows:
        p, q, y = r["local_protocol"], r[other], r["pollen"]
        if y is None:
            width = abs(p - q)
            lo, hi = -width, width
        else:
            lo = hi = abs(y - p) - abs(y - q)
        groups[r["year"], r["protocol"]].append((lo, hi))
    cells = {
        key: [mean(t[0] for t in values), mean(t[1] for t in values)]
        for key, values in sorted(groups.items())
    }
    return {
        "lower": mean(v[0] for v in cells.values()),
        "upper": mean(v[1] for v in cells.values()),
        "by_cell": {f"{y}/{a}": {"lower": lo, "upper": hi} for (y, a), (lo, hi) in cells.items()},
    }


def sensitivity(train, test, predictions):
    dates = sorted({r["date"] for r in train if r["date"]})
    protocols_by_day = defaultdict(set)
    for r in train:
        if r["date"] and r["pollen"] is not None:
            protocols_by_day[r["date"]].add(r["protocol"])
    shared_days = sorted(k for k, v in protocols_by_day.items() if v == set(ARMS))

    def fit_and_score(records):
        frozen = calibrate(records)
        return {
            "training_n": sum(r["pollen"] is not None for r in records),
            "frozen": frozen,
            "mae": evaluate(forecast(test, frozen))["equal_year_and_protocol"],
        }

    omissions = {day: fit_and_score([r for r in train if r["date"] != day]) for day in dates}
    paired = fit_and_score([r for r in train if r["date"] in shared_days])
    dated = fit_and_score([r for r in train if r["date"]])
    subsets = defaultdict(list)
    for r in predictions:
        if r["year"] == 2013:
            if not r["date"]:
                raise ValueError("The date-balanced 2013 check requires a date for each visit")
            subsets[r["protocol"], r["date"]].append(r)
    arm_scores = [average([errors(g) for (arm, _), g in subsets.items() if arm == a]) for a in ARMS]
    return {
        "omit_one_training_date": omissions,
        "omit_undated_training": dated,
        "shared_training_dates": shared_days,
        "shared_training_dates_only": paired,
        "date_balanced_2013": average(arm_scores),
    }


def write_table(path, records):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=Path("input/watermelon.data.xlsx"))
    p.add_argument("--out", type=Path, default=Path("results"))
    args = p.parse_args()
    rows = read_visits(args.input)
    train = [r for r in rows if r["year"] == 2011]
    test = [r for r in rows if r["year"] in YEARS]
    frozen = calibrate(train)
    pred = forecast(test, frozen)
    scored = evaluate(pred)
    support = {}
    for year in (2011, *YEARS):
        subset = [r for r in rows if r["year"] == year]
        support[str(year)] = {
            "rows": len(subset),
            "known_pollen": sum(r["pollen"] is not None for r in subset),
            "dated": sum(bool(r["date"]) for r in subset),
            "dates": sorted({r["date"] for r in subset if r["date"]}),
            "protocol_n": dict(Counter(r["protocol"] for r in subset)),
            "farms": sorted({r["farm"] for r in subset}),
        }
    report = {
        "field_support": support,
        "frozen": frozen,
        "holdout": scored,
        "full_cohort_difference_bounds": {
            m: difference_bounds(pred, m) for m in ("local_pooled", "external")
        },
        "sensitivity": sensitivity(train, test, pred),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "scores.json").write_text(
        json.dumps(report, indent=2, allow_nan=False, ensure_ascii=False) + "\n"
    )
    write_table(args.out / "visits.csv", pred)
    write_table(args.out / "cells.csv", scored["cells"])
    print("Frozen medians", frozen)
    print("Later protocol minus pooled MAE", scored["equal_year_and_protocol"]["protocol_minus_pooled"])


if __name__ == "__main__":
    main()
