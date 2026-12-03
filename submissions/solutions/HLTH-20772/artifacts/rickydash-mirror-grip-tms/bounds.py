"""Integer bounds on a fixed screen when plot marks overlap and sites are unlabelled."""

from itertools import product
from math import ceil

import numpy as np
from scipy.stats import beta

GROUPS = ("contralateral", "bilateral", "ipsilateral")


def value_bands(runs, intercept, slope, height, guard):
    """Enclose CCC for every center in a contiguous run of marker ink."""
    scale = -slope
    return [
        (
            (intercept - last - guard) / scale,
            (intercept - first + guard) / scale,
            1 if height is None else ceil((last - first + 1) / height),
        )
        for first, last in runs
    ]


def witnessed_counts(bands, n, cutoff):
    above = sum(minimum for low, _, minimum in bands if low > cutoff)
    below = sum(minimum for _, high, minimum in bands if high < cutoff)
    if sum(b[2] for b in bands) > n:
        raise ValueError("More required participants than the published group total")
    return [above, n - below]


def compositions(total, parts):
    if parts == 1:
        yield (total,)
        return
    for first in range(total + 1):
        for tail in compositions(total - first, parts - 1):
            yield (first,) + tail


def square_range(lo, hi, anchor):
    left = (lo - anchor) ** 2
    right = (hi - anchor) ** 2
    shortest = np.where((lo <= anchor) & (anchor <= hi), 0.0, np.minimum(left, right))
    return shortest, np.maximum(left, right)


def moment_enclosure(bands, group, cutoff):
    """Additional outer bounds assuming all centers are within the printed ink bands."""
    n = group["total"]
    mean, sd = group["mean"], group["sd"]
    low = np.array([b[0] for b in bands])
    high = np.array([b[1] for b in bands])
    minimum = np.array([b[2] for b in bands], dtype=int)
    tolerance = 1e-10
    shift = np.arange(-2, 11)[:, None] / 8.0
    sq_low, sq_high = square_range(low, high, shift)
    mean_sq_low, mean_sq_high = square_range(mean - 0.005, mean + 0.005, shift[:, 0])
    # The printed SD is rounded to two decimals. Enclose both n and n−1 conventions.
    q_low = (n - 1) * (sd - 0.005) ** 2 + n * mean_sq_low
    q_high = n * (sd + 0.005) ** 2 + n * mean_sq_high
    lower, upper, retained = n, 0, 0
    for extra in compositions(n - int(minimum.sum()), len(bands)):
        counts = minimum + extra
        if counts @ low > n * (mean + 0.005) + tolerance:
            continue
        if counts @ high < n * (mean - 0.005) - tolerance:
            continue
        if np.any(sq_low @ counts > q_high + tolerance):
            continue
        if np.any(sq_high @ counts < q_low - tolerance):
            continue
        retained += 1
        lower = min(lower, int(counts[low > cutoff].sum()))
        upper = max(upper, int(counts[high >= cutoff].sum()))
    if not retained:
        raise ValueError(
            "Published moments and the plotted bands have no compatible allocation"
        )
    return [lower, upper], retained


def exact_binomial_envelope(lo, hi, n):
    lower = 0.0 if lo == 0 else float(beta.ppf(0.025, lo, n - lo + 1))
    upper = 1.0 if hi == n else float(beta.ppf(0.975, hi + 1, n - hi))
    return [lower, upper]


def cohort_metrics(bounds, totals, intervals=False):
    n = sum(totals)
    pos = totals[1] + totals[2]
    neg = totals[0]
    # A table is indexed by true positives and true negatives.
    tables = {
        (bilateral + ipsilateral, neg - contralateral)
        for contralateral, bilateral, ipsilateral in product(
            *(range(lo, hi + 1) for lo, hi in bounds)
        )
    }

    def limits(xs):
        values = list(xs)
        return [min(values), max(values)]

    tp = limits(t for t, _ in tables)
    tn = limits(t for _, t in tables)
    correct = limits(t + u for t, u in tables)
    out = {
        "participants": n,
        "reference_positive": pos,
        "reference_negative": neg,
        "screen_positive_by_tms_group": dict(zip(GROUPS, bounds)),
        "true_positives": tp,
        "true_negatives": tn,
        "false_negatives": [pos - tp[1], pos - tp[0]],
        "sensitivity": [x / pos for x in tp],
        "specificity": [x / neg for x in tn],
        "balanced_accuracy": limits((t / pos + u / neg) / 2 for t, u in tables),
        "correct": correct,
        "accuracy": [x / n for x in correct],
        "always_positive_correct": pos,
        "always_positive_accuracy": pos / n,
        "gain_in_correct_vs_always_positive": [x - pos for x in correct],
    }
    if intervals:
        out["sensitivity_binomial_95_envelope"] = exact_binomial_envelope(*tp, pos)
        out["specificity_binomial_95_envelope"] = exact_binomial_envelope(*tn, neg)
    return out


def both_cohorts(pooled, groups, intervals=False):
    leuven = []
    for (lo, hi), g in zip(pooled, groups):
        leuven.append([max(0, lo - g["melbourne"]), min(g["leuven"], hi)])
    return {
        "all_sites": cohort_metrics(pooled, [g["total"] for g in groups], intervals),
        "leuven": cohort_metrics(leuven, [g["leuven"] for g in groups], intervals),
    }
