"""Score a frozen field register against an independent file of twig measurements."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from analyze import MODELS, balance, pair_errors

IDS = ("site", "taxon", "plant", "twig")
AREAS = ("twig_mm2", "leaf_mm2")


def read_file(path, required):
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or not set(required) <= set(reader.fieldnames):
            raise ValueError("Missing required columns in " + path.name)
        data = {}
        for row in reader:
            key = tuple((row[k] or "").strip() for k in IDS)
            if not all(key) or key in data:
                raise ValueError("Duplicate or empty twig identifier in " + path.name)
            data[key] = row
        return data


def score_field(register_path, observation_path):
    register = read_file(register_path, IDS)
    observations = read_file(observation_path, IDS + AREAS)
    if set(register) != set(observations):
        raise ValueError("The set of measured twigs differs from the frozen register")
    plants = defaultdict(list)
    for (site, taxon, plant, _), row in observations.items():
        values = tuple(float(row[k]) for k in AREAS)
        if not all(math.isfinite(x) and x > 0 for x in values):
            raise ValueError("Every registered twig needs two finite positive area measurements")
        plants[site, taxon, plant].append(values)
    if not plants or any(len(twigs) != 3 for twigs in plants.values()):
        raise ValueError("Each registered plant requires three measured twigs")
    taxa = defaultdict(list)
    for (site, taxon, _), twigs in plants.items():
        taxa[site, taxon].append(tuple(fmean(col) for col in zip(*twigs)))
    if any(len(individuals) < 3 for individuals in taxa.values()):
        raise ValueError("Each taxon at each site requires three or more individually identified plants")
    sites = defaultdict(list)
    for (site, taxon), individuals in taxa.items():
        twig, leaf = (fmean(col) for col in zip(*individuals))
        sites[site].append({"region": "field", "site": site, "taxon": taxon, "twig_mm2": twig, "leaf_mm2": leaf})
    if len(sites) < 4 or any(len(sample) < 10 for sample in sites.values()):
        raise ValueError("At least four sites with ten or more taxa per site are required")
    overall = balance({site: list(pair_errors(sample, MODELS)) for site, sample in sites.items()}, MODELS)
    gain = overall["fig_relative_gain"]
    if gain is None:
        raise ValueError("The reference-only forecast has zero error")
    passes = gain >= 0.20 and overall["fig_minus_isometry_log10"] <= 0.05
    return {"status": "meets_prediction" if passes else "falsified", "registered_twigs": len(register),
            "registered_plants": len(plants), "summary": overall}


def assess(register, observations):
    try:
        return score_field(register, observations)
    except (ValueError, TypeError) as error:
        return {"status": "inconclusive", "reason": str(error)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register_csv", type=Path)
    parser.add_argument("observations_csv", type=Path)
    args = parser.parse_args()
    print(json.dumps(assess(args.register_csv, args.observations_csv), indent=2, sort_keys=True, allow_nan=False))
