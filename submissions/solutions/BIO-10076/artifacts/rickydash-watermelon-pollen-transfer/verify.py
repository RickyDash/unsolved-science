"""Verify every field prediction with direct XLSX XML parsing and a separate array calculation."""

import argparse
import csv
import json
import posixpath
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np


MODELS = ("external", "local_pooled", "local_protocol")
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOC_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def worksheet(path):
    """Decode workbook strings, column references and dates without a spreadsheet library."""
    with ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        if wb.find(f"{{{MAIN}}}workbookPr").get("date1904") in ("1", "true"):
            raise ValueError("Expected the Excel 1900 date system")
        sheet = next(e for e in wb.findall(f".//{{{MAIN}}}sheet") if e.get("name") == "Apis")
        relid = sheet.get(f"{{{DOC_REL}}}id")
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(
            r.get("Target") for r in rels.findall(f"{{{REL}}}Relationship") if r.get("Id") == relid
        )
        target = target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
        strings = [
            "".join(e.text or "" for e in item.iter(f"{{{MAIN}}}t"))
            for item in ET.fromstring(z.read("xl/sharedStrings.xml"))
        ]
        values = []
        for row in ET.fromstring(z.read(target)).iter(f"{{{MAIN}}}row"):
            decoded = {}
            for cell in row.findall(f"{{{MAIN}}}c"):
                contents = cell.find(f"{{{MAIN}}}v")
                if contents is None or contents.text is None:
                    continue
                column = "".join(c for c in cell.get("r") if c.isalpha())
                decoded[column] = strings[int(contents.text)] if cell.get("t") == "s" else contents.text
            if decoded:
                values.append(decoded)
    header = values[0]
    records = []
    for cells in values[1:]:
        r = {header[k]: v for k, v in cells.items()}
        if not r.get("year"):
            continue
        assert r["bee.genus"] == "Apis" and r["bee.sex"] == "F"
        day = (
            (date(1899, 12, 30) + timedelta(days=int(float(r["date"])))).isoformat() if "date" in r else ""
        )
        count = float(r["stigma.pollen"]) if "stigma.pollen" in r else np.nan
        assert not np.isfinite(count) or (count >= 0 and count.is_integer())
        records.append((int(r["year"]), r["farm"], str(r["flower.id"]), r["treatment"], day, count))
    cols = [
        ("year", int),
        ("farm", "U4"),
        ("flower", "U50"),
        ("protocol", "U12"),
        ("date", "U10"),
        ("pollen", float),
    ]
    return np.array(records, dtype=cols)


def fitted(train):
    pooled = float(np.nanpercentile(train["pollen"], 50))
    medians = {
        a: float(np.nanpercentile(train["pollen"][train["protocol"] == a], 50))
        for a in ("control", "extracted")
    }
    return pooled, medians


def predict(test, fit):
    pooled, medians = fit
    return np.column_stack(
        (np.full(len(test), 21.0), np.full(len(test), pooled), [medians[a] for a in test["protocol"]])
    )


def equal_cells(test, err):
    return np.array(
        [
            np.nanmean(err[(test["year"] == yr) & (test["protocol"] == arm)], axis=0)
            for yr in (2012, 2013)
            for arm in ("control", "extracted")
        ]
    )


def compare(a, b):
    np.testing.assert_allclose(a, b, atol=1e-10, rtol=0, equal_nan=True)


def match_scores(mae, obj):
    compare(mae, [obj[m] for m in MODELS])
    compare(
        [mae[2] - mae[1], mae[2] - mae[0], mae[1] - mae[0]],
        [obj[k] for k in ("protocol_minus_pooled", "protocol_minus_external", "pooled_minus_external")],
    )


