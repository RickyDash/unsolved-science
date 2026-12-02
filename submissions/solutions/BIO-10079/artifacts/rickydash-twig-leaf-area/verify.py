"""Independent reconstruction from publisher tables, original data and PDF text objects."""
import argparse
import csv
import json
import math
import re
from pathlib import Path

import fitz
import numpy as np
import pandas as pd


def new_zealand_publisher(raw):
    with fitz.open(raw / "waikato.pdf") as doc:
        lines = [s.strip() for s in doc[2].get_text().splitlines()]
    numbers = []
    for i, code in enumerate(lines):
        if not re.fullmatch(r"(COP|PIT|MEL|SOP)[a-z]+", code):
            continue
        tokens = lines[i - 1].split()
        taxon = " ".join(tokens[:2])
        if "subsp." in tokens:
            taxon += " subsp. " + tokens[tokens.index("subsp.") + 1]
        n, habit = int(lines[i + 1]), lines[i + 2]
        d, sd = (float(s) for s in lines[i + 4].split("±"))
        internode_leaves = float(lines[i + 5].split("±")[0])
        leaf = internode_leaves / 2 if code.startswith("COP") else internode_leaves
        numbers.append(("Waikato", taxon, math.pi * (d / 2) ** 2, leaf, habit, n, d, sd))
    assert len(numbers) == 24 and len(set(r[1] for r in numbers)) == 24
    return pd.DataFrame(numbers, columns=["site", "taxon", "twig_mm2", "leaf_mm2", "habit",
                                          "individuals", "diameter_mm", "diameter_sd_mm"])


def matrix_errors(plant, slopes):
    # Subtract taxon-specific residuals. This independently computes the unordered
    # forecast errors without dividing one taxon's observed or predicted area by another.
    n = len(plant)
    upper = np.triu_indices(n, 1)
    output = {}
    for name, b in slopes.items():
        residual = (np.log(plant.leaf_mm2.to_numpy()) - b * np.log(plant.twig_mm2.to_numpy())) / np.log(10)
        output[name] = np.abs(np.subtract.outer(residual, residual))[upper]
    names = plant.taxon.to_numpy()
    return pd.DataFrame({"taxon_a": names[upper[0]], "taxon_b": names[upper[1]], **output})


def audit(raw, published_inputs, results):
    field = pd.read_csv(published_inputs)
    prepared = pd.read_csv(results / "pair-errors.csv")
    scores = json.loads((results / "scores.json").read_text())
    author = pd.read_csv(raw / "aus-corners-data.csv").rename(columns={
        "species_name": "taxon", "twig A": "twig_mm2", "ind lf A": "leaf_mm2",
    })
    author["site"] = author.site.str.title()
    printed = pd.read_csv(raw / "aus-table2.csv")
    nz = new_zealand_publisher(raw)
    key = ["site", "taxon"]
    numeric = ["twig_mm2", "leaf_mm2"]
    independent = pd.concat([author, nz], ignore_index=True).set_index(key).sort_index()
    target = field.set_index(key).sort_index()
    pd.testing.assert_index_equal(target.index, independent.index)
    np.testing.assert_allclose(target[numeric], independent[numeric], rtol=2e-15, atol=1e-14)
    pd.testing.assert_series_equal(target.loc["Waikato"].habit, independent.loc["Waikato"].habit)
    nzcols = ["individuals", "diameter_mm", "diameter_sd_mm"]
    np.testing.assert_allclose(target.loc["Waikato", nzcols], independent.loc["Waikato", nzcols])

    with fitz.open(raw / "ficus.pdf") as doc:
        page = doc[3].get_text()
    pattern = r"TLA\s+SA\s+0\.91\s+1\.009\s+0\.892–1\.141\s+0\.885\s+ILA\s+0\.84\s+([.\d]+)"
    fig_slope = float(re.search(pattern, page)[1])
    with (raw / "aus-exponent.csv").open(newline="") as stream:
        au_slope = float(next(csv.DictReader(stream))["slope"])
    assert fig_slope == 0.939 and au_slope == 1.80
    slopes = {"reference": 0.0, "fig": fig_slope, "isometry": 1.0}
    predictions_checked = 0
    output = {}
    for region, records in field.groupby("region"):
        fits = dict(slopes)
        if region == "New Zealand":
            fits["australian_slope"] = au_slope
        per_site = []
        for site in records.site.unique():
            inp = independent.loc[site].reset_index().sort_values("taxon")
            matrix = matrix_errors(inp, fits).set_index(["taxon_a", "taxon_b"]).sort_index()
            expected = prepared[prepared.site == site].set_index(["taxon_a", "taxon_b"]).sort_index()
            pd.testing.assert_index_equal(matrix.index, expected.index)
            np.testing.assert_allclose(matrix, expected[list(fits)], atol=3e-14, rtol=0)
            predictions_checked += matrix.size
            per_site.append(pd.DataFrame({
                "mae_log10": matrix.mean(),
                "within_two": matrix.le(np.log10(2) + 1e-12).mean(),
                "at_least_tenfold_error": matrix.ge(1 - 1e-12).mean(),
            }))
        equal_site = sum(per_site) / len(per_site)
        for model, row in equal_site.iterrows():
            for metric, value in row.items():
                assert math.isclose(value, scores[region]["overall"]["models"][model][metric], abs_tol=2e-14)
        output[region] = equal_site.to_dict(orient="index")

    archival = author.set_index(key).sort_index()[numeric]
    source = printed.set_index(key).sort_index()[numeric]
    pd.testing.assert_index_equal(archival.index, source.index)
    assert np.array_equal(archival.twig_mm2, source.twig_mm2)
    diff = (archival.leaf_mm2 - source.leaf_mm2).abs()
    assert diff.max() <= 0.500001
    pp = [matrix_errors(s.sort_values("taxon"), slopes)[list(slopes)] for _,s in printed.groupby("site")]
    pub_scores = {model: float(np.mean([m[model].mean() for m in pp])) for model in slopes}
    return {
        "publisher_table_australia_rows": len(printed), "australian_max_leaf_rounding_mm2": float(diff.max()),
        "waikato_independently_extracted_rows": len(nz), "waikato_opposite_leaf_taxa": int(nz.taxon.str.startswith("Coprosma ").sum()),
        "independently_checked_pair_model_errors": predictions_checked, "unordered_pairs_checked": len(prepared),
        "fresh_input_audit": "Original Australian input file and independently parsed Waikato PDF text objects",
        "independent_equal_site_metrics": output, "australian_table2_mae_log10": pub_scores,
        "australian_table2_fig_relative_gain": 1 - pub_scores["fig"] / pub_scores["reference"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_directory", type=Path)
    parser.add_argument("observations", type=Path)
    parser.add_argument("results_directory", type=Path)
    parser.add_argument("output_json", type=Path)
    args = parser.parse_args()
    result = audit(args.raw_directory, args.observations, args.results_directory)
    args.output_json.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
