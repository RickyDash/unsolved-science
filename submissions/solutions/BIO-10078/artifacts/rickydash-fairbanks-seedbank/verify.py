"""Independent PDF word-coordinate extraction and decimal-arithmetic forecast check."""

from argparse import ArgumentParser
from collections import Counter
from csv import DictReader
from decimal import Decimal, getcontext
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

import pymupdf

D = Decimal
getcontext().prec = 40
METHODS = ("curve", "last", "updated", "zero")
PAIRS = {
    "curve_minus_last": ("curve", "last"),
    "last_minus_updated": ("last", "updated"),
    "curve_minus_updated": ("curve", "updated"),
}


def close(a, b):
    if not isclose(float(a), float(b), abs_tol=1e-10, rel_tol=1e-10):
        raise AssertionError(f"{a} != {b}")


def compare_tree(expected, actual):
    if isinstance(expected, dict):
        assert expected.keys() == actual.keys()
        for k in expected:
            compare_tree(expected[k], actual[k])
    elif isinstance(expected, (list, tuple)):
        assert len(expected) == len(actual)
        for a, b in zip(expected, actual, strict=True):
            compare_tree(a, b)
    elif isinstance(expected, str):
        assert expected == actual
    else:
        close(expected, actual)


def scan_pdf(page, row_limits, columns):
    """Read physical left-to-right cells on baselines identified by their depth numerals."""
    words = page.get_text("words")

    def in_column(w, col):
        return columns[col][0] <= w[0] < columns[col][1]

    anchor_y = sorted(
        w[1]
        for w in words
        if row_limits[0] <= w[1] <= row_limits[1] and in_column(w, "depth") and w[4] in ("2", "15")
    )
    bases = []
    for y in anchor_y:
        if not bases or abs(bases[-1] - y) > 1:
            bases.append(y)
    assert len(bases) == 21
    species = ""
    result = {}
    for y in bases:
        row = sorted([w for w in words if abs(w[1] - y) < 1.3], key=lambda w: w[0])
        cells = {n: [w[4] for w in row if in_column(w, n)] for n in columns}
        species = " ".join(cells["name"]).replace("’", "'") or species
        depth = "pooled" if {"2", "15"} <= set(cells["depth"]) else cells["depth"][0]
        key = (species, depth)
        assert key not in result
        result[key] = cells
    return result


def from_sources(source):
    early = source / "alaska19.pdf"
    late = source / "alaska24.pdf"
    assert (
        sha256(early.read_bytes()).hexdigest()
        == "5623c1f5e1483beb73f12e0b62e3eecec89b04cafd60325558193576c9c8d866"
    )
    assert (
        sha256(late.read_bytes()).hexdigest()
        == "8fd62a1f32ffecb287f7c35bb8b73f3aaf492de3e47ab8870f94865c9ba198f4"
    )
    with pymupdf.open(early) as f:
        co = scan_pdf(
            f[5], (198, 405), {"name": (30, 146), "depth": (148, 184), "B": (192, 224), "R": (225, 251)}
        )
        e = scan_pdf(f[2], (108, 313), {"name": (50, 217), "depth": (234, 278), "mean": (345, 418)})
    with pymupdf.open(late) as f:
        y = scan_pdf(
            f[5],
            (104, 294),
            {"name": (34, 156), "depth": (161, 212), "early": (240, 297), "late": (316, 371)},
        )
    assert co.keys() == e.keys() == y.keys()
    rows = []
    for key, c in co.items():
        end = y[key]["late"]
        assert len(end) == 3
        rows.append(
            dict(
                species=key[0],
                depth_cm=key[1],
                planned_packets=8 if key[1] == "pooled" else 4,
                B=D(c["B"][0]),
                R=D(c["R"][0]),
                original_19_7=D(e[key]["mean"][0]),
                retabulated_19_7=D(y[key]["early"][0]),
                observed_24_7=D(end[0]),
                se_24_7=D(end[-1]),
            )
        )
    return rows


def restored(mean, packets):
    nearest = (mean * packets).to_integral_value()
    assert abs(nearest / packets - mean) <= D(".05") and D(1) / packets > D(".1")
    return nearest / packets


def forecasts(rows, version, dragonhead_rate=None):
    obs = []
    for x in rows:
        early = x["retabulated_19_7"] if version == "later_early_table" else x["original_19_7"]
        y = x["observed_24_7"]
        if version == "integer_means":
            early, y = [restored(v, D(x["planned_packets"])) for v in (early, y)]
        r = (
            dragonhead_rate
            if dragonhead_rate is not None and x["species"] == "American dragonhead"
            else x["R"]
        )
        prediction = {
            "curve": x["B"] * (D("24.7") * r.ln()).exp(),
            "last": early,
            "updated": early * r * r * r * r * r,
            "zero": D(0),
        }
        obs.append(
            dict(
                species=x["species"],
                depth_cm=x["depth_cm"],
                observed=y,
                observed_se=x["se_24_7"],
                **prediction,
            )
        )
    return obs


