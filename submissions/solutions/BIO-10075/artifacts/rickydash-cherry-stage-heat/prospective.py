"""Score the registered paired garden test from a pre-bloom roster, observations and weather."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from statistics import mean

BASE = Decimal("2.8")
TARGET = Decimal("10.8")


def read_csv(path, required):
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not set(required).issubset(reader.fieldnames):
            raise ValueError(f"Missing columns in {path.name}: {', '.join(required)}")
        return list(reader)


def key(row):
    garden = row["garden"].strip()
    tree = row["tree"].strip()
    year = int(row["year"])
    if not (garden and tree and 1 <= year <= 9999):
        raise ValueError("Each enrolled tree-season needs a garden, a tree identifier and a year.")
    return garden, tree, year


def bloom_date(start, garden, heat):
    total = Decimal(0)
    day = start
    while total < TARGET:
        day += timedelta(days=1)
        if (garden, day) not in heat:
            raise ValueError(f"Missing weather before a threshold crossing at {garden} on {day}.")
        total += heat[garden, day]
    return day


def evaluate(roster, observations, weather):
    enrolled = set()
    seasons = defaultdict(lambda: defaultdict(set))
    for row in roster:
        identity = key(row)
        if identity in enrolled:
            raise ValueError(f"Duplicate enrolled tree-season {identity}.")
        enrolled.add(identity)
        garden, tree, year = identity
        seasons[garden][year].add(tree)
    if len(seasons) < 4:
        raise ValueError("At least four registered gardens are required.")
    for garden, years in seasons.items():
        if len(years) < 2 or len(set.intersection(*years.values())) < 10:
            raise ValueError(f"{garden} needs two or more seasons with ten or more common trees.")

    heat = {}
    for row in weather:
        garden = row["garden"].strip()
        day = date.fromisoformat(row["date"])
        lo, hi = Decimal(row["tmin_c"]), Decimal(row["tmax_c"])
        if not garden or not lo.is_finite() or not hi.is_finite() or hi < lo:
            raise ValueError(f"Invalid temperature pair for {garden} on {day}.")
        if (garden, day) in heat:
            raise ValueError(f"Duplicate temperature pair for {garden} on {day}.")
        heat[garden, day] = max(Decimal(0), (lo + hi) / 2 - BASE)

    seen = set()
    gains = defaultdict(list)
    for row in observations:
        identity = key(row)
        garden, tree, year = identity
        if identity not in enrolled or identity in seen:
            raise ValueError(f"Unregistered or duplicated observation for {identity}.")
        seen.add(identity)
        first, seventy, peak = [date.fromisoformat(row[name]) for name in ("first_puffy","puffy70","peak70")]
        if first.year != year or not first <= seventy <= peak:
            raise ValueError(f"Inconsistent landmark dates for {identity}.")
        early_error = abs((bloom_date(first, garden, heat) - peak).days)
        late_error = abs((bloom_date(seventy, garden, heat) - peak).days)
        gains[garden, year].append(Fraction(late_error - early_error))
    if seen != enrolled:
        raise ValueError(f"{len(enrolled - seen)} enrolled tree-seasons lack their paired field dates.")
    garden_gains = {garden: mean(mean(gains[garden, y]) for y in years) for garden, years in seasons.items()}
    overall = mean(garden_gains.values())
    positive = sum(g > 0 for g in garden_gains.values())
    supported = overall >= 1 and 4 * positive >= 3 * len(seasons)
    return {"status":"supported" if supported else "falsified", "tree_seasons":len(seen),
            "garden_seasons":len(gains), "gardens":len(garden_gains), "positive_gardens":positive,
            "mean_gain_days":float(overall), "by_garden_days":{g:float(x) for g,x in sorted(garden_gains.items())}}


def score(roster, observations, weather):
    try:
        return evaluate(roster, observations, weather)
    except (KeyError, ValueError, TypeError, InvalidOperation, AttributeError, OverflowError) as error:
        return {"status":"inconclusive", "reason":str(error)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("roster", "observations", "weather"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        fields = ["garden", "tree", "year"]
        result = score(read_csv(args.roster, fields),
                       read_csv(args.observations, [*fields, "first_puffy","puffy70","peak70"]),
                       read_csv(args.weather, ["garden","date","tmin_c","tmax_c"]))
    except (OSError, ValueError, csv.Error) as error:
        result = {"status":"inconclusive", "reason":str(error)}
    print(json.dumps(result, indent=2, allow_nan=False))
