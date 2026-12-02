"""Score a separately registered, two-season cordgrass field trial. CSVs are described in study.md."""

import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

from analyze import shape


def finite(raw):
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("Non-finite measurement")
    return value


def read(path):
    with Path(path).open(newline="") as stream:
        return list(csv.DictReader(stream))


def unit_key(row):
    labels = [row[k].strip() for k in ("estuary", "level", "unit")]
    if not all(labels):
        raise ValueError("Empty estuary, level or unit identifier")
    return labels[0], labels[1], int(row["year"]), labels[2]


def assess(registration, harvest):
    units = set()
    physical_units = set()
    z_by_site = defaultdict(dict)
    tides = {}
    cohorts = defaultdict(lambda: defaultdict(dict))
    for r in registration:
        key = unit_key(r)
        site, level, year, unit = key
        if key in units or (site, year, unit) in physical_units:
            raise ValueError("Repeated planting unit in the register")
        units.add(key)
        physical_units.add((site, year, unit))
        z = finite(r["z_m_msl"])
        water = (finite(r["mmmhw_m_msl"]) + 0.1, finite(r["mhw_m_msl"]))
        if min(water) <= -0.1 or tides.setdefault(site, water) != water:
            raise ValueError("Inconsistent pretrial tidal limits")
        if z_by_site[site].setdefault(level, z) != z:
            raise ValueError("A registered elevation label has multiple target heights")
        cohorts[site][year].setdefault(level, []).append(key)
    if len(cohorts) < 4:
        raise ValueError("Fewer than four registered estuaries")
    observed = {}
    for r in harvest:
        key = unit_key(r)
        when = date.fromisoformat(r["harvest_date"])
        mass = finite(r["dry_mass_g"])
        area = finite(r["area_m2"])
        if (
            key in observed
            or key not in units
            or when.year != key[2]
            or when.month != 8
            or mass < 0
            or area <= 0
        ):
            raise ValueError("Invalid, extra or duplicate harvest record")
        observed[key] = mass / area
    if set(observed) != units:
        raise ValueError("Registered harvest records are missing")
    site_scores = {}
    coverage = [set(), set()]
    for site, years in sorted(cohorts.items()):
        times = sorted(years)
        if len(times) != 2 or times[1] - times[0] != 1:
            raise ValueError("Two consecutive harvest years are required")
        first, second = (years[t] for t in times)
        if (
            len(first) < 6
            or first.keys() != second.keys()
            or len(set(z_by_site[site].values())) != len(first)
        ):
            raise ValueError(
                "Fewer than six distinct common registered elevations or different levels across years"
            )
        if any(len(v) < 3 for rows in years.values() for v in rows.values()):
            raise ValueError("Fewer than three planting units in a registered row")
        levels = sorted(first)
        z = [z_by_site[site][l] for l in levels]
        y1 = [mean(observed[k] for k in first[l]) for l in levels]
        y2 = [mean(observed[k] for k in second[l]) for l in levels]
        site_scores[site] = {}
        for i, name in enumerate(("monthly_max", "mean_high", "first_year_mean")):
            feature = [1.0] * len(levels)
            if i < 2:
                upper = tides[site][i]
                peak = (upper - 0.1) / 2
                coverage[i].update(v > peak for v in z if v != peak)
                feature = [shape(v, -0.1, upper) for v in z]
            power = sum(v**2 for v in feature)
            if power == 0:
                raise ValueError("Curve scale is unidentified at a registered estuary")
            scale = max(0, sum(g * v for g, v in zip(y1, feature)) / power)
            errors = [scale * v - g for g, v in zip(y2, feature)]
            site_scores[site][name] = mean(e * e for e in errors)
    if any(d != {False, True} for d in coverage):
        raise ValueError("The trial did not sample both sides of each tidal optimum")
    names = ("monthly_max", "mean_high", "first_year_mean")
    rmse = {n: math.sqrt(mean(v[n] for v in site_scores.values())) for n in names}
    if rmse["mean_high"] == 0:
        raise ValueError("Mean-high-water reference RMSE is zero")
    gain = 1 - rmse["monthly_max"] / rmse["mean_high"]
    passes = gain > 0.1 or math.isclose(gain, 0.1, abs_tol=1e-12, rel_tol=0)
    return {
        "outcome": "supported" if passes else "falsified",
        "relative_rmse_reduction": gain,
        "equal_estuary_rmse_g_m2": rmse,
        "per_estuary_mse": site_scores,
        "registered_units": len(units),
    }


def score(registration, harvest):
    try:
        return assess(registration, harvest)
    except (ValueError, KeyError, OverflowError) as exc:
        return {"outcome": "inconclusive", "reason": str(exc)}


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("registration")
    args.add_argument("harvest")
    files = args.parse_args()
    print(
        json.dumps(
            score(read(files.registration), read(files.harvest)),
            indent=2,
            allow_nan=False,
        )
    )
