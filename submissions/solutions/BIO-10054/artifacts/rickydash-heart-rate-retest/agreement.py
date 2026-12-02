"""Repeat-visit agreement of published pulse-referenced heart-rate discrimination thresholds."""

import argparse
import csv
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

COMMIT = "2dc7db717612259b332fa3ef15e1630bb9f6aa0b"
REPOSITORY = "https://raw.githubusercontent.com/embodied-computation-group/CardioceptionPaper"
FILES = {
    "Del1_psychophysics.txt": "3828f58f19eff9b1eb688f4a42a6368dea83e2f0e9a1d9a7aa79106fb63492d9",
    "Del2_psychophysics.txt": "07b8257d09fbe5ff9cd8a1f2d6662e08ab6895d0bb426645f503096abfca5fe4",
}
SEED = 108239
REPLICATES = 9999


def visit(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected source version of {path.name}")
    result = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            if row["Modality"] != "Intero" or not row["BayesianThreshold"].strip():
                continue
            threshold = float(row["BayesianThreshold"])
            if not math.isfinite(threshold):
                continue
            person = row["Subject"]
            if person in result:
                raise ValueError("Multiple cardiac thresholds for one participant and visit")
            result[person] = threshold
    return result


def rounded(value):
    return round(float(value), 8)


def interval(values):
    return [rounded(x) for x in values]


def agreement(first, second, draws):
    difference = second - first
    bias = difference.mean()
    sd = difference.std(ddof=1)
    limits = (bias - 1.96 * sd, bias + 1.96 * sd)
    boot = difference[draws]
    means = boot.mean(axis=1)
    widths = 1.96 * boot.std(axis=1, ddof=1)
    return {
        "pearson_r": rounded(np.corrcoef(first, second)[0, 1]),
        "mean_difference_visit2_minus_visit1_bpm": rounded(bias),
        "sd_difference_bpm": rounded(sd),
        "limits_of_agreement_bpm": interval(limits),
        "lower_limit_bootstrap_95": interval(np.quantile(means - widths, [0.025, 0.975])),
        "upper_limit_bootstrap_95": interval(np.quantile(means + widths, [0.025, 0.975])),
        "empirical_central_95_differences_bpm": interval(np.quantile(difference, [0.025, 0.975])),
        "median_absolute_difference_bpm": rounded(np.median(np.abs(difference))),
    }


def direction(first, second, all_first, rng):
    eligible = (first != 0) & (second != 0)
    a, b = first[eligible] > 0, second[eligible] > 0
    # A vote from all first-visit nonzero thresholds, leaving out the person being classified.
    first_total = sum(np.sign(t) for t in all_first)
    votes = first_total - np.where(a, 1, -1)
    if np.any(votes == 0):
        raise ValueError("First-visit majority rule is tied")
    majority = votes > 0
    personal_correct = a == b
    majority_correct = majority == b
    difference = personal_correct.astype(int) - majority_correct.astype(int)
    n = len(a)
    personal_only = int(np.sum(difference == 1))
    majority_only = int(np.sum(difference == -1))
    flips = int(np.sum(a != b))
    exact_interval = binomtest(flips, n).proportion_ci()
    indices = rng.integers(n, size=(REPLICATES, n))
    gains = difference[indices].mean(axis=1)
    return {
        "paired_nonzero": n,
        "pairs_with_exact_zero": int(np.sum(~eligible)),
        "first_under_second_under": int(np.sum(~a & ~b)),
        "first_under_second_over": int(np.sum(~a & b)),
        "first_over_second_under": int(np.sum(a & ~b)),
        "first_over_second_over": int(np.sum(a & b)),
        "sign_changes": flips,
        "sign_change_proportion": rounded(flips/n),
        "sign_change_exact_95": interval([exact_interval.low, exact_interval.high]),
        "first_visit_nonzero_for_majority": int(np.count_nonzero(all_first)),
        "first_visit_under_for_majority": int(np.sum(np.asarray(all_first) < 0)),
        "majority_rule_under_predictions": int(np.sum(~majority)),
        "personal_sign_correct": int(personal_correct.sum()),
        "majority_sign_correct": int(majority_correct.sum()),
        "personal_only_correct": personal_only,
        "majority_only_correct": majority_only,
        "accuracy_gain_personal_minus_majority": rounded(difference.mean()),
        "accuracy_gain_paired_bootstrap_95": interval(np.quantile(gains, [0.025, 0.975])),
        "paired_mcnemar_exact_two_sided_p": rounded(
            binomtest(personal_only, personal_only + majority_only, 0.5).pvalue
            if personal_only + majority_only else 1.0
        ),
    }


def analyze(directory):
    first, second = [visit(directory / name, digest) for name, digest in FILES.items()]
    paired = sorted(first.keys() & second.keys())
    a = np.array([first[k] for k in paired])
    b = np.array([second[k] for k in paired])
    rng = np.random.default_rng(SEED)
    draws = rng.integers(len(a), size=(REPLICATES, len(a)))
    return {
        "source_commit": COMMIT,
        "seed": SEED,
        "participant_bootstrap_replicates": REPLICATES,
        "first_visit_finite": len(first),
        "second_visit_finite": len(second),
        "paired_finite": len(paired),
        "agreement": agreement(a, b, draws),
        "direction": direction(a, b, list(first.values()), rng),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", type=Path)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.fetch:
        args.sources.mkdir(parents=True, exist_ok=True)
        for filename in FILES:
            url = f"{REPOSITORY}/{COMMIT}/data/{filename}"
            subprocess.run(["curl", "-fLsS", "--retry", "2", "--max-time", "45",
                            url, "-o", str(args.sources / filename)], check=True)
    args.out.write_text(json.dumps(analyze(args.sources), indent=2, allow_nan=False) + "\n")
