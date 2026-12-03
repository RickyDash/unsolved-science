"""Participant-held-out predictions, graphic readout bounds and refitted resampling."""

import random

import numpy as np

COUNTS = np.array([2, 25, 50, 75, 100, 125, 150], dtype=int)
DRAWS = 20000
SEED = 20772


def summarize(predictions, reference):
    residual = predictions - reference
    absolute = np.abs(residual)
    return {
        "mean_absolute_error": float(absolute.mean()),
        "median_absolute_error": float(np.median(absolute)),
        "root_mean_squared_error": float(np.sqrt(np.mean(residual**2))),
        "mean_signed_error": float(residual.mean()),
        "within_0_10": int(np.count_nonzero(absolute <= 0.10)),
    }


def abs_interval(left_low, left_high, right_low, right_high):
    lower = np.maximum(0, np.maximum(left_low - right_high, right_low - left_high))
    upper = np.maximum(np.abs(left_low - right_high), np.abs(left_high - right_low))
    return lower, upper


def reading_bounds(sensor, reference, radius):
    difference = np.abs(sensor - reference[:, None])
    loss_low = np.maximum(0, difference - 2 * radius[:, None])
    loss_high = difference + 2 * radius[:, None]
    base_lo, base_hi, wrist_lo, wrist_hi, candidates = [], [], [], [], []
    for i in range(len(reference)):
        other = np.arange(len(reference)) != i
        low_train = loss_low[other].mean(axis=0)
        high_train = loss_high[other].mean(axis=0)
        allowed = low_train <= high_train.min() + 1e-12
        candidates.append(allowed)
        wrist_lo.append(float(loss_low[i, allowed].min()))
        wrist_hi.append(float(loss_high[i, allowed].max()))
        median_low = np.median((reference - radius)[other])
        median_high = np.median((reference + radius)[other])
        lo, hi = abs_interval(
            median_low, median_high, reference[i] - radius[i], reference[i] + radius[i]
        )
        base_lo.append(lo)
        base_hi.append(hi)
    base_lo, base_hi, wrist_lo, wrist_hi = map(
        np.asarray, (base_lo, base_hi, wrist_lo, wrist_hi)
    )
    return {
        "possible_training_choices_by_count": dict(
            zip(map(str, COUNTS), np.sum(candidates, axis=0).astype(int).tolist())
        ),
        "wrist_mae": [float(wrist_lo.mean()), float(wrist_hi.mean())],
        "other_children_median_mae": [float(base_lo.mean()), float(base_hi.mean())],
        "median_minus_wrist_mae": [
            float((base_lo - wrist_hi).mean()),
            float((base_hi - wrist_lo).mean()),
        ],
        "number_wrist_strictly_closer": [
            int(np.sum(wrist_hi < base_lo)),
            int(np.sum(wrist_lo < base_hi)),
        ],
        "wrist_within_0_10": [
            int(np.sum(wrist_hi <= 0.10)),
            int(np.sum(wrist_lo <= 0.10)),
        ],
    }


def loss_contrast(first, second, reference):
    """Bounds on |first-r| minus |second-r| when both share the same r."""
    lo, hi = reference
    knots = [lo, hi, *first, *second, sum(first) / 2, sum(second) / 2]
    minimum, maximum = [], []
    for point in (x for x in knots if lo <= x <= hi):
        first_min = max(0, first[0] - point, point - first[1])
        second_min = max(0, second[0] - point, point - second[1])
        first_max = max(abs(first[0] - point), abs(first[1] - point))
        second_max = max(abs(second[0] - point), abs(second[1] - point))
        minimum.append(first_min - second_max)
        maximum.append(first_max - second_min)
    # Each objective is piecewise linear between these knots.
    return min(minimum), max(maximum)


