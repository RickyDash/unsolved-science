"""Score the registered new-forest trial from one row per enrolled permanent core."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from math import isfinite
from pathlib import Path
from statistics import mean, median


AGES = (12, 14, 16, 18)
TERRAIN_PLOT = {"valley": 2, "ridge": 4}


def score(rows, figure):
    roster = list(rows)
    if not roster:
        return {"status": "inconclusive", "reason": "empty registered roster"}
    identifiers = set()
    by_forest = defaultdict(lambda: defaultdict(list))
    fencing = Counter()
    problems = []
    curves = {(int(r["plot"]), int(r["step"])): float(r["density"])
              for r in figure if r["series"] == "model"}
    for i, row in enumerate(roster, start=1):
        try:
            forest, stand = row["forest"].strip(), row["stand"].strip()
            terrain, fence = row["terrain"], row["fence"]
            if not forest or not stand or stand in identifiers:
                raise ValueError("missing forest/stand or repeated stand identifier")
            identifiers.add(stand)
            if terrain not in TERRAIN_PLOT or fence not in ("unfenced", "half_fenced"):
                raise ValueError("unregistered terrain or unknown fence regime")
            hemlock = float(row["hemlock_basal_percent"])
            removed = float(row["removed_basal_percent"])
            if not (50 < hemlock <= 100 and 60 <= removed <= 100 and float(row["area_m2"]) == 900):
                raise ValueError("starting composition, removal or plot area outside protocol")
            counts = {age: float(row[f"n{age}"]) for age in (8, *AGES)}
            if not all(isfinite(x) and x >= 0 and x.is_integer() for x in counts.values()):
                raise ValueError("missing or invalid whole-stem count")
            baseline = counts[8] / 0.09
            observed = [counts[age] / 0.09 for age in AGES]
            fixed = [curves[TERRAIN_PLOT[terrain], age + 2] for age in AGES]
            difference = mean(abs(baseline - obs) - abs(pred - obs)
                              for pred, obs in zip(fixed, observed))
            by_forest[forest][terrain].append(difference)
            fencing[fence] += 1
        except (KeyError, ValueError, AttributeError, TypeError) as error:
            problems.append(f"row {i}: {error}")
    if len(by_forest) < 4 or any(set(t) != set(TERRAIN_PLOT) for t in by_forest.values()):
        problems.append("need at least four independent forests, each with both terrains")
    if problems:
        return {"status": "inconclusive", "n_registered": len(roster), "reasons": problems}
    gains = {forest: mean(mean(values) for values in terrains.values())
             for forest, terrains in sorted(by_forest.items())}
    typical = median(gains.values())
    improved = sum(gain > 0 for gain in gains.values())
    return {"status": "met" if typical > 0 and improved * 4 >= len(gains) * 3 else "falsified",
            "n_registered": len(roster), "n_forests": len(gains), "forests_improved": improved,
            "median_forest_gain_stems_ha": typical, "forest_gains": gains,
            "fence_regimes": dict(fencing)}


def templates():
    path = Path(__file__).resolve().parent / "results" / "figure.csv"
    expected = json.loads((path.parents[1] / "sources.json").read_text())["forecast_table_sha256"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("the archived forecast table differs from the registered figure reconstruction")
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("roster", type=Path)
    args = p.parse_args()
    with args.roster.open(newline="", encoding="utf-8-sig") as f:
        print(json.dumps(score(csv.DictReader(f), templates()), indent=2, allow_nan=False))
