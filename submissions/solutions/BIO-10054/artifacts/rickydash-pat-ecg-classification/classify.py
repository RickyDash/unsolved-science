"""Audit PAT-ECG participant classifications using only published summary measures."""
import argparse
import csv
from decimal import Decimal
from hashlib import sha256
from io import TextIOWrapper
from itertools import product
import json
import math
from pathlib import Path
from statistics import median
import struct
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
from scipy.integrate import quad
from scipy.special import j0, j1
from scipy.stats import beta

ARCHIVE = "https://pmc-oa-opendata.s3.amazonaws.com/PMC13627759.1/"
SOURCES = {
    "supplement.zip": ("PSYP-63-e70415-s001.zip", "bf25b3e2556055e2e84622122c5d673a90e245edf8c5e14a78cbc2f92276a497"),
    "article.xml": ("PMC13627759.1.xml", "36a2b62d31b3be81a46d5f90603df4ddffe029d96b8e842ce94f417eb9922622"),
}
CSV_NAME = "PATECG supplementary/finalPATclassification.csv"
VIBRATION = "vibration_observed_unweighted_fixed"
OBSERVED = ("PAT_observed_unweighted_variable", "PAT_observed_unweighted_fixed")
ROUTES = tuple("_".join(("PAT", period, weight, mapping))
               for period, weight, mapping in product(
                   ("observed", "estimated"), ("unweighted", "weighted"), ("variable", "fixed")))
DRAWS = 100000


def source_files(folder, fetch):
    folder.mkdir(parents=True, exist_ok=True)
    for local, (remote, expected) in SOURCES.items():
        path = folder / local
        if fetch and not path.exists():
            with urlopen(ARCHIVE + remote, timeout=35) as response:
                payload = response.read()
            if sha256(payload).hexdigest() != expected:
                raise ValueError(f"Unexpected source checksum for {remote}")
            path.write_bytes(payload)
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected source checksum for {local}")


def metric(field, route):
    name = "meanResultantLengthNorm" if "_weighted_" in route else "meanResultantLength"
    return f"{name}_{field}_{route}"


def exceedances(row, route):
    value = Decimal(row[metric("pValueEmp", route)]) * DRAWS
    if value != value.to_integral_value() or not 0 <= value <= DRAWS:
        raise ValueError("Empirical probability does not lie on the published simulation grid")
    return int(value)


def binomial_limits(count, total, alpha=.05):
    low = float(beta.ppf(alpha / 2, count, total - count + 1)) if count else 0.
    high = float(beta.ppf(1 - alpha / 2, count + 1, total - count)) if count < total else 1.
    return low, high


def binomial_summary(count, total):
    return dict(count=count, n=total, percent=100 * count / total,
                exact_95_percent=[100 * p for p in binomial_limits(count, total)])


def random_walk_tail(trials, mean_length):
    """Area outside the observed radius for a sum of iid 2-D uniform unit vectors."""
    radius = trials * mean_length
    def integrand(wavenumber):
        return radius * j1(radius * wavenumber) * j0(wavenumber) ** trials
    area, error = quad(integrand, 0, 24, epsabs=2e-12, epsrel=2e-12, limit=400)
    if error > 1e-9 or not -1e-9 <= area <= 1 + 1e-9:
        raise ArithmeticError("Unexpected error in radial integration")
    return min(1., max(0., 1. - area))


def check_unweighted_nulls(people):
    routes = (VIBRATION, OBSERVED[0], "PAT_estimated_unweighted_variable")
    output = {}
    alpha = .05 / (len(people) * len(routes))
    for route in routes:
        differences = []
        outside = disagreements = 0
        digest = sha256()
        for row in people:
            trials = int(row["nTrials_" + route])
            p = random_walk_tail(trials, float(row[metric("values", route)]))
            count = exceedances(row, route)
            lower, upper = binomial_limits(count, DRAWS, alpha)
            outside += int(p < lower - 1e-9 or p > upper + 1e-9)
            disagreements += int((p < .05) != (row[metric("signifFlag", route)] == "1"))
            differences.append(abs(p - count / DRAWS))
            digest.update(struct.pack(">I", round(p * 10000000)))
        output[route] = dict(n=len(people), different_05_flags=disagreements,
                             outside_simultaneous_MC_interval=outside,
                             max_abs_p_difference=max(differences),
                             rounded_tail_digest=digest.hexdigest())
    return output


