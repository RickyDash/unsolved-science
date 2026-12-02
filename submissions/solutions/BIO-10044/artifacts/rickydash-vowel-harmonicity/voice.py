"""External criterion and repeated-take check of a Parkinson voice measurement."""
import argparse
from collections import defaultdict
import csv
import io
import json
from math import floor
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from sources import prepare

SEED = 10044
BOOT = 10000
PERM = 49999


def rank_corr(x, y):
    # Rank the observations in every bootstrap draw, including ties and duplicate people.
    rx = rankdata(x, axis=-1)
    ry = rankdata(y, axis=-1)
    rx -= rx.mean(axis=-1, keepdims=True)
    ry -= ry.mean(axis=-1, keepdims=True)
    return (rx * ry).sum(axis=-1) / np.sqrt((rx * rx).sum(axis=-1) * (ry * ry).sum(axis=-1))


def interval(values):
    if not np.isfinite(values).all():
        raise ValueError("Undefined statistic in bootstrap distribution")
    return np.quantile(values, [0.025, 0.975]).tolist()


def home_reference(raw):
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    people = defaultdict(list)
    for r in rows:
        people[int(r["subject#"])].append([float(r[k]) for k in ("test_time", "HNR", "motor_UPDRS", "total_UPDRS")])
    records = np.array([r for subject in people.values() for r in subject])
    medians = np.array([np.median(np.array(s)[:, 1:], axis=0) for s in people.values()])
    within = [[], []]
    group_days = 0
    for subject in people.values():
        days = defaultdict(list)
        for time, hnr, motor, total in subject:
            days[floor(time)].append([hnr, motor, total])
        daily = np.array([np.median(day, axis=0) for day in days.values()])
        group_days += len(daily)
        for k in range(2):
            if np.ptp(daily[:, k + 1]) > 0 and np.ptp(daily[:, 0]) > 0:
                within[k].append(float(rank_corr(daily[:, 0], daily[:, k + 1])))
    between_draws = np.random.default_rng(SEED).integers(len(people), size=(BOOT, len(people)))
    between_ci = [interval(rank_corr(medians[between_draws, 0], medians[between_draws, k])) for k in (1, 2)]
    within_ci = []
    for values in within:
        sampled = np.random.default_rng(SEED).integers(len(values), size=(BOOT, len(values)))
        within_ci.append(interval(np.asarray(values)[sampled].mean(axis=1)))
    return {"people": len(people), "phonations": len(records), "person_integer_day_groups": group_days,
            "person_median_rho_intervals95": between_ci, "within_person_mean_rho_intervals95": within_ci,
            "pooled_rho_motor_total": [float(rank_corr(records[:, 1], records[:, i])) for i in (2, 3)],
            "person_median_rho_motor_total": [float(rank_corr(medians[:, 0], medians[:, i])) for i in (1, 2)],
            "within_person_mean_daily_rho_motor_total": [float(np.mean(x)) for x in within],
            "people_with_estimable_within_rho_motor_total": list(map(len, within))}


def read_istanbul(raw, columns, takes):
    data = np.loadtxt(io.BytesIO(raw), delimiter=",")
    if data.shape[1] != columns:
        raise ValueError("Unexpected column count")
    pd = data[data[:, -1] == 1]
    people = [pd[pd[:, 0] == subject] for subject in np.unique(pd[:, 0])]
    if not all(len(block) == takes and np.isfinite(block[:, 14]).all() for block in people):
        raise ValueError("Vowel rows are incomplete")
    return people


