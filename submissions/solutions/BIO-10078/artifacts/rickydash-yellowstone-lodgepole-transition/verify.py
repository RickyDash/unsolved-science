"""Verify the paired figure measurements and forecasts through Poppler SVG and original Excel XML."""

import argparse
import csv
import itertools
import json
import math
import posixpath
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][-+]?\d+)?"
SVG = "{http://www.w3.org/2000/svg}"
XLS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def csv_rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def near(actual, expected, tolerance=1e-6):
    if not np.allclose(actual, expected, atol=tolerance, rtol=1e-10):
        raise AssertionError(f"Expected {expected}, obtained {actual}")


def extract_svg(pdf):
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "panel.svg"
        subprocess.run(["pdftocairo", "-svg", "-f", "5", "-l", "5", str(pdf), str(svg)], check=True)
        root = ET.parse(svg)
    horizontal, vertical, points = [], [], []
    for elem in root.iter(SVG + "path"):
        transform = elem.get("transform", "")
        if not transform.startswith("matrix("):
            continue
        a, b, c, d, e, f = map(float, re.findall(NUMBER, transform))
        path = elem.attrib["d"]
        numbers = list(map(float, re.findall(NUMBER, path)))
        coords = [(a * x + c * y + e, b * x + d * y + f) for x, y in zip(numbers[::2], numbers[1::2])]
        xx, yy = zip(*coords)
        left, right, top, bottom = min(xx), max(xx), min(yy), max(yy)
        width, height = right - left, bottom - top
        if path.count("C") == 4 and elem.get("fill") == "rgb(0%, 0%, 0%)":
            if 106 < left < 239 and 89 < top < 216 and 2.8 < width < 3.2 and 2.8 < height < 3.2:
                points.append(((right + left) / 2, (top + bottom) / 2))
        elif path.count("L") == 1 and len(coords) == 2:
            if 216.7 < top < 216.95 and 106 < left < 239 and width < 0.02 and 1.6 < height < 1.9:
                horizontal.append((left + right) / 2)
            if 104.35 < left < 104.6 and 89 < top < 217 and height < 0.02 and 1.6 < width < 1.9:
                vertical.append((top + bottom) / 2)
    assert len(horizontal) == len(vertical) == 4 and len(points) == 14
    values = np.arange(4) * 100000

    def coeff(ticks):
        return np.linalg.lstsq(np.column_stack((ticks, np.ones(4))), values, rcond=None)[0]

    sx, ix = coeff(sorted(horizontal))
    sy, iy = coeff(sorted(vertical, reverse=True))
    return np.array([[sx * x + ix, sy * y + iy] for x, y in sorted(points)])


