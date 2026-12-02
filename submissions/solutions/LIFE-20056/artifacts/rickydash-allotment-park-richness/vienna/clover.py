"""Evaluate a same-day pollination indicator on held-out urban clover plots."""
import argparse
import hashlib
import io
import json
from math import isfinite, log1p, sqrt
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from openpyxl import load_workbook


DIGEST = "1b396055c8e2494c0915280e3b40ffdc056bbbccae01d178e5093e2d622b090d"
MODELS = ("training_mean", "visits_per_head_hour", "plot_daily_visits", "open_heads")


def load_data(archive_path):
    with ZipFile(archive_path) as archive:
        raw = archive.read("visitrate_environment.xlsx")
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected version of visitrate_environment.xlsx")
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    tables = {}
    for species, code in [("red_clover", "Tp"), ("white_clover", "Tr")]:
        rows = book["EnvironmentFactors_Seed_" + code].values
        header = next(rows)
        sites = {}
        for row in rows:
            rec = dict(zip(header, row))
            site = rec["StudySite"]
            if site in sites:
                raise ValueError("Duplicate study site")
            values = [float(rec[name]) for name in [f"Seeds{code}Inflo", f"Poll{code}InfloH",
                                                     f"Poll{code}DSite", f"anth{code}Plot"]]
            if not all(isfinite(x) and x >= 0 for x in values):
                raise ValueError("Missing or invalid observation")
            sites[site] = dict(zip(("seeds_per_head", *MODELS[1:]), values))
        tables[species] = sites
    book.close()
    if set(tables["red_clover"]) != set(tables["white_clover"]) or len(sites) != 21:
        raise ValueError("Expected the same 21 locations for both species")
    return tables


def predict(train, test, model):
    ys = [row["seeds_per_head"] for row in train]
    ybar = mean(ys)
    if model == "training_mean":
        return ybar
    xs = [log1p(row[model]) for row in train]
    xbar = mean(xs)
    denominator = sum((x - xbar) ** 2 for x in xs)
    if not denominator:
        return ybar
    slope = sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys)) / denominator
    return ybar + slope * (log1p(test[model]) - xbar)


def score(sites):
    metrics = {}
    for model in MODELS:
        errors = []
        for site, holdout in sites.items():
            train = [v for k, v in sites.items() if k != site]
            errors.append(predict(train, holdout, model) - holdout["seeds_per_head"])
        mse = mean(e * e for e in errors)
        metrics[model] = {"rmse": sqrt(mse), "mae": mean(abs(e) for e in errors),
                          "skill_vs_heldout_mean": 1 - mse / metrics["training_mean"]["rmse"] ** 2
                          if model != "training_mean" else 0.0}
    return metrics


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dryad_zip", type=Path, help="Dryad version 102050 ZIP")
    tables = load_data(p.parse_args().dryad_zip)
    output = {}
    for species, sites in tables.items():
        metrics = score(sites)
        reduced = [score({k: v for k, v in sites.items() if k != removed}) for removed in sites]
        for model in MODELS:
            skills = [r[model]["skill_vs_heldout_mean"] for r in reduced]
            metrics[model]["delete_one_site_skill_range"] = [min(skills), max(skills)]
            for k, v in metrics[model].items():
                metrics[model][k] = [round(x, 6) for x in v] if isinstance(v, list) else round(v, 6)
        output[species] = {"sites": len(sites), "scores": metrics}
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
