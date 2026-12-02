"""Recompute all estimates from the workbook XML and explicit training sets."""

import argparse
import hashlib
import json
import math
import statistics
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

import numpy as np


DIGEST = "3dc930f56bcdcab4ba16c5826cf92d0f6e721ff536a425817ce933e032fd733a"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_xml(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected source workbook")
    with zipfile.ZipFile(path) as book:
        sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml"))
        strings = ElementTree.fromstring(book.read("xl/sharedStrings.xml"))
    labels = ["".join(item.itertext()) for item in strings]
    rows = sheet.findall(".//m:sheetData/m:row", NS)

    def cells(row):
        return {cell.get("r").rstrip("0123456789"): cell.findtext("m:v", namespaces=NS)
                for cell in row.findall("m:c", NS)}

    headers = {labels[int(value)]: col for col, value in cells(rows[0]).items()}
    measures = ["AV Paper", "AV High", "AV Medium", "AV Low"]
    data = []
    for row in rows[1:]:
        mapping = cells(row)
        values = [Decimal(mapping[headers[key]]) * 1000 for key in measures]
        assert all(abs(v - round(v)) < Decimal("0.00000001") for v in values)
        data.append(tuple(round(v) for v in values))
    return data


def evaluate(data, sample):
    n = len(sample)
    counts = Counter(sample)
    errors = {i: data[i][3] - data[i][0] for i in counts}
    ordered = sorted(sample, key=errors.__getitem__)
    maes = defaultdict(float)
    hits = Counter()
    below = 0
    for i, frequency in counts.items():
        paper, high, _, low = data[i]
        # Independently form the actual training sample for each held-out person.
        train = [errors[j] for j in ordered if i != j]
        size = len(train)
        if size == 0:
            raise ValueError("A calibration sample needs another participant")
        mean_num = low * size - sum(train)
        mid_num = 2 * low - train[(size - 1) // 2] - train[size // 2]
        alternatives = {
            "raw_low": (low, 1),
            "raw_high": (high, 1),
            "corrected_low": (mean_num, size),
            "median": (mid_num, 2),
            "bounded_mean": (max(-100 * size, min(mean_num, 900 * size)), size),
            "bounded_median": (max(-200, min(mid_num, 1800)), 2),
        }
        below += frequency * (mean_num < -100 * size)
        for key, (numerator, denom) in alternatives.items():
            distance = abs(numerator - paper * denom)
            maes[key] += frequency * distance / denom
            hits[key] += frequency * (distance <= 100 * denom)
    metrics = {k + "_mae": v / (n * 1000) for k, v in maes.items()}
    metrics.update({k + "_within_one_step": v / n for k, v in hits.items()})
    for method in ("corrected_low", "bounded_mean", "median", "bounded_median"):
        metrics[method + "_minus_high_mae"] = metrics[method + "_mae"] - metrics["raw_high_mae"]
    metrics["raw_low_minus_corrected_low_mae"] = metrics["raw_low_mae"] - metrics["corrected_low_mae"]
    for name, ref in (("high", "raw_high"), ("raw_low", "raw_low")):
        metrics["corrected_low_minus_" + name + "_within_one_step"] = (hits["corrected_low"] - hits[ref]) / n
    return metrics, hits, below


def verify(path, result):
    data = read_xml(path)
    n = len(data)
    assert n == result["participants"] == 85
    assert result["source_sha256"] == DIGEST
    assert result["seed"] == 20772 and result["bootstrap_draws"] == 20000

    def check(value, expected):
        assert math.isclose(value, expected, abs_tol=5.1e-11, rel_tol=0), (value, expected)

    for j, name in enumerate(("high", "medium", "low"), 1):
        diffs = [(row[j] - row[0]) / 1000 for row in data]
        bias = statistics.mean(diffs)
        span = 1.96 * statistics.stdev(diffs)
        reference = result["agreement_lograd"][name]
        check(bias, reference["bias_phone_minus_paper"])
        check(bias - span, reference["loa_low"])
        check(bias + span, reference["loa_high"])
    estimates, hits, below = evaluate(data, list(range(n)))
    assert set(estimates) == set(result["metrics"])
    for key, value in estimates.items():
        check(value, result["metrics"][key]["estimate"])
    for key, value in result["within_one_step_counts"].items():
        assert hits[key] == value
    assert below == result["corrected_predictions_below_display_minimum"]

    # Use only the same random draws. Fitting, weighting and quantiles are separate.
    random = np.random.default_rng(20772)
    resampled = defaultdict(list)
    for draw in random.integers(0, n, size=(20000, n)):
        metrics, _, _ = evaluate(data, draw.tolist())
        for key, value in metrics.items():
            resampled[key].append(value)
    for key, values in resampled.items():
        limits = statistics.quantiles(values, n=40, method="inclusive")
        check(limits[0], result["metrics"][key]["lower95"])
        check(limits[-1], result["metrics"][key]["upper95"])
    print(f"Verified {n} paired records, three agreement intervals, "
          f"{len(estimates)} outcomes and all 20,000 refitted participant resamples.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("cache/Data4Zenodo.xlsx"))
    parser.add_argument("--result", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    verify(args.data, json.loads(args.result.read_text(encoding="utf-8")))
