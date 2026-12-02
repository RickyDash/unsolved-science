"""Independently read visible PDF marks with Poppler and recompute the forecasts with NumPy."""

import argparse
import csv
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pdfplumber
from PIL import Image
from scipy.ndimage import find_objects, label
from scipy.optimize import linear_sum_assignment

FIGURES = {
    60: ("Phillips", "Phillips"),
    63: ("Indiantown", "Indiantown"),
    65: ("Indiantown", "Phillips"),
    67: ("Phillips", "Indiantown"),
}
SCALE = 4


def axis(words, year, pixels):
    special = [w for w in words if w["text"].isdigit()]
    x = lambda w: (w["x0"] + w["x1"]) / 2
    y = lambda w: (w["top"] + w["bottom"]) / 2
    roi = (290, 345) if year == 2012 else (570, 640)
    far = [w for w in special if w["text"] == "70" and roi[0] <= y(w) <= roi[1]]
    assert len(far) == 1
    xlabels = [
        w for w in special if abs(y(w) - y(far[0])) < 1.0 and int(w["text"]) <= 70
    ]
    assert sorted(int(w["text"]) for w in xlabels) == list(range(0, 71, 10))
    slope, x0 = np.polyfit(
        [int(w["text"]) for w in xlabels], [x(w) for w in xlabels], 1
    )
    ylabels = [
        w
        for w in special
        if int(w["text"]) % 100 == 0
        and x0 - 35 < x(w) < x0 - 4
        and y(far[0]) - 270 < y(w) < y(far[0]) - 4
    ]
    assert sorted(int(w["text"]) for w in ylabels) == (
        list(range(0, 801, 100)) if year == 2012 else list(range(0, 1201, 200))
    )
    y_slope, guessed_zero = np.polyfit(
        [int(w["text"]) for w in ylabels], [y(w) for w in ylabels], 1
    )
    low = int((guessed_zero - 3) * SCALE)
    band = pixels[
        low : int((guessed_zero + 3) * SCALE),
        int((x0 + 4) * SCALE) : int((x(far[0]) - 4) * SCALE),
    ]
    counts = np.sum(band.max(axis=2) < 235, axis=1)
    assert counts.max() > 0.9 * band.shape[1]
    zero = (low + np.mean(np.where(counts >= 0.99 * counts.max())[0]) + 0.5) / SCALE
    return x0, slope, zero, y_slope


def survey_from_pdf(doc):
    # Each pipe has three survey fields with either one or two flooding fields.
    pipes = {}
    for page in doc.pages[109:113]:
        for line in page.extract_text_lines():
            if "Tube" not in line["text"]:
                continue
            chars = sorted(
                (c for c in line["chars"] if c["text"].strip()), key=lambda c: c["x0"]
            )
            cells = []
            edge = -100
            for char in chars:
                if char["x0"] - edge > 9:
                    cells.append("")
                cells[-1] += char["text"]
                edge = char["x1"]
            index, desc, height, *flood = cells
            row = int(index)
            site = "Indiantown" if "Indiantown" in desc else "Phillips"
            side = "Left" if "Left" in desc else "Right"
            pipe = desc.split("Tube")[1]
            assert int(pipe[:-1]) == row and len(flood) == (
                1 if row in (-1, 0, 3, 5) else 2
            )
            a = float(flood[0]) if row > 0 else None
            b = float(flood[-1]) if row not in (3, 5) else None
            pipes[(site, row, side, pipe[-1])] = (float(height), a, b)
    assert len(pipes) == 96
    return pipes


