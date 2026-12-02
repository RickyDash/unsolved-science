"""Score a separate, prospectively registered first-landing experiment."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from fractions import Fraction
from math import sqrt
from pathlib import Path
from statistics import mean

KEY = ("location", "date", "height_m", "seed_id")


def read_table(path, required):
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not set(KEY + required).issubset(reader.fieldnames):
            raise ValueError(f"Missing required headers in {path.name}")
        result = {}
        for row in reader:
            key = tuple((row[k] or "").strip() for k in KEY)
            if not all(key):
                raise ValueError(f"Missing launch identifier on line {reader.line_num} of {path.name}")
            if key in result:
                raise ValueError(f"Duplicate launch identifier in {path.name}: {key}")
            date.fromisoformat(key[1])
            result[key] = row
        return result


def measurement(value):
    number = Fraction(value)
    if number < 0:
        raise ValueError("Wind and radial landing distance must be nonnegative")
    return number


def unresolved(reason):
    return {"decision": "unresolved", "reason": reason}


def score(roster, followup):
    registered = read_table(roster, ("wind_ms",))
    observed = read_table(followup, ("status", "landing_m"))
    if set(registered) != set(observed):
        missing, extra = len(registered.keys()-observed.keys()), len(observed.keys()-registered.keys())
        return unresolved(f"Outcome roster mismatch ({missing} missing, {extra} unregistered)")
    groups = defaultdict(list)
    for key, row in registered.items():
        place, day, height, seed = key
        if height not in ("1", "2", "3"):
            return unresolved(f"Unexpected height at {key}")
        if observed[key]["status"] != "observed":
            return unresolved(f"First landing was not fully observed at {key}")
        if not row["wind_ms"] or not observed[key]["landing_m"]:
            return unresolved(f"Missing measurement at {key}")
        groups[place, day, int(height)].append((measurement(row["wind_ms"]), measurement(observed[key]["landing_m"])))
    locations = defaultdict(set)
    for loc, day, height in groups:
        locations[loc].add(day)
    if len(locations) < 4 or any(len(dates) < 2 for dates in locations.values()):
        return unresolved("Require at least four locations and two distinct dates at every location")
    individual_loss, peer_loss = Fraction(), Fraction()
    for loc, days in locations.items():
        for day in days:
            for h in (1, 2, 3):
                launches = groups.get((loc, day, h), [])
                if len(launches) < 5:
                    return unresolved(f"Fewer than five registered launches at {loc}, {day}, {h} m")
                wind_sum = sum(w for w, y in launches)
                factor = Fraction(h, 3)
                weight = Fraction(1, len(locations)*len(days)*3)
                individual_loss += weight * mean((factor*w-y)**2 for w,y in launches)
                peer_loss += weight * mean((factor*(wind_sum-w)/(len(launches)-1)-y)**2 for w,y in launches)
    if peer_loss == 0:
        return unresolved("The peer-wind prediction has zero RMSE")
    # Compare squared errors using exact rational arithmetic at the 10% boundary.
    return {"decision": "supports" if 100*individual_loss <= 81*peer_loss else "falsifies",
            "launches": len(registered), "locations": len(locations), "date_location_height_groups": len(groups),
            "individual_rmse_m": sqrt(individual_loss), "peer_rmse_m": sqrt(peer_loss),
            "relative_rmse_improvement": 1-sqrt(individual_loss/peer_loss)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    parser.add_argument("followup", type=Path)
    a = parser.parse_args()
    try:
        result = score(a.roster, a.followup)
    except (ValueError, ZeroDivisionError) as error:
        result = unresolved(str(error))
    print(json.dumps(result, indent=2, allow_nan=False))
