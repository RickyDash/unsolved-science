"""Check the numerical evidence using CSV parsing, alternative statistics, and the source table."""
import argparse
from collections import defaultdict
import csv
from io import StringIO
import json
import math
from pathlib import Path
import re
from statistics import mean, median
import subprocess

import numpy as np
from scipy.stats import spearmanr

from sources import prepare


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-10)


def midranks(samples):
    # Count smaller and tied values without ordering or calling rankdata.
    a = samples[:, :, None]
    b = samples[:, None, :]
    return (a > b).sum(2) + 0.5 * ((a == b).sum(2) + 1)


def sampled_rho(x, y, draws):
    a, b = midranks(x[draws]), midranks(y[draws])
    center = (draws.shape[1] + 1) / 2.0
    a, b = a - center, b - center
    return (a * b).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1)


def ci(sample):
    v = sorted(sample)
    def q(frac):
        z = frac * (len(v) - 1)
        i = int(z)
        return v[i] * (i + 1 - z) + v[i + 1] * (z - i)
    return [q(0.025), q(0.975)]


def draws(n):
    return np.random.Generator(np.random.PCG64(10044)).integers(n, size=(10000, n))


def clinic_tables(raw):
    people = defaultdict(list)
    for r in csv.reader(StringIO(raw.decode())):
        if int(r[-1]) == 1:
            people[int(r[0])].append(list(map(float, r)))
    return [people[k] for k in sorted(people)]


def verify_clinic(raw, out):
    people = clinic_tables(raw)
    scores = np.array([row[0][-2] for row in people])
    assert len(people) == out["patients"] and len(set(scores)) == out["distinct_updrs"]
    for pos, name in enumerate(("a", "o", "u")):
        marker = np.array([person[pos][14] for person in people])
        expected = out["vowels"][name]
        close(spearmanr(marker, scores).statistic, expected["rho"])
        close(ci(sampled_rho(marker, scores, draws(len(scores)))), expected["interval95"])
    marker = np.array([p[0][14] for p in people])
    a = midranks(marker[None, :])[0]
    b = midranks(scores[None, :])[0]
    a -= a.mean()
    b -= b.mean()
    obs = abs(sum(a * b))
    gen = np.random.Generator(np.random.PCG64(10044))
    extreme = sum(abs(a @ gen.permutation(b)) >= obs - 1e-10 for _ in range(49999))
    assert extreme == out["permutations_as_extreme"]
    close((extreme + 1) / 50000, out["permutation_p_a"])
    concord = discord = ties = 0
    for i, x in enumerate(marker):
        for j in range(i):
            d = (x - marker[j]) * (scores[i] - scores[j])
            concord += d < 0
            discord += d > 0
            ties += d == 0
    assert (concord, discord, ties) == tuple(out["pair_counts_lower_hnr_higher_score"][k]
                                              for k in ("concordant", "discordant", "updrs_ties"))
    close((concord + 0.5 * ties) / math.comb(len(marker), 2), out["all_pair_half_tie_concordance"])


def raw_sums_icc(x):
    n, k = x.shape[-2:]
    correction = np.sum(x, axis=(-2, -1)) ** 2 / (n * k)
    subjects = np.sum(x.sum(axis=-1) ** 2, axis=-1) / k - correction
    sessions = np.sum(x.sum(axis=-2) ** 2, axis=-1) / n - correction
    total = np.sum(x ** 2, axis=(-2, -1)) - correction
    residual = (total - subjects - sessions) / ((n - 1) * (k - 1))
    var_subject = (subjects / (n - 1) - residual) / k
    var_take = (sessions / (k - 1) - residual) / n
    return var_subject / (var_subject + var_take + residual), np.sqrt((total - subjects) / (n * (k - 1)))


def verify_repeats(raw, out):
    x = np.array([[person[i][14] for i in range(3)] for person in clinic_tables(raw)])
    assert x.shape == (28, 3)
    close(raw_sums_icc(x), [out["icc_a1"], out["pooled_within_sd"]])
    boot_icc, boot_sd = raw_sums_icc(x[draws(len(x))])
    close(ci(boot_icc), out["icc_a1_interval95"])
    close(ci(boot_sd), out["pooled_within_sd_interval95"])
    for info in out["take_comparisons"]:
        a, b = [i - 1 for i in info["take_pair"]]
        reversals = ties = 0
        for i in range(len(x)):
            for j in range(i):
                s = np.sign(x[i, a] - x[j, a])
                t = np.sign(x[i, b] - x[j, b])
                reversals += s * t < 0
                ties += (s == 0) != (t == 0)
        assert reversals == info["opposite_patient_pairs"] and ties == info["one_tied_patient_pairs"]
        close((reversals + ties / 2) / math.comb(len(x), 2), info["all_pair_concordance_change_bound"])
        close(mean(x[:, b] - x[:, a]), info["mean_difference"])
        close(median(abs(x[:, b] - x[:, a])), info["median_absolute_difference"])


def verify_home(raw, out):
    a = list(csv.DictReader(StringIO(raw.decode())))
    people = sorted({int(x["subject#"]) for x in a})
    hr = np.array([float(x["HNR"]) for x in a])
    for k, key in enumerate(("motor_UPDRS", "total_UPDRS")):
        target = np.array([float(x[key]) for x in a])
        close(spearmanr(hr, target).statistic, out["pooled_rho_motor_total"][k])
        day_count = 0
        location, rating, within = [], [], []
        for person in people:
            idx = [i for i, x in enumerate(a) if int(x["subject#"]) == person]
            location.append(median(hr[idx]))
            rating.append(median(target[idx]))
            days = defaultdict(list)
            for i in idx:
                days[math.floor(float(a[i]["test_time"]))].append(i)
            day_count += len(days)
            pairs = [(median(hr[ix]), median(target[ix])) for ix in days.values()]
            v = spearmanr(*zip(*pairs)).statistic
            if math.isfinite(v):
                within.append(v)
        assert day_count == out["person_integer_day_groups"] and len(within) == out["people_with_estimable_within_rho_motor_total"][k]
        close(mean(within), out["within_person_mean_daily_rho_motor_total"][k])
        close(spearmanr(location, rating).statistic, out["person_median_rho_motor_total"][k])
        close(ci(sampled_rho(np.array(location), np.array(rating), draws(len(people)))), out["person_median_rho_intervals95"][k])
        close(ci(np.asarray(within)[draws(len(within))].mean(axis=1)), out["within_person_mean_rho_intervals95"][k])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    result = json.loads(args.result.read_bytes())
    home, clinical = prepare(args.cache)
    article = subprocess.check_output(["pdftotext", "-raw", str(args.cache / "tsanas.pdf"), "-"], text=True)
    assert re.search(r"HNR\s+Harmonics-to-Noise Ratio\s+-0\.159\s+-0\.163", article)
    verify_home(home, result["interpolated_source"])
    verify_clinic(clinical["train_data.txt"], result["physician_rated_criterion"])
    verify_repeats(clinical["test_data.txt"], result["separate_repeated_a"])
    print("Verified source paper, patient-level reads, ranks, all intervals, permutation count, take-order bounds and agreement ICC from independent calculations.")
