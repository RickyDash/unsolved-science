"""Compare bright and held-out bias-corrected dim Radner reading scores."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import openpyxl


URL = "https://zenodo.org/api/records/8158654/files/Data4Zenodo.xlsx/content"
SHA256 = "3dc930f56bcdcab4ba16c5826cf92d0f6e721ff536a425817ce933e032fd733a"
SEED = 20772
DRAWS = 20_000
STEP = 100  # The file's exact unit is 0.001 LogRAD. A sentence step is 0.100.


def read_scores(path):
    if not path.exists():
        request = Request(URL, headers={"User-Agent": "Radner-replication/1.0"})
        with urlopen(request, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise ValueError("Downloaded workbook does not match the source version")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Local workbook does not match the source version")

    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        rows = iter(book["Foglio1"].values)
        headers = next(rows)
        columns = [headers.index(key) for key in ("AV Paper", "AV High", "AV Medium", "AV Low")]
        values = np.array([[row[i] for i in columns] for row in rows], dtype=float)
    finally:
        book.close()
    if values.shape != (85, 4) or not np.isfinite(values).all():
        raise ValueError("Expected 85 complete four-condition records in this release")
    scaled = values * 1000
    if not np.allclose(scaled, np.rint(scaled), rtol=0, atol=1e-8):
        raise ValueError("Unexpected reading-score precision")
    return np.rint(scaled).astype(np.int64)


def evaluate(weights, paper, high, low):
    """Rows of weights are samples. Delete every copy of a test participant."""
    n = weights.sum(axis=1, keepdims=True)
    train_n = n - weights
    if (train_n == 0).any():
        raise ValueError("Calibration requires at least two different participants")
    dim_error = low - paper
    bright_error = high - paper
    weighted_sum = (weights @ dim_error)[:, None]
    train_sum = weighted_sum - weights * dim_error
    residual_numerator = dim_error * train_n - train_sum

    def average(values):
        return (weights * values).sum(axis=1) / n[:, 0]

    raw_dim = average(abs(dim_error)) / 1000
    adjusted_dim = average(abs(residual_numerator) / train_n) / 1000
    bright = average(abs(bright_error)) / 1000
    dim_hit = average(abs(dim_error) <= STEP)
    # Compare integers, retaining exact one-step boundary ties.
    adjusted_hit = average(abs(residual_numerator) <= STEP * train_n)
    bright_hit = average(abs(bright_error) <= STEP)
    results = {
        "raw_low_mae": raw_dim,
        "corrected_low_mae": adjusted_dim,
        "raw_high_mae": bright,
        "corrected_low_minus_high_mae": adjusted_dim - bright,
        "raw_low_minus_corrected_low_mae": raw_dim - adjusted_dim,
        "raw_low_within_one_step": dim_hit,
        "corrected_low_within_one_step": adjusted_hit,
        "raw_high_within_one_step": bright_hit,
        "corrected_low_minus_high_within_one_step": adjusted_hit - bright_hit,
        "corrected_low_minus_raw_low_within_one_step": adjusted_hit - dim_hit,
    }
    # Exploratory sensitivity, added after the primary analysis. Use a median
    # suited to absolute error and the phone's two published display bounds.
    order = np.argsort(dim_error, kind="stable")
    sorted_errors = dim_error[order]
    sorted_weights = weights[:, order]
    cumulative = np.cumsum(sorted_weights, axis=1)
    preceding = np.empty_like(weights)
    preceding[:, order] = cumulative - sorted_weights

    def training_order_statistic(rank):
        # Skip the entire block of copies of the participant being predicted.
        full_rank = rank + np.where(rank >= preceding, weights, 0)
        return np.stack([
            sorted_errors[np.searchsorted(counts, ranks, side="right")]
            for counts, ranks in zip(cumulative, full_rank)
        ])

    median_twice = (training_order_statistic((train_n - 1) // 2)
                    + training_order_statistic(train_n // 2))
    mean_prediction = low * train_n - train_sum
    median_prediction = 2 * low - median_twice
    alternatives = (
        ("bounded_mean", np.clip(mean_prediction, -100 * train_n, 900 * train_n), train_n),
        ("median", median_prediction, 2),
        ("bounded_median", np.clip(median_prediction, -200, 1800), 2),
    )
    for name, prediction, denominator in alternatives:
        error = abs(prediction - paper * denominator)
        mae = average(error / denominator) / 1000
        results[name + "_mae"] = mae
        results[name + "_minus_high_mae"] = mae - bright
        results[name + "_within_one_step"] = average(error <= STEP * denominator)
    return results


def analyze(scores):
    paper, high, medium, low = scores.T
    n = len(scores)
    points = evaluate(np.ones((1, n), dtype=int), paper, high, low)
    generator = np.random.default_rng(SEED)
    intervals = {key: [] for key in points}
    for start in range(0, DRAWS, 250):
        size = min(250, DRAWS - start)
        indices = generator.integers(0, n, size=(size, n))
        weights = np.zeros((size, n), dtype=np.int64)
        np.add.at(weights, (np.arange(size)[:, None], indices), 1)
        for key, values in evaluate(weights, paper, high, low).items():
            intervals[key].extend(values)

    metrics = {}
    for key, point in points.items():
        lo, hi = np.quantile(intervals[key], [0.025, 0.975])
        metrics[key] = {"estimate": round(float(point[0]), 10),
                        "lower95": round(float(lo), 10), "upper95": round(float(hi), 10)}
    agreement = {}
    for name, phone in (("high", high), ("medium", medium), ("low", low)):
        differences = (phone - paper) / 1000
        bias = differences.mean()
        spread = differences.std(ddof=1)
        agreement[name] = {
            "bias_phone_minus_paper": round(float(bias), 10),
            "loa_low": round(float(bias - 1.96 * spread), 10),
            "loa_high": round(float(bias + 1.96 * spread), 10),
        }
    dim_error = low - paper
    offset_sum = dim_error.sum() - dim_error
    return {
        "participants": n, "seed": SEED, "bootstrap_draws": DRAWS,
        "source_sha256": SHA256,
        "agreement_lograd": agreement, "metrics": metrics,
        "within_one_step_counts": {
            k: round(float(points[k + "_within_one_step"][0] * n))
            for k in ("raw_low", "corrected_low", "raw_high")
        },
        "corrected_predictions_below_display_minimum": int(
            (low * (n - 1) - offset_sum < -100 * (n - 1)).sum()
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("cache/Data4Zenodo.xlsx"))
    parser.add_argument("--output", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    result = analyze(read_scores(args.data))
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