def shared_reference_bounds(sensor, reference, radius):
    n, grid_size = sensor.shape
    marks = [
        [(value - r, value + r) for value in row] for row, r in zip(sensor, radius)
    ]
    targets = list(zip(reference - radius, reference + radius))
    regrets = np.zeros((n, grid_size, grid_size))
    for i in range(n):
        for j in range(grid_size):
            for k in range(grid_size):
                if j != k:
                    regrets[i, j, k] = loss_contrast(
                        marks[i][j], marks[i][k], targets[i]
                    )[0]
    lower, upper, choices = [], [], []
    for i in range(n):
        other = np.arange(n) != i
        # A setting cannot win if it loses to some rival under every allowed reading.
        allowed = np.all(regrets[other].sum(axis=0) <= 1e-12, axis=1)
        assert np.any(allowed)
        choices.append(allowed)
        base = (
            np.median((reference - radius)[other]),
            np.median((reference + radius)[other]),
        )
        comparisons = [
            loss_contrast(base, marks[i][j], targets[i])
            for j in np.flatnonzero(allowed)
        ]
        lower.append(min(b[0] for b in comparisons))
        upper.append(max(b[1] for b in comparisons))
    return {
        "median_minus_wrist_mae": [float(np.mean(lower)), float(np.mean(upper))],
        "possible_training_choices_by_count": dict(
            zip(map(str, COUNTS), np.sum(choices, axis=0).astype(int).tolist())
        ),
    }


def refitted_bootstrap(sensor, reference):
    n = len(reference)
    rng = random.Random(SEED)
    weights = np.zeros((DRAWS, n), dtype=np.int16)
    for row in weights:
        for _ in range(n):
            row[rng.randrange(n)] += 1
    # A resample with only one unique child leaves no training data.
    weights = weights[(weights > 0).sum(axis=1) > 1]
    error = np.abs(sensor - reference[:, None])
    order = np.argsort(reference, kind="stable")
    base_total = np.zeros(len(weights))
    wrist_total = np.zeros(len(weights))
    for i in range(n):
        train = weights.copy()
        train[:, i] = 0
        settings = np.argmin(train @ error, axis=1)
        size = train.sum(axis=1)
        cumulative = np.cumsum(train[:, order], axis=1)
        left = np.argmax(cumulative >= ((size + 1) // 2)[:, None], axis=1)
        right = np.argmax(cumulative >= (size // 2 + 1)[:, None], axis=1)
        predictions = (reference[order[left]] + reference[order[right]]) / 2
        base_total += weights[:, i] * np.abs(predictions - reference[i])
        wrist_total += weights[:, i] * error[i, settings]
    base_mae = base_total / n
    wrist_mae = wrist_total / n

    def percentiles(values):
        return np.percentile(values, [2.5, 97.5], method="linear").tolist()

    return {
        "source_people": n,
        "draws": DRAWS,
        "usable_draws": len(weights),
        "seed": SEED,
        "median_minus_wrist_mae_percentile_95": percentiles(base_mae - wrist_mae),
        "median_mae_percentile_95": percentiles(base_mae),
        "wrist_mae_percentile_95": percentiles(wrist_mae),
    }


def evaluate(sensor, reference, radius):
    n = len(reference)
    error = np.abs(sensor - reference[:, None])
    outer_wrist, outer_median, choices = [], [], []
    for i in range(n):
        other = np.arange(n) != i
        choice = int(np.argmin(error[other].mean(axis=0)))
        choices.append(choice)
        outer_wrist.append(sensor[i, choice])
        outer_median.append(np.median(reference[other]))
    wrist = np.array(outer_wrist)
    baseline = np.array(outer_median)
    wrist_loss = np.abs(wrist - reference)
    base_loss = np.abs(baseline - reference)
    gains = base_loss - wrist_loss
    return {
        "children": n,
        "epoch_seconds": 1,
        "counts_grid": COUNTS.tolist(),
        "methods": {
            "threshold_selected_on_other_children": summarize(wrist, reference),
            "median_of_other_children": summarize(baseline, reference),
            **{
                f"fixed_{ac}": summarize(sensor[:, i], reference)
                for i, ac in enumerate(COUNTS)
                if ac in (2, 50, 100)
            },
        },
        "paired": {
            "median_minus_wrist_mae": float(gains.mean()),
            "number_wrist_strictly_closer": int(np.count_nonzero(gains > 0)),
            "number_equal": int(np.count_nonzero(gains == 0)),
            "number_median_strictly_closer": int(np.count_nonzero(gains < 0)),
            "selected_folds_by_count": dict(
                zip(
                    map(str, COUNTS),
                    np.bincount(choices, minlength=len(COUNTS)).tolist(),
                )
            ),
        },
        "reading_uncertainty": reading_bounds(sensor, reference, radius),
        "additional_shared_reference_bounds": shared_reference_bounds(
            sensor, reference, radius
        ),
        "participant_bootstrap": refitted_bootstrap(sensor, reference),
    }
