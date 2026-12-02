"""Evaluate fixed one-reference twig-to-leaf forecasts on species-site field summaries."""
import argparse
import csv
import json
from collections import defaultdict
from itertools import combinations
from math import isfinite, log10, pi
from pathlib import Path
from statistics import fmean

MODELS = {"reference": 0.0, "fig": 0.939, "isometry": 1.0}
TWO = log10(2)


def group_by(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    return groups


def load_rows(path):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    keys = set()
    for row in rows:
        key = (row["region"], row["site"], row["taxon"])
        if key in keys or not all(key):
            raise ValueError(f"Duplicate or missing record identifier {key}")
        keys.add(key)
        for name in ("twig_mm2", "leaf_mm2"):
            row[name] = float(row[name])
            if not isfinite(row[name]) or row[name] <= 0:
                raise ValueError(f"Invalid {name} for {key}")
    return rows


def pair_errors(rows, models):
    for a, b in combinations(sorted(rows, key=lambda r: r["taxon"]), 2):
        twig_ratio = a["twig_mm2"] / b["twig_mm2"]
        leaf_ratio = a["leaf_mm2"] / b["leaf_mm2"]
        log_twig, log_leaf = log10(twig_ratio), log10(leaf_ratio)
        yield {
            "region": a["region"], "site": a["site"], "taxon_a": a["taxon"], "taxon_b": b["taxon"],
            "genus_a": a["taxon"].split()[0], "genus_b": b["taxon"].split()[0],
            "habit_a": a.get("habit", ""), "habit_b": b.get("habit", ""),
            "both_in_fig_interior": all(5 <= r["twig_mm2"] <= 75 for r in (a, b)),
            "ratio_at_most_15": max(twig_ratio, 1 / twig_ratio) <= 15,
            "log10_twig_ratio": log_twig, "log10_leaf_ratio": log_leaf,
            **{model: abs(log_leaf - slope * log_twig) for model, slope in models.items()},
        }


def score(pairs, models):
    if not pairs:
        return None
    return {
        model: {
            "mae_log10": fmean(p[model] for p in pairs),
            "within_two": fmean(p[model] <= TWO + 1e-12 for p in pairs),
            "at_least_tenfold_error": fmean(p[model] >= 1 - 1e-12 for p in pairs),
        } for model in models
    }


def balance(site_pairs, models):
    counts = {site: len(pairs) for site, pairs in sorted(site_pairs.items())}
    summary = [s for pairs in site_pairs.values() if (s := score(pairs, models)) is not None]
    if not summary:
        return {"pairs_by_site": counts, "sites_scored": 0, "models": None}
    metrics = {}
    for model in models:
        m = {field: fmean(s[model][field] for s in summary) for field in summary[0][model]}
        m["geometric_fold_error"] = 10 ** m["mae_log10"]
        metrics[model] = m
    reference = metrics["reference"]["mae_log10"]
    fig = metrics["fig"]["mae_log10"]
    return {
        "pairs_by_site": counts, "sites_scored": len(summary), "models": metrics,
        "fig_relative_gain": (reference - fig) / reference if reference else None,
        "fig_minus_isometry_log10": fig - metrics["isometry"]["mae_log10"],
    }


def analyze(rows, output):
    output.mkdir(parents=True, exist_ok=True)
    result, all_pairs = {}, []
    for region, records in group_by(rows, "region").items():
        models = dict(MODELS)
        if region == "New Zealand":
            models["australian_slope"] = 1.80
        sites = group_by(records, "site")
        panels = {site: list(pair_errors(sample, models)) for site, sample in sites.items()}
        all_pairs.extend(p for pairs in panels.values() for p in pairs)
        genera = sorted({r["taxon"].split()[0] for r in records})
        filters = {
            "within_genus": lambda p: p["genus_a"] == p["genus_b"],
            "between_genera": lambda p: p["genus_a"] != p["genus_b"],
            "both_stems_5_to_75_mm2": lambda p: p["both_in_fig_interior"],
            "stem_ratio_at_most_15": lambda p: p["ratio_at_most_15"],
        }
        if region == "New Zealand":
            filters.update({
                "within_divaricate": lambda p: p["habit_a"] == p["habit_b"] == "D",
                "within_nondivaricate": lambda p: p["habit_a"] == p["habit_b"] == "ND",
                "across_habits": lambda p: p["habit_a"] != p["habit_b"],
            })
        def filtered(test):
            return balance({site: [p for p in pairs if test(p)] for site, pairs in panels.items()}, models)

        region_result = {
            "records": len(records), "unique_named_taxa": len({r["taxon"] for r in records}),
            "genera": len(genera), "overall": balance(panels, models),
            "sites": {site: balance({site: pairs}, models) for site, pairs in panels.items()},
            "stem_support": {
                site: {"taxa": len(sample), "min_mm2": min(r["twig_mm2"] for r in sample),
                       "max_mm2": max(r["twig_mm2"] for r in sample),
                       "inside_fig_interior": sum(5 <= r["twig_mm2"] <= 75 for r in sample)}
                for site, sample in sites.items()
            },
            "sensitivity": {name: filtered(test) for name, test in filters.items()},
            "leave_one_genus_out_gain": {
                genus: filtered(lambda p: genus not in (p["genus_a"], p["genus_b"]))["fig_relative_gain"]
                for genus in genera
            },
        }
        if region == "New Zealand":
            alternative = [
                {**r, "twig_mm2": pi * (float(r["diameter_mm"]) ** 2 +
                                         float(r["diameter_sd_mm"]) ** 2) / 4}
                for r in records
            ]
            region_result["sensitivity"]["diameter_second_moment"] = balance(
                {"Waikato": list(pair_errors(alternative, models))}, models
            )
        result[region] = region_result
    (output / "scores.json").write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    with (output / "pair-errors.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for p in all_pairs for k in p)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    analyze(load_rows(args.observations), args.output_directory)
