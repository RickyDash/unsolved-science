"""Compare crown surveys with nearby branch hydraulics in geographically held-out sites."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from math import sqrt
from pathlib import Path

import numpy as np

MODELS = {"persistence": (), "canopy": ("initial",), "canopy_plc": ("initial", "plc")}


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for name in ("plc", "initial", "later"):
            row[name] = None if row[name] == "" else float(row[name])
            if row[name] is not None and not 0 <= row[name] <= 100:
                raise ValueError(f"Invalid percentage in {name}")
    if len({(r["site"], r["species"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate site and species")
    return rows


def site_weights(rows, balanced=True):
    sizes = Counter(r["site"] for r in rows)
    return np.array([1 / sizes[r["site"]] if balanced else 1.0 for r in rows])


def fit(rows, columns, balanced=True):
    weight = np.sqrt(site_weights(rows, balanced))
    design = np.array([[1.0, *(r[k] for k in columns)] for r in rows])
    target = np.array([r["later"] for r in rows])
    coefficients, _, rank, _ = np.linalg.lstsq(design * weight[:, None], target * weight, rcond=None)
    if rank != len(columns) + 1:
        raise ValueError("Training design is rank deficient")
    return coefficients.tolist()


def predict(row, columns, coefficients, bounded=True):
    estimate = coefficients[0] + sum(b * row[k] for b, k in zip(coefficients[1:], columns, strict=True))
    return min(100.0, max(0.0, estimate)) if bounded else estimate


def evaluate(rows, group="site", balanced=True, bounded=True):
    records = []
    for level in sorted({r[group] for r in rows}):
        train = [r for r in rows if r[group] != level]
        test = [r for r in rows if r[group] == level]
        models = {m: fit(train, cols, balanced) for m, cols in MODELS.items() if cols}
        for row in test:
            record = {k: row[k] for k in ("region", "site", "species", "plc", "initial", "later")}
            record["persistence"] = row["initial"]
            for model, coeff in models.items():
                record[model] = predict(row, MODELS[model], coeff, bounded)
            records.append(record)
    return records


def scores(records, balanced=True):
    weights = site_weights(records, balanced)
    result = {}
    for name in MODELS:
        residual = np.array([r[name] - r["later"] for r in records])
        result[name] = {"mae": float(np.average(np.abs(residual), weights=weights)),
                        "rmse": sqrt(float(np.average(residual**2, weights=weights)))}
    result["augmented_minus_canopy_mae"] = result["canopy_plc"]["mae"] - result["canopy"]["mae"]
    return result


def describe_coverage(rows):
    groups = defaultdict(list)
    for row in rows:
        if row["initial"] is None or row["later"] is None:
            group = "missing_crown_census"
        else:
            group = "complete" if row["plc"] is not None else "missing_drought_plc"
        groups[group].append(row)
    result = {}
    for group, cases in groups.items():
        entry = {"rows": len(cases), "sites": len({r["site"] for r in cases}),
                 "species": len({r["species"] for r in cases})}
        if group != "missing_crown_census":
            error = [abs(r["initial"] - r["later"]) for r in cases]
            entry["site_balanced_persistence_mae"] = float(np.average(error, weights=site_weights(cases)))
        result[group] = entry
    return result


def analyze(rows):
    complete = [r for r in rows if all(r[k] is not None for k in ("initial", "later", "plc"))]
    primary = evaluate(complete)
    sites = sorted({r["site"] for r in complete})
    grouped = {site: scores([r for r in primary if r["site"] == site]) for site in sites}
    leave_one_out = {site: scores(evaluate([r for r in complete if r["site"] != site]))
                     for site in sites}
    region_rows = evaluate(complete, group="region")
    region_scores = {region: scores([r for r in region_rows if r["region"] == region])
                     for region in sorted({r["region"] for r in complete})}
    full_coefficients = {name: fit(complete, columns) for name, columns in MODELS.items() if columns}
    scorecard = {
        "source_rows": len(rows), "source_sites": len({r["site"] for r in rows}),
        "coverage": describe_coverage(rows), "held_site": scores(primary),
        "by_held_site": grouped, "omitted_site_then_refit": leave_one_out,
        "held_region": scores(region_rows), "by_held_region": region_scores,
        "equal_row_weights": scores(evaluate(complete, balanced=False), balanced=False),
        "unbounded_predictions": scores(evaluate(complete, bounded=False)),
        "without_northern_table_lands": scores(evaluate([r for r in complete if r["region"] != "Northern Table Lands"])),
        "full_sample_coefficients": full_coefficients,
    }
    return primary, region_rows, scorecard


def write_csv(path, records):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("input/field-table.csv"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    site_records, region_records, metrics = analyze(read_rows(args.input))
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "held-site.csv", site_records)
    write_csv(args.out / "held-region.csv", region_records)
    (args.out / "scores.json").write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n")