def classifications(people, footer):
    # Nominal comparisons use the source flags. Alternative tests use (b+1)/(B+1).
    for row in people:
        for route in ROUTES + (VIBRATION, "vibration_observed_weighted_fixed"):
            count = exceedances(row, route)
            value = float(row[metric("values", route)])
            threshold = float(row[metric("signifThreshold", route)])
            flag = row[metric("signifFlag", route)] == "1"
            if flag != (value > threshold) or flag != (count < .05 * DRAWS):
                raise ValueError("Source threshold, probability and flag disagree")
    cohort = [r for r in people if float(r[metric("values", VIBRATION)]) > .33]
    if any((float(r[metric("values", VIBRATION)]) > .33) !=
           (r[metric("signifFlag", VIBRATION)] == "1") for r in people):
        raise ValueError("External screen differs from published unweighted flags")
    n = len(cohort)
    flags = np.array([[r[metric("signifFlag", route)] == "1" for route in ROUTES] for r in cohort])
    totals = flags.sum(axis=0).tolist()
    if totals != [int(footer[metric("signifFlag", route)]) for route in ROUTES]:
        raise ValueError("Eight route totals disagree with the source footer")
    counts = np.array([[exceedances(r, route) for route in ROUTES] for r in cohort])
    ps = (counts + 1) / (DRAWS + 1)
    pair = [ROUTES.index(route) for route in OBSERVED]
    any_nominal = flags.any(axis=1)
    all_nominal = flags.all(axis=1)
    any_adjusted = ps.min(axis=1) <= .05 / len(ROUTES)
    summaries = {
        "any_eight_nominal": any_nominal,
        "any_eight_Bonferroni": any_adjusted,
        "lost_under_eight_route_adjustment": any_nominal & ~any_adjusted,
        "all_eight_nominal": all_nominal,
        "both_Bonferroni_and_all_eight": all_nominal & any_adjusted,
        "any_observed_unweighted_nominal": flags[:, pair].any(axis=1),
        "both_observed_unweighted_nominal": flags[:, pair].all(axis=1),
        "any_observed_unweighted_Bonferroni": ps[:, pair].min(axis=1) <= .025,
    }
    if (any_adjusted & ~any_nominal).any():
        raise ValueError("Adjusted classification is not nested")
    lower, upper = np.array([binomial_limits(int(b), DRAWS, .05 / counts.size)
                              for b in counts.ravel()]).T.reshape(2, *counts.shape)
    ranges = {}
    for key, columns, cutoff, reduce in [
            ("any_eight_nominal", list(range(len(ROUTES))), .05, np.min),
            ("any_eight_Bonferroni", list(range(len(ROUTES))), .05 / 8, np.min),
            ("any_observed_unweighted_Bonferroni", pair, .025, np.min),
            ("all_eight_nominal", list(range(len(ROUTES))), .05, np.max)]:
        ranges[key] = [int((reduce(x[:, columns], axis=1) <= cutoff).sum())
                       for x in (upper, lower)]
    by_route = {route: dict(nominal=total,
                            adjusted_cutoff=int((ps[:, i] <= .05 / 8).sum()))
                for i, (route, total) in enumerate(zip(ROUTES, totals))}
    return cohort, any_nominal, {
        "n": n, "per_person_rules": {k: binomial_summary(int(v.sum()), n) for k, v in summaries.items()},
        "route_totals": by_route,
        "route_count_histogram": np.bincount(flags.sum(axis=1), minlength=9).tolist(),
        "Monte_Carlo_95_simultaneous_count_ranges": ranges,
        "any_positive_among_screen_exclusions": sum(
            any(r[metric("signifFlag", route)] == "1" for route in ROUTES)
            for r in people if r[metric("signifFlag", VIBRATION)] == "0"),
    }


def vibration(people, nominal=None):
    offsets = []
    for row in people:
        period = float(row["periodMean_" + VIBRATION])
        if period != 1000:
            raise ValueError("Unexpected vibration reference period")
        angle = float(row["meanResultantAngle_values_" + VIBRATION])
        offsets.append(math.remainder(angle, math.tau) * period / math.tau)
    absolute = np.abs(offsets)
    result = dict(n=len(people), median_signed_ms=median(offsets),
                  median_absolute_ms=float(np.median(absolute)),
                  quartiles_absolute_ms=np.quantile(absolute, [.25, .75]).tolist(),
                  farther_than_125_ms=int((absolute > 125).sum()))
    if nominal is not None:
        result["any_cardiac_positive_farther_than_125_ms"] = int((nominal & (absolute > 125)).sum())
    return result


def rounded(data):
    if isinstance(data, dict):
        return {k: rounded(v) for k, v in data.items()}
    if isinstance(data, list):
        return [rounded(v) for v in data]
    return round(data, 8) if isinstance(data, float) else data


def analyze(folder):
    with ZipFile(folder / "supplement.zip") as archive, archive.open(CSV_NAME) as raw:
        rows = list(csv.DictReader(TextIOWrapper(raw, encoding="utf-8-sig")))
    people = [r for r in rows if r["subject"].strip()]
    footer, = [r for r in rows if not r["subject"].strip()]
    if len({r["subject"] for r in people}) != len(people) or any(not all(r.values()) for r in people):
        raise ValueError("Duplicate participant key or missing value")
    cohort, nominal, classification = classifications(people, footer)
    return rounded({"participant_rows": len(people), "unkeyed_footer_rows": 1,
                    "classifications": classification,
                    "vibration_all": vibration(people), "vibration_screened": vibration(cohort, nominal),
                    "unweighted_null_verification": check_unweighted_nulls(people)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source_files(args.source_directory, args.fetch)
    args.out.write_text(json.dumps(analyze(args.source_directory), indent=2, sort_keys=True) + "\n")