def color_centres(pixels, box):
    left, top, right, bottom = [int(v * SCALE) for v in box]
    region = pixels[top:bottom, left:right].astype(np.int16)
    saturated = region.max(axis=2) - region.min(axis=2) > 27
    blobs = find_objects(label(saturated, structure=np.ones((3, 3)))[0])
    boxes = [
        [x.start, y.start, x.stop, y.stop]
        for y, x in blobs
        if (x.stop - x.start) * (y.stop - y.start) >= 5
    ]
    # Printed black trend curves can split an otherwise contiguous colored mark.
    # Join fragments only when their combined extent still fits one marker.
    combined = True
    while combined:
        combined = False
        for i, a in enumerate(boxes):
            for j in range(i + 1, len(boxes)):
                b = boxes[j]
                united = [
                    min(a[0], b[0]),
                    min(a[1], b[1]),
                    max(a[2], b[2]),
                    max(a[3], b[3]),
                ]
                if united[2] - united[0] <= 34 and united[3] - united[1] <= 34:
                    boxes[i] = united
                    del boxes[j]
                    combined = True
                    break
            if combined:
                break
    return np.array(
        [
            [(left + (x + xx) / 2) / SCALE, (top + (y + yy) / 2) / SCALE]
            for x, y, xx, yy in boxes
            if 22 <= xx - x <= 34 and 22 <= yy - y <= 34
        ]
    )


def read_harvests(pdf, input_dir):
    fields = {}
    regression_checks = []
    with pdfplumber.open(pdf) as doc, tempfile.TemporaryDirectory() as scratch:
        pipes = survey_from_pdf(doc)
        with (input_dir / "survey.csv").open() as f:
            for item in csv.DictReader(f):
                key = (item["site"], int(item["row"]), item["organ"], item["position"])
                observed = tuple(
                    float(item[n]) if item[n] else None
                    for n in ["z_reported_m", "flood_2012_pct", "flood_2013_pct"]
                )
                assert pipes[key] == observed
        render_directory = Path(scratch) / "render" / "pages"
        render_directory.mkdir(parents=True)
        for page_num, (site, origin) in FIGURES.items():
            prefix = Path(scratch) / str(page_num)
            subprocess.run(
                [
                    "pdftoppm",
                    "-r",
                    str(72 * SCALE),
                    "-f",
                    str(page_num),
                    "-l",
                    str(page_num),
                    "-png",
                    "-singlefile",
                    str(pdf.resolve()),
                    str(prefix),
                ],
                check=True,
                cwd=render_directory,
            )
            with Image.open(prefix.with_suffix(".png")) as rendered:
                pixels = np.array(rendered.convert("RGB"))
            page = doc.pages[page_num - 1]
            words = page.extract_words()
            for year in (2012, 2013):
                x0, xs, y0, ys = axis(words, year, pixels)
                ymax = 800 if year == 2012 else 1200
                marks = color_centres(
                    pixels, (x0 - 6, y0 + ys * ymax - 2, x0 + xs * 70 + 6, y0 + 1)
                )
                survey = []
                for row in range(-1, 7):
                    block = [
                        (k[2], *v) for k, v in pipes.items() if k[:2] == (site, row)
                    ]
                    flood = {v[2 if year == 2012 else 3] for v in block}
                    assert len(flood) == 1
                    value = flood.pop()
                    if value is not None:
                        elevations = [
                            np.mean([v[1] for v in block if v[0] == s])
                            for s in ("Left", "Right")
                        ]
                        survey.append((row, value, *elevations))
                rows = np.array(survey)
                expected_x = x0 + xs * rows[:, 1]
                # Figure 18a has one explicitly clipped point.
                visible = [
                    i
                    for i, r in enumerate(rows)
                    if not (page_num == 67 and year == 2012 and r[0] == 3)
                ]
                delta = np.abs(expected_x[visible, None] - marks[None, :, 0])
                ix, im = linear_sum_assignment(delta)
                assert len(ix) == len(visible) and delta[ix, im].max() < 1.0
                mass = np.full(6, np.nan)
                mass[np.array(visible)[ix]] = (marks[im, 1] - y0) / ys
                region = page.crop((70, y0 + ys * ymax - 6, 525, y0 + 1)).extract_text()
                txt = region.replace("−", "-").replace(" ", "")
                found = re.search(r"y=([+-]?[\d.]+)x2([+-][\d.]+)x([+-][\d.]+)", txt)
                rsq = re.search(r"R[²2]=([\d.]+)", txt)
                assert found and rsq, (page_num, year, region)
                printed = list(map(float, found.groups()))
                if len(visible) < 6:
                    # A polynomial least-squares fit with an intercept preserves the response sum.
                    inferred = np.polyval(printed, rows[:, 1]).sum() - np.nansum(mass)
                    mass[np.isnan(mass)] = inferred
                fitted = np.polyval(np.polyfit(rows[:, 1], mass, 2), rows[:, 1])
                r2 = 1 - sum((mass - fitted) ** 2) / sum((mass - mass.mean()) ** 2)
                assert abs(r2 - float(rsq[1])) < 0.006
                regression_checks.append(abs(r2 - float(rsq[1])))
                for (row, flood, left, right), y in zip(rows, mass):
                    fields[(site, origin, year, int(row))] = (
                        float(y),
                        float(left),
                        float(right),
                    )
    return fields, max(regression_checks)