def severity(people):
    if not all(len(np.unique(row[:, 27])) == 1 for row in people):
        raise ValueError("Physician score varies within a person's paired file")
    score = np.array([row[0, 27] for row in people])
    vowels = np.array([row[:3, 14] for row in people])
    n = len(score)
    indices = np.random.default_rng(SEED).integers(n, size=(BOOT, n))
    out = {}
    for position, name in enumerate(("a", "o", "u")):
        x = vowels[:, position]
        rho = float(rank_corr(x, score))
        out[name] = {"rho": rho, "interval95": interval(rank_corr(x[indices], score[indices]))}
    x = vowels[:, 0]
    # The order of the clinical-score ranks is exchangeable under the permutation null.
    rx, ry = rankdata(x), rankdata(score)
    rx -= rx.mean()
    ry -= ry.mean()
    rng = np.random.default_rng(SEED)
    permutations = rng.permuted(np.tile(ry, (PERM, 1)), axis=1)
    statistic = abs(rx @ ry)
    exceed = int(np.count_nonzero(np.abs(permutations @ rx) >= statistic - 1e-10))
    i, j = np.triu_indices(n, 1)
    marker = -np.sign(x[i] - x[j])
    clinician = np.sign(score[i] - score[j])
    product = marker * clinician
    return {"patients": n, "updrs_range": [float(score.min()), float(score.max())], "distinct_updrs": len(set(score)),
            "vowels": out, "permutation_p_a": (1 + exceed) / (PERM + 1), "permutations_as_extreme": exceed,
            "pair_counts_lower_hnr_higher_score": {"concordant": int((product > 0).sum()), "discordant": int((product < 0).sum()),
                                                   "updrs_ties": int((clinician == 0).sum()), "hnr_ties": int((marker == 0).sum())},
            "all_pair_half_tie_concordance": float(0.5 + 0.5 * product.mean())}


def reliability(a):
    n, k = a.shape[-2:]
    person = a.mean(axis=-1, keepdims=True)
    take = a.mean(axis=-2, keepdims=True)
    grand = a.mean(axis=(-2, -1), keepdims=True)
    ms_person = k * np.sum((person - grand) ** 2, axis=(-2, -1)) / (n - 1)
    ms_take = n * np.sum((take - grand) ** 2, axis=(-2, -1)) / (k - 1)
    ms_error = np.sum((a - person - take + grand) ** 2, axis=(-2, -1)) / ((n - 1) * (k - 1))
    icc = (ms_person - ms_error) / (ms_person + (k - 1) * ms_error + k * (ms_take - ms_error) / n)
    within_sd = np.sqrt(np.sum((a - person) ** 2, axis=(-2, -1)) / (n * (k - 1)))
    return icc, within_sd


def repeatability(people):
    takes = np.array([r[:3, 14] for r in people])
    n = len(takes)
    icc, within = reliability(takes)
    indices = np.random.default_rng(SEED).integers(n, size=(BOOT, n))
    boot_icc, boot_sd = reliability(takes[indices])
    i, j = np.triu_indices(n, 1)
    ordering = np.sign(takes[i] - takes[j])
    comparisons = []
    for u, v in [(0, 1), (0, 2), (1, 2)]:
        diff = takes[:, v] - takes[:, u]
        sign_delta = abs(ordering[:, u] - ordering[:, v])
        comparisons.append({"take_pair": [u+1, v+1], "mean_difference": float(diff.mean()),
                            "median_absolute_difference": float(np.median(abs(diff))),
                            "opposite_patient_pairs": int((sign_delta == 2).sum()),
                            "one_tied_patient_pairs": int((sign_delta == 1).sum()),
                            "all_pair_concordance_change_bound": float(sign_delta.mean() / 2)})
    return {"patients": n, "takes_per_vowel": 3, "patient_pairs": len(i), "take_means": takes.mean(axis=0).tolist(),
            "icc_a1": float(icc), "icc_a1_interval95": interval(boot_icc),
            "pooled_within_sd": float(within), "pooled_within_sd_interval95": interval(boot_sd),
            "take_comparisons": comparisons}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    home, archive = prepare(args.cache, args.fetch)
    measured = read_istanbul(archive["train_data.txt"], 29, 26)
    repeated = read_istanbul(archive["test_data.txt"], 28, 6)
    assert len(measured) == 20 and len(repeated) == 28
    result = {"interpolated_source": home_reference(home), "physician_rated_criterion": severity(measured),
              "separate_repeated_a": repeatability(repeated)}
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