def spreadsheet(path, title):
    with zipfile.ZipFile(path) as book:
        sheets = ET.fromstring(book.read("xl/workbook.xml")).find(XLS + "sheets")
        rid = next(s.get(REL + "id") for s in sheets if s.get("name") == title)
        target = next(
            r.get("Target")
            for r in ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
            if r.get("Id") == rid
        )
        sheet_path = target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
        text_items = ["".join(i.itertext()) for i in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        values = {}
        for row in ET.fromstring(book.read(sheet_path)).iter(XLS + "row"):
            columns = {}
            for cell in row.iter(XLS + "c"):
                col = re.match(r"[A-Z]+", cell.get("r"))[0]
                v = cell.findtext(XLS + "v")
                if v is not None and col in ("A", "C", "D"):
                    columns[col] = text_items[int(v)] if cell.get("t") == "s" else float(v)
            if isinstance(columns.get("D"), float):
                assert columns["A"] not in values
                values[columns["A"]] = (columns["D"], columns["C"])
        return values


def groups(obs, rate, cutoff):
    x, y = obs.T
    delta = y - x
    high = x > cutoff

    def diff(v):
        return float(v[high].mean() - v[~high].mean())

    z = np.log10(1 + x) - 4.8584
    shape = np.where(z < 0, -2314 * z, -213340 * z)
    forecast = diff(shape) / 13
    return {
        "high_n": high.sum(),
        "low_n": (~high).sum(),
        "min_high_baseline": x[high].min(),
        "max_low_baseline": x[~high].max(),
        "high_annual_mean": delta[high].mean() / 10,
        "low_annual_mean": delta[~high].mean() / 10,
        "contrast_annual": diff(delta) / 10,
        "published_shape_contrast_annual": forecast,
        "if_upper_is_slope_change_contrast_annual": diff(np.where(z < 0, -2314 * z, -(213340 + 2314) * z))
        / 13,
        "shape_minus_observed_annual": forecast - diff(delta) / 10,
        "zero_abs_error_annual": abs(diff(delta)) / 10,
        "shape_abs_error_annual": abs(forecast - diff(delta) / 10),
        "proportional_model_contrast_annual": rate * diff(x) / 13,
        "high_pct": 100 * (delta[high] / x[high]).mean(),
        "low_pct": 100 * (delta[~high] / x[~high]).mean(),
        "difference_pct_points": 100 * diff(delta / x),
        "high_lost": (delta[high] < 0).sum(),
        "low_lost": (delta[~high] < 0).sum(),
    }


def check_metrics(stored, independent):
    for key, value in independent.items():
        near(float(stored[key]), value)


def verify_envelopes(train_x, train_y, flags, obs, historical):
    # Evaluate every admissible forecast directly, including both endpoints of the MAE range.
    z = np.log10(1 + train_x) - 4.8584
    ref = train_y - train_x - np.where(z > 0, -213340 * z, -2314 * z)
    x, y = obs.T
    target_z = np.log10(1 + x) - 4.8584
    part = np.where(target_z > 0, -213340 * target_z, -2314 * target_z)
    for group, eligible in [
        ("any_three_omitted", np.arange(len(train_x))),
        ("three_of_eight_new_gps_omitted", np.flatnonzero(flags)),
    ]:
        limits = historical[group]
        omissions = list(itertools.combinations(eligible, 3))
        assert len(omissions) == limits["omission_sets"]
        intercepts, scaled, unscaled = [], [], []
        matched_slopes = 0
        matched_changes = 0
        for part_indices in itertools.batched(omissions, 512):
            triples = np.asarray(part_indices)
            retained = np.ones((len(triples), len(ref)), dtype=bool)
            retained[np.arange(len(triples))[:, None], triples] = False
            if group == "any_three_omitted":
                # Fit independent OLS lines using centered moments for each candidate subset.
                log_d = np.log10(1 + train_x)
                delta = train_y - train_x

                def side(mask):
                    accepted = retained & mask
                    n = accepted.sum(axis=1)
                    xm = (accepted * log_d).sum(axis=1) / n
                    ym = (accepted * delta).sum(axis=1) / n
                    centered = (log_d[None, :] - xm[:, None]) * accepted
                    beta = (centered * (delta[None, :] - ym[:, None])).sum(axis=1) / (centered**2).sum(
                        axis=1
                    )
                    return ym - beta * xm, beta

                c_l, b_l = side(log_d <= 4.8584)
                c_r, b_r = side(log_d > 4.8584)
                m = (abs(b_l + 2314) <= 0.5) & (abs((c_r - c_l) / (b_l - b_r) - 4.8584) <= 0.00005)
                matched_slopes += np.sum(m & (abs(b_r + 213340) <= 0.5))
                matched_changes += np.sum(m & (abs(b_r - b_l + 213340) <= 0.5))
            a = np.array([ref[mask].mean() for mask in retained])
            intercepts.extend(a)
            predictions = a[:, None] + part
            scaled.extend(np.mean(abs(predictions * (10 / 13) - (y - x)), axis=1))
            unscaled.extend(np.mean(abs(predictions - (y - x)), axis=1))
        if group == "any_three_omitted":
            refit = historical["refit_audit"]
            assert refit["upper_as_slope_matches_at_printed_precision"] == matched_slopes
            assert refit["upper_as_slope_change_matches_at_printed_precision"] == matched_changes
        near([min(intercepts), max(intercepts)], [limits["min_intercept"], limits["max_intercept"]])
        for key, values in [("nominal_10y", scaled), ("unscaled_13y", unscaled)]:
            near([min(values), max(values)], [limits[key]["min_mae"], limits[key]["max_mae"]])


def verify(inputs, results):
    stats = json.loads((results / "results.json").read_text())
    plots = csv_rows(results / "pairs.csv")
    obs = np.array([[float(p["age25_stems_ha"]), float(p["age35_stems_ha"])] for p in plots])
    recovered = extract_svg(inputs / "ECY-107-e70546-s001.pdf")
    coord_error = np.abs(obs - recovered).max()
    near(recovered, obs, tolerance=45)
    np.testing.assert_allclose(obs.mean(axis=0), [58605, 39029], atol=75, rtol=0)
    np.testing.assert_allclose([obs[:, 1].min(), obs[:, 1].max()], [1333, 207933], atol=75, rtol=0)
    a = spreadsheet(inputs / "extensive-1999.xlsx", "Summary 90pts 1999")
    b = spreadsheet(inputs / "extensive-2012.xlsx", "Summary 72pts 2012")
    train = csv_rows(results / "training.csv")
    sites = sorted(b)
    assert len(a) == 90 and len(b) == 72 and [r["site"] for r in train] == sites
    earlier = np.array([a[s][0] for s in sites])
    later = np.array([b[s][0] for s in sites])
    flags = np.array([b[s][1] == "y" for s in sites])
    for row, site in zip(train, sites):
        near([float(row["age11_stems_ha"]), float(row["age24_stems_ha"])], [a[site][0], b[site][0]])
        assert row["new_gps"] == b[site][1] and a[site][1] == "y"

    def fit(mask):
        return float(np.linalg.lstsq(earlier[mask, None], (later - earlier)[mask], rcond=None)[0][0])

    rate = fit(~flags)
    near(rate, stats["historical"]["proportional_13y_fraction_64"])
    near(fit(np.ones(len(flags), bool)), stats["historical"]["proportional_13y_fraction_72"])
    rates = [fit((np.arange(len(flags)) != i) & ~flags) for i in np.flatnonzero(~flags)]
    near([min(rates), max(rates)], stats["historical"]["proportional_13y_fraction_drop_one_range"])
    check_metrics(stats["primary"], groups(obs, rate, 72177))
    for row in csv_rows(results / "thresholds.csv"):
        check_metrics(row, groups(obs, rate, float(row["cutoff"])))
    for i, row in enumerate(csv_rows(results / "omit_one.csv")):
        assert row["omitted"] == plots[i]["plot"]
        check_metrics(row, groups(np.delete(obs, i, 0), rate, 72177))
    x, y = obs.T
    near(np.abs(y - x).mean(), stats["individual_decade_mae"]["persistence"])
    near(np.abs(x + rate * x * 10 / 13 - y).mean(), stats["individual_decade_mae"]["smooth_proportional"])
    for row in stats["graphical_bounds"]:
        ex = row["initial_stems_ha_tolerance"]
        ey = row["final_stems_ha_tolerance"]
        hi = x > 72177
        assert np.all((x - ex > 72177) == hi) and np.all((x + ex > 72177) == hi)
        lower = np.maximum(y - ey, 0) - (x + ex)
        upper = y + ey - np.maximum(x - ex, 0)
        near(
            [(lower[hi].mean() - upper[~hi].mean()) / 10, (upper[hi].mean() - lower[~hi].mean()) / 10],
            [row["min_annual_contrast"], row["max_annual_contrast"]],
        )

        def shape(values):
            z = np.log10(1 + values) - 4.8584
            return np.where(z > 0, -213340 * z, -2314 * z)

        sh_low = shape(x + ex)
        sh_high = shape(np.maximum(x - ex, 0))
        near(
            [
                (sh_low[hi].mean() - sh_high[~hi].mean()) / 13,
                (sh_high[hi].mean() - sh_low[~hi].mean()) / 13,
            ],
            [row["min_source_shape_contrast_annual"], row["max_source_shape_contrast_annual"]],
        )
        for name, mask in [("high", hi), ("low", ~hi)]:
            near([(upper[mask] < 0).sum(), (lower[mask] < 0).sum()], row[name + "_lost_count_range"])
    verify_envelopes(earlier, later, flags, obs, stats["historical"])
    print(
        f"Verified 14 figure pairs. Independent Poppler coordinates differ by at most {coord_error:.2f} stems/ha. "
        "Recovered the 90 and 72 earlier field rows, group scores, deletion and measurement bounds, "
        "and forecast errors across 59,640 possible training exclusions."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    verify(args.inputs, args.results)
