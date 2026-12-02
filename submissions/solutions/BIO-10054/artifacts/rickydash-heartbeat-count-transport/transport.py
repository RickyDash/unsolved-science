"""External validation of duration-adjusted heartbeat reports against measured beat counts."""

import argparse
import csv
import hashlib
import io
import json
import subprocess
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

SOURCES = {
    "valencia.zip": (
        "https://zenodo.org/api/records/24560697/files/counting_time_not_heartbeats.zip/content",
        "dafe3effbf77e3f54bda98fb9e6ec8d36db52d4b145269402c11c1be4455a1f2",
    ),
    "aarhus.csv": (
        "https://raw.githubusercontent.com/embodied-computation-group/CardioceptionPaper/"
        "2dc7db717612259b332fa3ef15e1630bb9f6aa0b/data/hbc.txt",
        "34ddde4f0fd14518ebc93348fd3508424689408d9ad8afbb7409786ea530a5a8",
    ),
}
SEED = 24560697
REPLICATES = 9999


def valencia(path):
    people = {}
    with zipfile.ZipFile(path) as archive:
        filename = "counting_time_not_heartbeats/data/interoception_hct.csv"
        with archive.open(filename) as raw:
            for row in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig")):
                if row["id"] in people:
                    raise ValueError("Duplicate source participant")
                trials = []
                for k in range(1, 7):
                    raw_vals = [row[f"{key}_{k}"] for key in ("dur", "real", "rep")]
                    if all(raw_vals):
                        trials.append(tuple(map(float, raw_vals)))
                people[row["id"]] = trials
    return people


def aarhus(path):
    people = defaultdict(list)
    seen = set()
    with path.open() as source:
        for row in csv.DictReader(source):
            if row["Condition"] != "Count":
                continue
            key = row["Subject"], row["nTrial"]
            if key in seen:
                raise ValueError("Duplicate external counting trial")
            seen.add(key)
            values = [row[k] for k in ("Duration", "Counts", "Reported")]
            if all(values):
                people[key[0]].append(tuple(map(float, values)))
    return people


def rounded(x):
    return round(float(x), 8)


def bounds(x):
    return [rounded(v) for v in np.quantile(x, [0.025, 0.975])]


def cohort(data, rng):
    products, variation = [], []
    n_trials = 0
    durations = set()
    for subject in sorted(data):
        trial = np.array(data[subject], dtype=float)
        trial = trial[np.isfinite(trial).all(axis=1)]
        time, measured, reported = trial.T
        if len(np.unique(time)) < 2:
            raise ValueError("Insufficient distinct counting durations")
        design = np.column_stack([np.ones(len(time)), time])
        residual = measured - design @ np.linalg.lstsq(design, measured, rcond=None)[0]
        products.append(residual @ reported)
        variation.append(residual @ residual)
        durations.update(time)
        n_trials += len(time)
    cross = np.array(products)
    squares = np.array(variation)
    sx, ss = cross.sum(), squares.sum()
    omitted = (sx - cross) / (ss - squares)
    n = len(data)
    draws = rng.integers(n, size=(REPLICATES, n))
    bootstrap = cross[draws].sum(axis=1) / squares[draws].sum(axis=1)
    return {
        "participants": n,
        "trials": n_trials,
        "durations_seconds": sorted(map(int, durations)),
        "slope_reports_per_excess_measured_beat": rounded(sx / ss),
        "participant_bootstrap_95": bounds(bootstrap),
        "leave_one_person_out_range": [rounded(omitted.min()), rounded(omitted.max())],
        "largest_person_fraction_of_excess_beat_ss": rounded(squares.max() / ss),
        "rms_excess_measured_beats_per_trial": rounded(np.sqrt(ss / n_trials)),
    }, sx / ss, bootstrap


def analyze(folder):
    for name, (_, sha) in SOURCES.items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != sha:
            raise ValueError(f"Unexpected source version in {name}")
    rng = np.random.default_rng(SEED)
    original, original_slope, orig_draws = cohort(valencia(folder/"valencia.zip"), rng)
    external, external_slope, ext_draws = cohort(aarhus(folder/"aarhus.csv"), rng)
    return {
        "seed": SEED,
        "participant_bootstrap_replicates": REPLICATES,
        "valencia_ecg": original,
        "aarhus_ppg": external,
        "slope_difference_aarhus_minus_valencia": rounded(external_slope - original_slope),
        "difference_participant_bootstrap_95": bounds(ext_draws - orig_draws),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", type=Path)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.fetch:
        args.sources.mkdir(parents=True, exist_ok=True)
        for filename, (url, _) in SOURCES.items():
            subprocess.run(["curl", "-fLsS", "--retry", "2", "--max-time", "60", url,
                            "-o", str(args.sources / filename)], check=True)
    args.out.write_text(json.dumps(analyze(args.sources), indent=2, allow_nan=False) + "\n")
