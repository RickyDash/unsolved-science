"""Score a separately registered, complete field cohort with frozen Kruger probabilities."""
import argparse
import calendar
from collections import Counter, defaultdict
import csv
from datetime import date
import json
import math
from pathlib import Path
from statistics import fmean


def field_date(value):
    return date.fromisoformat(value)


def add_months(day, count):
    year, index = divmod(day.year * 12 + day.month - 1 + count, 12)
    month = index + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def key(row, fields):
    result = tuple(row[k].strip() for k in fields)
    if not all(result):
        raise ValueError("A registered identifier is blank.")
    return result


def unique(rows, fields):
    result = {}
    for row in rows:
        identity = key(row, fields)
        if identity in result:
            raise ValueError("A registered identifier occurs more than once.")
        result[identity] = row
    return result


def score(events, baseline, outcomes, coefficients):
    event_dates = {}
    gains = defaultdict(list)
    bands = defaultdict(Counter)
    event_keys = unique(events, ("reserve", "fire"))
    if len(event_keys) < 3 or len({k[0] for k in event_keys}) != len(event_keys):
        raise ValueError("At least three distinct reserves with one registered fire each are required.")
    for k, r in event_keys.items():
        day = field_date(r["fire_date"])
        if not field_date(r["late_start"]) <= day <= field_date(r["late_end"]):
            raise ValueError("A fire occurred outside its registered late-dry-season calendar.")
        event_dates[k] = day
    fields = ("reserve", "fire", "tag")
    stems, fates = unique(baseline, fields), unique(outcomes, fields)
    if set(stems) != set(fates) or {k[:2] for k in stems} != set(event_keys):
        raise ValueError("The registered reserve or stem roster differs from complete follow-up.")
    for k, stem in stems.items():
        event = event_dates[k[:2]]
        height = float(stem["height_m"])
        if not .5 <= height <= 2.54 or field_date(stem["height_date"]) >= event:
            raise ValueError("Each stem needs an eligible pre-fire height.")
        fate = fates[k]
        visit = field_date(fate["visit"])
        if not add_months(event, 6) <= visit <= add_months(event, 12):
            raise ValueError("A visit falls outside the registered 6–12 month window.")
        if fate["exposed"] != "yes" or fate["following_growing_season"] != "yes":
            raise ValueError("A stem lacks known exposure or a following growing-season visit.")
        if fate["stem_status"] not in {"persisted", "topkilled"} or fate["basal_regrowth"] not in {"yes", "no"}:
            raise ValueError("A stem needs an ascertained fate and separately recorded basal regrowth.")
        observed = int(fate["stem_status"] == "persisted")
        error = {}
        for model, x in (("continuous", math.log(height)), ("onset_2m", max(0, math.log(height / 2)))):
            par = coefficients[model]
            p = 1 / (1 + math.exp(-(par["intercept"] + par["slope"] * x)))
            error[model] = (p - observed) ** 2
        gains[k[0]].append(error["onset_2m"] - error["continuous"])
        bands[k[0]][int(height >= 1) + int(height >= 2)] += 1
    for reserve, values in gains.items():
        if len(values) < 40 or min(bands[reserve][i] for i in range(3)) < 10:
            raise ValueError("Every reserve needs 40 stems with at least 10 per height band.")
    per_reserve = {site: fmean(values) for site, values in sorted(gains.items())}
    gain = fmean(per_reserve.values())
    return {"outcome": "supports" if gain >= .005 else "falsifies",
            "registered_reserves": len(gains), "stems": len(stems),
            "reserve_gains": per_reserve, "equal_reserve_brier_gain": gain, "criterion": .005}


def evaluate(events, baseline, outcomes, coefficients):
    try:
        return score(events, baseline, outcomes, coefficients)
    except (KeyError, ValueError) as error:
        return {"outcome": "inconclusive", "reason": str(error)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for table in ("events", "registration", "followup"):
        parser.add_argument(table, type=Path)
    args = parser.parse_args()
    def read(path):
        with path.open(newline="") as f:
            return list(csv.DictReader(f))
    frozen = json.loads((Path(__file__).parent / "results/scores.json").read_text())["future_coefficients"]
    print(json.dumps(evaluate(read(args.events), read(args.registration), read(args.followup), frozen), indent=2))