def check_calibration(fit, recorded):
    pooled, medians = fit
    compare(
        [21, pooled, medians["control"], medians["extracted"]],
        [
            recorded["external"],
            recorded["local_pooled"],
            recorded["local_protocol"]["control"],
            recorded["local_protocol"]["extracted"],
        ],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=Path("input/watermelon.data.xlsx"))
    p.add_argument("--results", type=Path, default=Path("results"))
    args = p.parse_args()
    result = json.loads((args.results / "scores.json").read_text())
    records = worksheet(args.input)
    assert len(set(zip(records["year"], records["farm"], records["flower"]))) == len(records)
    for y in (2011, 2012, 2013):
        g = records[records["year"] == y]
        s = result["field_support"][str(y)]
        compare(
            [len(g), np.isfinite(g["pollen"]).sum(), (g["date"] != "").sum()],
            [s["rows"], s["known_pollen"], s["dated"]],
        )
        assert sorted(set(g["date"]) - {""}) == s["dates"]
        assert sorted(set(g["farm"])) == s["farms"]
    train, test = records[records["year"] == 2011], records[records["year"] > 2011]
    fit = fitted(train)
    check_calibration(fit, result["frozen"])
    preds = predict(test, fit)
    with (args.results / "visits.csv").open(newline="") as f:
        visits = {(r["year"], r["farm"], r["flower"]): r for r in csv.DictReader(f)}
    assert len(visits) == len(test)
    for i, t in enumerate(test):
        v = visits[(str(t["year"]), t["farm"], t["flower"])]
        assert v["protocol"] == t["protocol"] and v["date"] == t["date"]
        compare(
            [t["pollen"], *preds[i]],
            [float(v["pollen"]) if v["pollen"] else np.nan, *[float(v[m]) for m in MODELS]],
        )

    y = test["pollen"]
    err = abs(preds - y[:, None])
    primary = result["holdout"]
    cell_values = equal_cells(test, err).reshape(2, 2, 3)
    match_scores(cell_values.mean(axis=(0, 1)), primary["equal_year_and_protocol"])
    match_scores(np.nanmean(err, axis=0), primary["flower_weighted"])
    for i, yr in enumerate((2012, 2013)):
        match_scores(cell_values[i].mean(axis=0), primary["by_year"][str(yr)])
    for i, arm in enumerate(("control", "extracted")):
        match_scores(cell_values[:, i].mean(axis=0), primary["by_protocol"][arm])
    with (args.results / "cells.csv").open(newline="") as f:
        cell_csv = list(csv.DictReader(f))
    assert len(cell_csv) == len(primary["cells"]) == 4
    for stored, line in zip(primary["cells"], cell_csv):
        yr, arm = stored["year"], stored["protocol"]
        select = (test["year"] == yr) & (test["protocol"] == arm)
        values = y[select & np.isfinite(y)]
        assert line["farm"] == stored["farm"] and int(line["year"]) == yr and line["protocol"] == arm
        for k, v in stored.items():
            if k not in ("farm", "protocol"):
                compare(float(line[k]), v)
        compare(
            [
                len(values),
                int(select.sum()) - len(values),
                np.median(values),
                np.abs(values - np.median(values)).mean(),
            ],
            [stored[k] for k in ("observed_n", "missing_n", "observed_median", "cell_median_mae")],
        )
        for j, m in enumerate(MODELS):
            threshold = preds[select, j][0]
            compare(
                [np.sum(values < threshold), np.sum(values == threshold), np.sum(values > threshold)],
                [stored[m + suffix] for suffix in ("_below", "_equal", "_above")],
            )

    for other, j in (("external", 0), ("local_pooled", 1)):
        # Evaluate both attainable extrema explicitly, even when forecasts are fractional.
        outcomes = np.column_stack(
            (np.where(np.isnan(y), 0, y), np.where(np.isnan(y), np.ceil(np.max(preds, axis=1)), y))
        )
        diff = np.abs(outcomes - preds[:, [2]]) - np.abs(outcomes - preds[:, [j]])
        limits = np.column_stack((np.min(diff, axis=1), np.max(diff, axis=1)))
        cb = equal_cells(test, limits)
        blocks = result["full_cohort_difference_bounds"][other]
        compare(cb.mean(axis=0), [blocks["lower"], blocks["upper"]])
        for pair, row in zip(("2012/control", "2012/extracted", "2013/control", "2013/extracted"), cb):
            compare(row, [blocks["by_cell"][pair][k] for k in ("lower", "upper")])

    sens = result["sensitivity"]

    def refit(part, recorded):
        fit_alt = fitted(part)
        assert int(np.isfinite(part["pollen"]).sum()) == recorded["training_n"]
        check_calibration(fit_alt, recorded["frozen"])
        scores = equal_cells(test, abs(predict(test, fit_alt) - y[:, None])).mean(axis=0)
        match_scores(scores, recorded["mae"])

    days = set(train["date"]) - {""}
    for day in sorted(days):
        refit(train[train["date"] != day], sens["omit_one_training_date"][day])
    refit(train[train["date"] != ""], sens["omit_undated_training"])
    shared = sorted(d for d in days if len(set(train["protocol"][train["date"] == d])) == 2)
    assert shared == sens["shared_training_dates"]
    refit(train[np.isin(train["date"], shared)], sens["shared_training_dates_only"])
    daily = []
    for arm in ("control", "extracted"):
        idx = (test["year"] == 2013) & (test["protocol"] == arm)
        daily.append(
            np.mean([err[idx & (test["date"] == d)].mean(axis=0) for d in set(test["date"][idx])], axis=0)
        )
    match_scores(np.mean(daily, axis=0), sens["date_balanced_2013"])
    print(
        f"Verified {len(train)} training records, {len(test)} later flowers, {np.isfinite(y).sum()} later counts, "
        f"four cell panels, both missing-outcome bounds and all {len(days)} training-date omissions."
    )


if __name__ == "__main__":
    main()
