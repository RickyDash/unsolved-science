"""Re-read the Word table with python-docx and independently solve its weighted regressions."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal as D, getcontext
import json
from pathlib import Path

from docx import Document

getcontext().prec = 45
TOL = D("1e-9")


def number_cell(text):
    value = text.strip()
    if value == "-":
        return [None, None, None]
    size = None
    if "(" in value:
        value, suffix = value.split("(")
        size = D(suffix.rstrip(")").strip())
    parts = value.split("±")
    return [D(parts[0].strip()), D(parts[1].strip()) if len(parts) > 1 else None, size]


def read_original(path):
    tables = Document(path).tables
    matches = [t for t in tables if t.rows[0].cells[0].text.strip() == "Geographic area"]
    assert len(matches) == 1
    records = {}
    region = site = ""
    for row in matches[0].rows[1:]:
        txt = [cell.text.strip() for cell in row.cells]
        if not txt[2]:
            continue
        region, site = txt[0] or region, txt[1] or site
        plc, plc_se, plc_n = number_cell(txt[3])
        canopy, canopy_se, _ = number_cell(txt[7])
        later, later_se, _ = number_cell(txt[8])
        key = (site, txt[2])
        assert key not in records
        records[key] = dict(region=region, site=site, species=txt[2], initial=canopy, later=later,
                            initial_se=canopy_se, later_se=later_se, plc=plc, plc_se=plc_se, plc_n=plc_n)
    return records


def verify_table(raw, path):
    with path.open(newline="", encoding="utf-8") as f:
        exported = list(csv.DictReader(f))
    assert len(raw) == len(exported) == len({(r["site"], r["species"]) for r in exported})
    for row in exported:
        original = raw[(row["site"], row["species"])]
        assert set(original) == set(row)
        for name, value in row.items():
            if name in ("region", "site", "species"):
                assert original[name] == value
            else:
                assert original[name] == (D(value) if value else None)


def coefficients(train, model, equal_sites):
    sizes = Counter(r["site"] for r in train)
    n = 3 if model == "canopy_plc" else 2
    matrix = [[D(0) for _ in range(n + 1)] for _ in range(n)]
    for r in train:
        features = [D(1), r["initial"], r["plc"]][:n]
        weight = D(1) / (sizes[r["site"]] if equal_sites else 1)
        for i, x in enumerate(features):
            for j, y in enumerate(features + [r["later"]]):
                matrix[i][j] += weight * x * y
    for i in range(n):
        pivot = max(range(i, n), key=lambda k: abs(matrix[k][i]))
        matrix[i], matrix[pivot] = matrix[pivot], matrix[i]
        diagonal = matrix[i][i]
        if diagonal == 0:
            raise ValueError("Singular normal equations")
        matrix[i] = [v / diagonal for v in matrix[i]]
        for j in range(n):
            if i != j:
                factor = matrix[j][i]
                matrix[j] = [a - factor * b for a, b in zip(matrix[j], matrix[i], strict=True)]
    return [r[-1] for r in matrix]


def holdout(rows, geography="site", equal_sites=True, bounded=True):
    output = []
    for unit in set(r[geography] for r in rows):
        train = [r for r in rows if r[geography] != unit]
        b = {m: coefficients(train, m, equal_sites) for m in ("canopy", "canopy_plc")}
        for row in rows:
            if row[geography] != unit:
                continue
            record = {**row, "persistence": row["initial"]}
            for m, coef in b.items():
                x = [D(1), row["initial"], row["plc"]][:len(coef)]
                p = sum(a * v for a, v in zip(coef, x, strict=True))
                record[m] = min(D(100), max(D(0), p)) if bounded else p
            output.append(record)
    return output


def mean(values):
    return sum(values, D(0)) / len(values)


def aggregate(rows, equal_sites=True):
    groups = defaultdict(list)
    for r in rows:
        groups[r["site"] if equal_sites else "all"].append(r)
    stats = {}
    for m in ("canopy", "canopy_plc", "persistence"):
        mae = mean([mean([abs(r[m]-r["later"]) for r in g]) for g in groups.values()])
        mse = mean([mean([(r[m]-r["later"])**2 for r in g]) for g in groups.values()])
        stats[m] = {"mae": mae, "rmse": mse.sqrt()}
    stats["augmented_minus_canopy_mae"] = stats["canopy_plc"]["mae"] - stats["canopy"]["mae"]
    return stats


def compare(expected, actual, key=""):
    if isinstance(expected, dict):
        assert set(actual) == set(expected), key
        for name, value in expected.items():
            compare(value, actual[name], f"{key}/{name}")
    elif isinstance(expected, list):
        assert len(actual) == len(expected), key
        for i, (left, right) in enumerate(zip(expected, actual, strict=True)):
            compare(left, right, f"{key}/{i}")
    else:
        assert abs(D(str(actual)) - expected) < TOL, (key, actual, expected)


def verify_predictions(calculated, path):
    keyed = {(r["site"], r["species"]): r for r in calculated}
    with path.open(newline="", encoding="utf-8") as f:
        exported = list(csv.DictReader(f))
    assert len(keyed) == len(exported) == len({(v["site"], v["species"]) for v in exported})
    for v in exported:
        r = keyed[(v["site"], v["species"])]
        assert r["region"] == v["region"]
        for field in ("initial", "later", "plc", "persistence", "canopy", "canopy_plc"):
            compare(r[field], v[field], f'{v["site"]}/{v["species"]}/{field}')


def verify(source, field_table, output):
    original = read_original(source)
    verify_table(original, field_table)
    raw = list(original.values())
    complete = [r for r in raw if None not in (r["initial"], r["later"], r["plc"])]
    sites, regions = {r["site"] for r in complete}, {r["region"] for r in complete}
    held_site = holdout(complete)
    held_region = holdout(complete, "region")
    verify_predictions(held_site, output / "held-site.csv")
    verify_predictions(held_region, output / "held-region.csv")
    expected = {
        "source_rows": len(raw), "source_sites": len({r["site"] for r in raw}),
        "held_site": aggregate(held_site), "held_region": aggregate(held_region),
        "by_held_site": {s: aggregate([r for r in held_site if r["site"] == s]) for s in sites},
        "by_held_region": {g: aggregate([r for r in held_region if r["region"] == g]) for g in regions},
        "omitted_site_then_refit": {s: aggregate(holdout([r for r in complete if r["site"] != s])) for s in sites},
        "equal_row_weights": aggregate(holdout(complete, equal_sites=False), equal_sites=False),
        "unbounded_predictions": aggregate(holdout(complete, bounded=False)),
        "without_northern_table_lands": aggregate(holdout([r for r in complete if r["region"] != "Northern Table Lands"])),
        "full_sample_coefficients": {m: coefficients(complete, m, True) for m in ("canopy", "canopy_plc")},
        "coverage": {}
    }
    coverage = defaultdict(list)
    for r in raw:
        if None in (r["initial"], r["later"]):
            label = "missing_crown_census"
        else:
            label = "missing_drought_plc" if r["plc"] is None else "complete"
        coverage[label].append(r)
    for label, rows in coverage.items():
        s = {r["site"] for r in rows}
        c = {"rows": len(rows), "sites": len(s), "species": len({r["species"] for r in rows})}
        if label != "missing_crown_census":
            c["site_balanced_persistence_mae"] = mean([mean([abs(r["initial"] - r["later"]) for r in rows if r["site"] == k]) for k in s])
        expected["coverage"][label] = c
    compare(expected, json.loads((output / "scores.json").read_text()))
    print(f"Verified {len(raw)} source rows, {len(complete)} complete species/site records, "
          f"{len(sites)} site folds, {len(regions)} region folds, {6 * len(complete)} predictions, "
          f"{len(sites)} omission refits, and all scores and coefficients (tolerance {TOL}).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", type=Path)
    parser.add_argument("--table", type=Path, default=Path("input/field-table.csv"))
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()
    verify(args.docx, args.table, args.results)
