"""Score GRDC wheat anthesis calendars and heading-date conversions on held-out states."""
import argparse
import bisect
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from statistics import mean, median

from openpyxl import load_workbook


DATA_SHA256 = "31493aca6b754038fb6681515107cc13646090b8c77e636e97fa73e1fdef56af"
STATES = ("new_south_wales", "south_australia", "victoria", "western_australia")


@dataclass(frozen=True)
class Cell:
    year: int
    state: str
    cultivar: str
    habit: str
    sow_day: int  # days from March 1 in the trial year (no leap-year offset)
    duration: float  # median days from sowing to measured anthesis
    lag: float | None  # median within-plot anthesis minus heading date


def read_cells(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DATA_SHA256:
        raise ValueError("Input differs from GRDC archive version 1")
    book = load_workbook(path, read_only=True, data_only=True)
    rows = book["Data"].values
    names = next(rows)
    plots = Counter()
    durations, lags = defaultdict(list), defaultdict(list)
    identities = set()
    for row in rows:
        record = dict(zip(names, row))
        if record["species"] != "wheat":
            continue
        uid = record["unique"]
        if uid in identities:
            raise ValueError(f"Duplicate wheat plot ID: {uid}")
        identities.add(uid)
        year, state = record["year"], record["state"]
        plots["wheat"] += 1
        if state not in STATES or year not in (2019, 2020):
            raise ValueError("Unrecognized trial")
        flower = record["anthesis"]
        if not isinstance(flower, datetime):
            if flower not in ("NA", None):
                raise ValueError(f"Invalid date: {flower}")
            continue
        plots["direct_anthesis"] += 1
        sow = record["sowing"].date()
        if flower.date() < sow or sow.year != year:
            raise ValueError("Invalid sowing or flowering date")
        key = (year, state, record["variety"], record["habit"], (sow - date(year, 3, 1)).days)
        durations[key].append((flower.date() - sow).days)
        head = record["heading"]
        if isinstance(head, datetime):
            plots["paired_heading_anthesis"] += 1
            lag = (flower - head).days
            plots["anthesis_before_heading"] += int(lag < 0)
            lags[key].append(lag)
    book.close()
    cells = [Cell(*k, median(v), median(lags[k]) if lags[k] else None)
             for k, v in sorted(durations.items())]
    return cells, dict(plots)


def date_curve(cells):
    by_day = defaultdict(list)
    for cell in cells:
        by_day[cell.sow_day].append(cell.duration)
    return sorted((day, median(values)) for day, values in by_day.items())


def interpolate(curve, day):
    # Endpoint values carry forward/backward. The common-range sensitivity drops clamped dates.
    xs, ys = zip(*curve)
    pos = bisect.bisect_left(xs, day)
    if pos == 0:
        return ys[0]
    if pos == len(xs):
        return ys[-1]
    fraction = (day - xs[pos - 1]) / (xs[pos] - xs[pos - 1])
    return ys[pos - 1] + fraction * (ys[pos] - ys[pos - 1])


def summarize(errors):
    if not errors:
        return {"n": 0}
    return {
        "n": len(errors),
        "mae_days": mean(abs(e) for e in errors),
        "bias_days_predicted_minus_observed": mean(errors),
        "fraction_within_7_days": mean(abs(e) <= 7 for e in errors),
    }


def score_fold(cells, state, year):
    train = [c for c in cells if c.state != state and c.year != year]
    test = [c for c in cells if c.state == state and c.year == year]
    training_states = sorted({c.state for c in train})
    training_curves = {}
    state_lags = []
    for st in training_states:
        local = [c for c in train if c.state == st]
        state_lags.append(median(c.lag for c in local if c.lag is not None))
        for cultivar, habit in sorted({(c.cultivar, c.habit) for c in local}):
            training_curves[st, cultivar] = (
                date_curve(local),
                date_curve(c for c in local if c.habit == habit),
                date_curve(c for c in local if c.cultivar == cultivar),
            )
    lag_estimate = median(state_lags)
    errors, interior, paired = defaultdict(list), defaultdict(list), defaultdict(list)
    for cell in test:
        if cell.lag is not None:
            paired["heading_date"].append(-cell.lag)
            paired["heading_plus_training_lag"].append(lag_estimate - cell.lag)
        predictions = defaultdict(list)
        in_range = True
        for st in training_states:
            curves = training_curves.get((st, cell.cultivar))
            if not curves or len(curves[-1]) < 2:
                continue
            for model, curve in zip(("all_cultivars", "growth_habit", "cultivar"), curves):
                predictions[model].append(interpolate(curve, cell.sow_day))
                in_range &= curve[0][0] <= cell.sow_day <= curve[-1][0]
        if len(predictions["cultivar"]) < 2:
            continue
        for model, values in predictions.items():
            err = median(values) - cell.duration
            errors[model].append(err)
            if in_range:
                interior[model].append(err)
    return {
        "test_state": state, "test_year": year, "training_year": train[0].year,
        "training_states": training_states, "direct_anthesis_cells": len(test),
        "calendar": {m: summarize(es) for m, es in errors.items()},
        "calendar_all_curves_in_range": {m: summarize(es) for m, es in interior.items()},
        "heading_conversion": {m: summarize(es) for m, es in paired.items()},
        "training_lag_days": lag_estimate,
        "paired_cells_anthesis_before_heading": sum(c.lag is not None and c.lag < 0 for c in test),
    }


def macro(folds, comparison):
    methods = folds[0][comparison]
    return {name: {
        "cells": sum(f[comparison][name]["n"] for f in folds),
        "equal_state_mae_days": mean(f[comparison][name]["mae_days"] for f in folds),
        "equal_state_bias_days": mean(f[comparison][name]["bias_days_predicted_minus_observed"] for f in folds),
    } for name in methods}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path, help="Version 1 NPI field experiment .xlsx")
    args = parser.parse_args()
    cells, counts = read_cells(args.workbook)
    result = {"dataset_sha256": DATA_SHA256, "plots": counts,
              "unit": "one median per trial-state, year, cultivar and actual sowing date"}
    for year, direction in [(2020, "forward_2019_to_2020"), (2019, "reverse_sensitivity")]:
        folds = [score_fold(cells, state, year) for state in STATES]
        result[direction] = {"folds": folds, "summary": {
            comp: macro(folds, comp)
            for comp in ("calendar", "calendar_all_curves_in_range", "heading_conversion")
        }}
    def rounded(obj):
        if isinstance(obj, dict):
            return {key: rounded(value) for key, value in obj.items()}
        if isinstance(obj, list):
            return [rounded(value) for value in obj]
        return round(obj, 6) if isinstance(obj, float) else obj
    print(json.dumps(rounded(result), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