def summarize(data, equal_species=True):
    counts = Counter(p["species"] for p in data)
    weights = [
        D(1) / (len(counts) * counts[p["species"]]) if equal_species else D(1) / len(data) for p in data
    ]
    metrics = {}
    for m in METHODS:
        errors = [p[m] - p["observed"] for p in data]
        metrics[m] = {
            "mean_absolute_error": sum(w * abs(e) for e, w in zip(errors, weights, strict=True)),
            "mean_signed_error": sum(w * e for e, w in zip(errors, weights, strict=True)),
            "root_mean_squared_error": sum(w * e * e for e, w in zip(errors, weights, strict=True)).sqrt(),
        }
    return {
        "methods": metrics,
        "differences": {
            k: metrics[a]["mean_absolute_error"] - metrics[b]["mean_absolute_error"]
            for k, (a, b) in PAIRS.items()
        },
    }


def check_rounding(data):
    counts = Counter(p["species"] for p in data)
    totals = {m: [D(0), D(0)] for m in METHODS}
    for p in data:
        w = D(1) / (len(counts) * counts[p["species"]])
        y = (max(0, p["observed_24_7"] - D(".05")), min(100, p["observed_24_7"] + D(".05")))
        last = (max(0, p["original_19_7"] - D(".05")), min(100, p["original_19_7"] + D(".05")))
        r = (max(0, p["R"] - D(".005")), min(1, p["R"] + D(".005")))
        b = (p["B"] - D(".05"), p["B"] + D(".05"))
        p_range = {
            "zero": (D(0), D(0)),
            "last": last,
            "updated": tuple(last[i] * (r[i] ** 5) for i in range(2)),
            "curve": tuple(b[i] * (r[i].ln() * D("24.7")).exp() for i in range(2)),
        }
        for m, pred in p_range.items():
            distance = [abs(v - u) for u in pred for v in y]
            min_loss = D(0) if max(pred[0], y[0]) <= min(pred[1], y[1]) else min(distance)
            totals[m][0] += w * min_loss
            totals[m][1] += w * max(distance)
    return {
        "mean_absolute_error": totals,
        "differences": {
            k: [totals[a][0] - totals[b][1], totals[a][1] - totals[b][0]] for k, (a, b) in PAIRS.items()
        },
    }


def read_csv(path):
    with path.open(newline="") as handle:
        return list(DictReader(handle))


def verify(source, table, results):
    rows = from_sources(source)
    csv_input = read_csv(table)
    assert len(rows) == len(csv_input) == 21
    for expected, actual in zip(rows, csv_input, strict=True):
        compare_tree(expected, actual)
    score = json.loads((results / "scores.json").read_text())
    published = read_csv(results / "predictions.csv")
    all_species = {p["species"] for p in rows}
    changes = [
        [p["species"], p["depth_cm"], p["original_19_7"], p["retabulated_19_7"]]
        for p in rows
        if p["original_19_7"] != p["retabulated_19_7"]
    ]
    compare_tree(
        {
            "species": len(all_species),
            "table_rows": len(rows),
            "planned_packets_per_census": sum(p["planned_packets"] for p in rows),
            "initial_seeds_in_planned_packets_per_census": 100 * sum(p["planned_packets"] for p in rows),
            "positive_mean_at_24_7": sum(p["observed_24_7"] > 0 for p in rows),
            "positive_species_at_24_7": len({p["species"] for p in rows if p["observed_24_7"] > 0}),
            "retabulated_early_values": changes,
        },
        score["scope"],
    )
    for version in ("primary", "later_early_table", "integer_means"):
        data = forecasts(rows, version)
        expected = {
            "equal_species": summarize(data),
            "equal_rows": summarize(data, False),
            "by_species": {s: summarize([p for p in data if p["species"] == s]) for s in all_species},
            "omit_one_species": {
                s: summarize([p for p in data if p["species"] != s])["differences"] for s in all_species
            },
        }
        compare_tree(expected, score[version])
        if version == "primary":
            for p, q in zip(data, published, strict=True):
                compare_tree(
                    {**p, **{m + "_absolute_error": abs(p[m] - p["observed"]) for m in METHODS}}, q
                )
    compare_tree(check_rounding(rows), score["rounding_bounds"])
    for rate in ("0.976", "0.984"):
        compare_tree(
            summarize(forecasts(rows, "primary", D(rate)))["differences"],
            score["dragonhead_rate_examples"][rate],
        )
    print(
        "Verified 21 matched field-table rows and 84 primary point forecasts from two source PDFs, "
        "three analysis versions, 17 species deletions per version, all rounding bounds and both coefficient examples."
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    verify(args.source, args.table, args.results)
