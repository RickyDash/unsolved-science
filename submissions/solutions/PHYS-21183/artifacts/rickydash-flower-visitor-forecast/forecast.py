"""Score next-year flower visitor identities from two earlier years at the same site."""
import argparse
import hashlib
import io
import json
from collections import Counter
from math import log2
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

import pandas as pd


SOURCE = "OIK-07303_database.csv"
SHA256 = "9a9d865501d80312b0d856cc023956020fb99f744dba2b6c3192aa1540e20a3f"
MODELS = ("site", "month", "plant", "plant_month")


def read_source(path):
    with ZipFile(path) as archive:
        data = archive.read(SOURCE)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected database digest. Use the archive version in README.md.")
    columns = ["study", "sSite", "cdate", "lower", "higher", "freq"]
    df = pd.read_csv(io.BytesIO(data), usecols=columns, encoding="latin-1", keep_default_na=False)
    if df[columns[:-1]].eq("").any().any() or (df.freq < 0).any() or (df.freq % 1 != 0).any():
        raise ValueError("Invalid survey labels or frequency")
    total_rows = len(df)
    df = df.loc[df.freq > 0].copy()
    dates = pd.to_datetime(df.cdate, format="%Y-%m-%d")
    df["year"], df["month"] = dates.dt.year, dates.dt.month
    coverage = df.groupby(["study", "sSite", "year"]).agg(days=("cdate", "nunique"), months=("month", "nunique"))
    sufficient = coverage.loc[(coverage.days >= 4) & (coverage.months >= 2)].index
    blocks = [(study, site, year) for study, site, year in sufficient
              if (study, site, year-1) in sufficient and (study, site, year-2) in sufficient]
    counts = (df.groupby(["study", "sSite", "year", "month", "lower", "higher"], sort=True)
              .freq.agg(records="size", visits="sum").reset_index())
    unit_years = {key: group[["month", "lower", "higher", "records", "visits"]]
                  for key, group in counts.groupby(["study", "sSite", "year"])}
    inventory = {"source_rows": total_rows, "zero_frequency_rows_excluded": total_rows-len(df),
                 "source_studies": int(df.study.nunique()), "source_site_units": len(df.groupby(["study","sSite"])),
                 "eligible_test_blocks": len(blocks)}
    return blocks, unit_years, inventory


def fit_prior(train, weight):
    visitors, months, plants, pairs = Counter(), Counter(), Counter(), Counter()
    month_visitor, plant_visitor, pair_visitor = Counter(), Counter(), Counter()
    for month, plant, visitor, count in train[["month", "lower", "higher", weight]].itertuples(index=False, name=None):
        visitors[visitor] += count
        months[month] += count
        plants[plant] += count
        pairs[month, plant] += count
        month_visitor[month, visitor] += count
        plant_visitor[plant, visitor] += count
        pair_visitor[month, plant, visitor] += count
    return visitors, months, plants, pairs, month_visitor, plant_visitor, pair_visitor


def evaluate(earlier, recent, test, weight, strength):
    train = pd.concat([earlier, recent])
    vis, months, plants, pm, mv, pv, pmv = fit_prior(train, weight)
    n_train, n_known = vis.total(), len(vis)
    # Reserve the same novelty probability for every model, learned before the test year.
    earlier_taxa = set(earlier.higher)
    novel_last_year = recent.loc[~recent.higher.isin(earlier_taxa), weight].sum()
    p_new = float((novel_last_year + 0.5) / (recent[weight].sum() + 1.0))
    loss = dict.fromkeys(MODELS, 0.0)
    total, unknown, new_plant, new_plant_month = 0, 0, 0, 0
    for month, plant, visitor, count in test[["month", "lower", "higher", weight]].itertuples(index=False, name=None):
        total += count
        new_plant += count * (plant not in plants)
        new_plant_month += count * ((month, plant) not in pm)
        if visitor in vis:
            site_p = (vis[visitor] + 0.5) / (n_train + 0.5 * n_known)
            month_p = (mv[month, visitor] + strength * site_p) / (months[month] + strength)
            plant_p = (pv[plant, visitor] + strength * site_p) / (plants[plant] + strength)
            pm_p = (pmv[month, plant, visitor] + strength * month_p) / (pm[month, plant] + strength)
            probabilities = [(1 - p_new) * q for q in (site_p, month_p, plant_p, pm_p)]
        else:
            unknown += count
            probabilities = [p_new] * len(MODELS)
        for model, probability in zip(MODELS, probabilities):
            loss[model] -= count * log2(probability)
    scores = {model: value / total for model, value in loss.items()}
    return {
        "n_test": total, "new_visitor": unknown, "new_plant": new_plant, "new_plant_month": new_plant_month,
        "n_train": n_train, "known_visitor_taxa": n_known, "p_new_visitor": p_new,
        "bits": scores, "gain_bits": scores["month"] - scores["plant_month"],
    }


def summarize(blocks):
    by_study = {}
    for study in sorted({b["study"] for b in blocks}):
        subset = [b for b in blocks if b["study"] == study]
        per_site = []
        for site in sorted({b["site"] for b in subset}):
            years = [b for b in subset if b["site"] == site]
            per_site.append({k: mean(b["bits"][k] for b in years) for k in MODELS})
        bits = {k: mean(s[k] for s in per_site) for k in MODELS}
        by_study[study] = {"sites": len(per_site), "site_years": len(subset),
                           "n_test": sum(b["n_test"] for b in subset),
                           "new_visitor": sum(b["new_visitor"] for b in subset),
                           "bits": bits, "gain_bits": bits["month"] - bits["plant_month"]}
    bits = {k: mean(s["bits"][k] for s in by_study.values()) for k in MODELS}
    gains = [s["gain_bits"] for s in by_study.values()]
    omit = [mean(value for k,value in enumerate(gains) if k != i) for i in range(len(gains))]
    return {"study_balanced_bits": bits, "study_balanced_gain_bits": bits["month"] - bits["plant_month"],
            "positive_studies": sum(g > 0 for g in gains), "positive_blocks": sum(b["gain_bits"] > 0 for b in blocks),
            "total_test": sum(b["n_test"] for b in blocks), "total_new_visitor": sum(b["new_visitor"] for b in blocks),
            "delete_one_study_gain_range": [min(omit), max(omit)], "studies": by_study}


def rounded(obj):
    if isinstance(obj, float):
        return round(obj, 8)
    if isinstance(obj, list):
        return [rounded(v) for v in obj]
    if isinstance(obj, dict):
        return {k: rounded(v) for k, v in obj.items()}
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dryad_zip", type=Path)
    args = parser.parse_args()
    blocks, unit_years, inventory = read_source(args.dryad_zip)
    results = {"inventory": inventory, "variants": {}}
    for name, weight, strength in [("primary", "records", 20), ("weak_smoothing", "records", 5),
                                   ("strong_smoothing", "records", 100), ("frequency_weight", "visits", 20)]:
        scores = []
        for study, site, year in blocks:
            tables = [unit_years[study, site, t] for t in (year-2, year-1, year)]
            metrics = evaluate(*tables, weight, strength)
            scores.append({"study": study, "site": site, "year": year, **metrics})
        variant = {"weight": weight, "smoothing": strength, **summarize(scores)}
        if name == "primary":
            variant["blocks"] = scores
        results["variants"][name] = variant
    print(json.dumps(rounded(results), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