def hydro_check(input_dir):
    record = json.loads((input_dir / "noaa-monthly.json").read_text())["data"]
    valid = [
        r for r in record if r.get("MSL") and r.get("highest") and r["inferred"] == "0"
    ]
    t = np.array([int(r["year"]) + (int(r["month"]) - 0.5) / 12 for r in valid])
    msl = np.array([float(r["MSL"]) for r in valid])
    highs = np.array([float(r["highest"]) for r in valid])
    detrended = highs - np.polyval(np.polyfit(t - t.mean(), msl, 1), t - t.mean())
    return {
        "months": len(t),
        "first": str(valid[0]["year"]) + "-" + str(valid[0]["month"]),
        "last": str(valid[-1]["year"]) + "-" + str(valid[-1]["month"]),
        "median_max_relative_to_monthly_msl_trend_m": float(np.median(detrended)),
        "by_year_mean_msl_navd88_m": {
            str(y): float(np.mean(msl[(t >= y) & (t < y + 1)])) for y in [2012, 2013]
        },
    }


def verify(pdf, input_dir, results):
    source, r2_check = read_harvests(pdf, input_dir)
    visible_diffs = []
    with (input_dir / "row-means.csv").open() as f:
        for obs in csv.DictReader(f):
            key = (obs["site"], obs["origin"], int(obs["year"]), int(obs["row"]))
            y, left, right = source[key]
            assert (
                abs(left - float(obs["z_left_m"])) < 0.000001
                and abs(right - float(obs["z_right_m"])) < 0.000001
            )
            diff = abs(y - float(obs["mass_g_m2"]))
            if obs["off_scale"] == "1":
                recovered, off_diff = y, diff
            else:
                visible_diffs.append(diff)
    assert len(visible_diffs) == 47 and max(visible_diffs) < 3 and off_diff < 10
    with (results / "forecasts.csv").open() as f:
        forecasts = {
            (r["case"], r["site"], r["origin"], int(r["row"]), r["model"]): float(
                r["forecast_g_m2"]
            )
            for r in csv.DictReader(f)
        }
    scores = json.loads((results / "scores.json").read_text())
    datum = json.loads((input_dir / "noaa-datums.json").read_text())
    levels = {r["name"]: r["value"] for r in datum["datums"]}
    assert (levels["MHW"], levels["MSL"], levels["NAVD88"]) == (1.973, 1.396, 1.502)
    model = json.loads((input_dir / "model.json").read_text())
    assert (
        model["Wachapreague_total_MMMHW_m"],
        model["lower_m_MSL"],
        model["upper_allowance_m"],
    ) == (1.05, -0.1, 0.1)
    hydrology = hydro_check(input_dir)
    profile_diffs = []
    score_diffs = []
    peak_checks = 0
    for case in scores:
        for upper, name in [
            (1.15, "monthly_max"),
            (0.595 if case == "half_mean_range" else 0.577, "mean_high"),
            (0, "year_one_mean"),
        ]:
            errors = []
            shared_errors = []
            new_errors = []
            for site, origin in FIGURES.values():
                yy, xx = {}, {}
                for year in (2012, 2013):
                    keys = sorted(k for k in source if k[:3] == (site, origin, year))
                    if case == "omit_off_scale" and (site, origin, year) == (
                        "Phillips",
                        "Indiantown",
                        2012,
                    ):
                        keys = [k for k in keys if k[3] != 3]
                    arr = np.array([source[k] for k in keys])
                    yy[year] = arr[:, 0]
                    elevation = arr[:, 1:3].mean(1)
                    if case == "left_organ":
                        elevation = arr[:, 1]
                    if case == "right_organ":
                        elevation = arr[:, 2]
                    if case == "annual_gauge_msl":
                        elevation = (
                            elevation
                            - hydrology["by_year_mean_msl_navd88_m"][str(year)]
                        )
                    elif case != "caption_msl":
                        elevation = elevation + 0.106
                    xx[year] = (
                        np.ones(len(arr))
                        if upper == 0
                        else np.clip(
                            1
                            - ((elevation - (upper - 0.1) / 2) / ((upper + 0.1) / 2))
                            ** 2,
                            0,
                            None,
                        )
                    )
                    if upper > 0:
                        records = [
                            r
                            for r in scores[case]["peak_rows"]
                            if (r["site"], r["origin"], r["year"], r["model"])
                            == (site, origin, year, name)
                        ]
                        assert len(records) == 1
                        chosen = [
                            k[3]
                            for k, q in zip(keys, xx[year])
                            if np.isclose(q, max(xx[year]), rtol=0, atol=1e-12)
                        ]
                        assert chosen == sorted(records[0]["predicted_rows"])
                        assert (
                            keys[int(np.argmax(yy[year]))][3]
                            in records[0]["observed_rows"]
                        )
                        peak_checks += 1
                b = np.linalg.lstsq(xx[2012][:, None], yy[2012], rcond=None)[0][0]
                pred = xx[2013] * max(0, b)
                observed = np.array(
                    [forecasts[case, site, origin, k[3], name] for k in keys]
                )
                profile_diffs.extend(np.abs(pred - observed).tolist())
                e = pred - yy[2013]
                errors.extend(e.tolist())
                shared_errors.extend(v for k, v in zip(keys, e) if k[3] > 0)
                new_errors.extend(v for k, v in zip(keys, e) if k[3] <= 0)
                group = scores[case]["group_scores"][f"{site} organ, {origin} origin"][
                    name
                ]
                score_diffs.append(abs(np.sqrt(np.mean(e * e)) - group["rmse"]))
            for stratum, subset in [
                ("all", errors),
                ("shared_heights", shared_errors),
                ("new_heights", new_errors),
            ]:
                e = np.array(subset)
                pooled = scores[case]["scores"][name][stratum]
                assert pooled["n"] == len(e)
                score_diffs.extend(
                    [
                        abs(np.sqrt(np.mean(e * e)) - pooled["rmse"]),
                        abs(np.mean(abs(e)) - pooled["mae"]),
                    ]
                )
    assert (
        len(forecasts) == len(profile_diffs) == 504
        and max(profile_diffs) < 10
        and max(score_diffs) < 5
    )
    return {
        "compared_survey_tuples": 96,
        "compared_harvest_means": 48,
        "visible_marks": 47,
        "maximum_visible_raster_vector_difference_g_m2": max(visible_diffs),
        "off_scale_from_printed_regression_and_raster_g_m2": recovered,
        "off_scale_absolute_difference_g_m2": off_diff,
        "max_abs_r2_difference_eight_panels": r2_check,
        "peak_decisions_checked": peak_checks,
        "held_out_forecasts_checked": len(profile_diffs),
        "max_forecast_difference_g_m2": max(profile_diffs),
        "max_score_difference_g_m2": max(score_diffs),
        "independent_NOAA_monthly_check": hydrology,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("input", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    out = verify(args.pdf, args.input, args.results)
    (args.results / "independent.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps(out, indent=2))
