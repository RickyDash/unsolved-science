"""Evaluate a published Yellowstone density breakpoint on the following field decade."""

import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
from statistics import mean, median
import warnings

import numpy as np
import openpyxl
import pymupdf


PDF = "ECY-107-e70546-s001.pdf"
FILES = {
    PDF: "4ee712195b1ec23173d10eaa220e63e37dcefca37d8762affe7d0dd687784d70",
    "extensive-1999.xlsx": "eb8bda298ffbe7bcc871f839cf779af178fe23e1f4ebc573e8c43cc2c109a343",
    "extensive-2012.xlsx": "9b9975c11fa3ca0be8b576e5f8286d5816e32a80945e748ac52fb3d861e780cd",
}
CUTOFF = 72177.0
LOG_BREAK = 4.8584
HISTORICAL_YEARS = 13
LATER_YEARS = 10


def model_shape(density):
    offset = math.log10(1 + density) - LOG_BREAK
    return -2314.0 * min(offset, 0.0) - 213340.0 * max(offset, 0.0)


def axis_calibration(ticks):
    labels = [0, 100000, 200000, 300000]
    if len(ticks) != len(labels):
        raise ValueError("The panel must have four labeled ticks per axis")
    center = mean(ticks)
    slope = sum((t - center) * (v - mean(labels)) for t, v in zip(ticks, labels)) / sum(
        (t - center) ** 2 for t in ticks
    )
    intercept = mean(labels) - slope * center
    return {
        "page_ticks": ticks,
        "values": labels,
        "slope": slope,
        "intercept": intercept,
        "largest_tick_residual_stems_ha": max(
            abs(slope * t + intercept - v) for t, v in zip(ticks, labels)
        ),
    }


def extract_field_panel(pdf):
    centers, xticks, yticks = [], [], []
    with pymupdf.open(pdf) as doc:
        for drawing in doc[4].get_drawings():
            rect = drawing["rect"]
            items = drawing["items"]
            # The first facet on page five is labeled lodgepole pine stems per hectare.
            if (
                106 <= rect.x0 <= 239
                and 89 <= rect.y0 <= 217
                and 2.8 < rect.width < 3.2
                and 2.8 < rect.height < 3.2
                and drawing["fill"] == (0, 0, 0)
                and [p[0] for p in items] == ["c"] * 4
            ):
                centers.append(((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2))
            if len(items) != 1 or items[0][0] != "l":
                continue
            if (
                106 < rect.x0 < 239
                and 216.7 < rect.y0 < 216.95
                and rect.width < 0.01
                and 1.6 < rect.height < 1.9
            ):
                xticks.append(rect.x0)
            if (
                104.35 < rect.x0 < 104.6
                and 89 < rect.y0 < 217
                and rect.height < 0.01
                and 1.6 < rect.width < 1.9
            ):
                yticks.append(rect.y0)
    if len(centers) != 14:
        raise ValueError(f"Expected 14 field observations, found {len(centers)}")
    xaxis = axis_calibration(sorted(xticks))
    yaxis = axis_calibration(sorted(yticks, reverse=True))
    plots = []
    for index, (x, y) in enumerate(sorted(centers), 1):
        initial = xaxis["slope"] * x + xaxis["intercept"]
        final = yaxis["slope"] * y + yaxis["intercept"]
        delta = final - initial
        plots.append(
            {
                "plot": f"P{index:02}",
                "x_page_pt": x,
                "y_page_pt": y,
                "age25_stems_ha": initial,
                "age35_stems_ha": final,
                "above_published_break": int(initial > CUTOFF),
                "decade_change": delta,
                "annual_change": delta / LATER_YEARS,
                "percent_change": 100 * delta / initial,
                "source_shape_13y": model_shape(initial),
                "alternate_shape_13y": model_shape(initial)
                - 2314 * max(math.log10(1 + initial) - LOG_BREAK, 0),
            }
        )
    return plots, {"x": xaxis, "y": yaxis}


def read_calibration(inputs):
    counts = {}
    for year in (1999, 2012):
        book = openpyxl.load_workbook(inputs / f"extensive-{year}.xlsx", read_only=True, data_only=True)
        try:
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore", message="Unknown extension is not supported.*", category=UserWarning
                )
                table = list(book[f"Summary {90 if year == 1999 else 72}pts {year}"].values)
        finally:
            book.close()
        assert table[0][0] == "SiteAbbrev" and table[0][3] == "PICO_dens"
        rows = [r for r in table[1:] if isinstance(r[3], (int, float))]
        counts[year] = {r[0]: (r[3], r[2]) for r in rows}
        assert len(counts[year]) == len(rows) == (90 if year == 1999 else 72)
    assert counts[2012].keys() <= counts[1999].keys()
    calibration = []
    for site, (later, gps) in sorted(counts[2012].items()):
        earlier, repeat = counts[1999][site]
        assert repeat == "y" and gps in ("y", "n")
        calibration.append(
            {
                "site": site,
                "age11_stems_ha": earlier,
                "age24_stems_ha": later,
                "new_gps": gps,
                "delta_13y": later - earlier,
                "intercept_residual": later - earlier - model_shape(earlier),
            }
        )
    return calibration


def proportional_rate(calibration):
    return sum(r["age11_stems_ha"] * r["delta_13y"] for r in calibration) / sum(
        r["age11_stems_ha"] ** 2 for r in calibration
    )


def grouping(plots, cutoff):
    high = [r for r in plots if r["age25_stems_ha"] > cutoff]
    low = [r for r in plots if r["age25_stems_ha"] <= cutoff]
    if not high or not low:
        raise ValueError("A group is empty at the chosen threshold")

    def contrast(key):
        return mean(r[key] for r in high) - mean(r[key] for r in low)

    observed = contrast("annual_change")
    predicted = contrast("source_shape_13y") / HISTORICAL_YEARS
    return {
        "cutoff": cutoff,
        "high_n": len(high),
        "low_n": len(low),
        "min_high_baseline": min(r["age25_stems_ha"] for r in high),
        "max_low_baseline": max(r["age25_stems_ha"] for r in low),
        "high_annual_mean": mean(r["annual_change"] for r in high),
        "low_annual_mean": mean(r["annual_change"] for r in low),
        "contrast_annual": observed,
        "published_shape_contrast_annual": predicted,
        "shape_minus_observed_annual": predicted - observed,
        "zero_abs_error_annual": abs(observed),
        "shape_abs_error_annual": abs(predicted - observed),
        "if_upper_is_slope_change_contrast_annual": contrast("alternate_shape_13y") / HISTORICAL_YEARS,
        "proportional_model_contrast_annual": contrast("proportional_annual_forecast"),
        "high_pct": mean(r["percent_change"] for r in high),
        "low_pct": mean(r["percent_change"] for r in low),
        "difference_pct_points": contrast("percent_change"),
        "high_lost": sum(r["decade_change"] < 0 for r in high),
        "low_lost": sum(r["decade_change"] < 0 for r in low),
    }


def reading_bounds(plots, axes, radius):
    xerr = radius * abs(axes["x"]["slope"])
    yerr = radius * abs(axes["y"]["slope"])
    high, low = [], []
    high_shape, low_shape = [], []
    for p in plots:
        x, y = p["age25_stems_ha"], p["age35_stems_ha"]
        if x - xerr <= CUTOFF <= x + xerr:
            raise ValueError("The reading tolerance crosses the primary cutoff")
        pair = (max(0, y - yerr) - (x + xerr), (y + yerr) - max(0, x - xerr))
        (high if x > CUTOFF else low).append(pair)
        shape_pair = (model_shape(x + xerr), model_shape(max(0, x - xerr)))
        (high_shape if x > CUTOFF else low_shape).append(shape_pair)
    return {
        "radius_page_points": radius,
        "initial_stems_ha_tolerance": xerr,
        "final_stems_ha_tolerance": yerr,
        "min_annual_contrast": (mean(h[0] for h in high) - mean(l[1] for l in low)) / LATER_YEARS,
        "max_annual_contrast": (mean(h[1] for h in high) - mean(l[0] for l in low)) / LATER_YEARS,
        "min_source_shape_contrast_annual": (
            mean(h[0] for h in high_shape) - mean(l[1] for l in low_shape)
        )
        / HISTORICAL_YEARS,
        "max_source_shape_contrast_annual": (
            mean(h[1] for h in high_shape) - mean(l[0] for l in low_shape)
        )
        / HISTORICAL_YEARS,
        "high_n_unambiguous": len(high),
        "low_n_unambiguous": len(low),
        "high_lost_count_range": [sum(b < 0 for _, b in high), sum(a < 0 for a, _ in high)],
        "low_lost_count_range": [sum(b < 0 for _, b in low), sum(a < 0 for a, _ in low)],
    }


def intercept_envelope(calibration, omissions, plots):
    total = sum(r["intercept_residual"] for r in calibration)
    residuals = [r["intercept_residual"] for r in omissions]
    count = len(calibration) - 3
    intercepts = sorted((total - sum(omit)) / count for omit in itertools.combinations(residuals, 3))
    result = {
        "omission_sets": len(intercepts),
        "min_intercept": intercepts[0],
        "max_intercept": intercepts[-1],
    }
    for key, scale in (("nominal_10y", LATER_YEARS / HISTORICAL_YEARS), ("unscaled_13y", 1.0)):
        targets = [r["decade_change"] / scale - r["source_shape_13y"] for r in plots]
        # Mean absolute loss is convex in the intercept and minimized at a median.
        median_target = median(targets)
        best = min(intercepts, key=lambda a: abs(a - median_target))

        def mae(a):
            return scale * mean(abs(a - v) for v in targets)

        result[key] = {"min_mae": mae(best), "max_mae": max(mae(intercepts[0]), mae(intercepts[-1]))}
    return result


def historical_refit_audit(calibration):
    """Check the printed coefficient precision under the source's fixed left/right partition."""
    indices = np.array(list(itertools.combinations(range(len(calibration)), 3)))
    x = np.log10(1 + np.array([r["age11_stems_ha"] for r in calibration]))
    y = np.array([r["delta_13y"] for r in calibration])
    moments = np.column_stack((np.ones(len(x)), x, y, x * x, x * y))

    def lines(mask):
        grouped = moments * mask[:, None]
        n, sx, sy, sxx, sxy = (grouped.sum(axis=0) - grouped[indices].sum(axis=1)).T
        slope = (n * sxy - sx * sy) / (n * sxx - sx * sx)
        return (sy - slope * sx) / n, slope

    lower_intercept, left = lines(x <= LOG_BREAK)
    upper_intercept, right = lines(x > LOG_BREAK)
    knot = (upper_intercept - lower_intercept) / (left - right)
    audit = {"omission_sets": len(indices)}
    for name, upper in (("upper_as_slope", right), ("upper_as_slope_change", right - left)):
        matches = (
            (abs(left + 2314) <= 0.5) & (abs(upper + 213340) <= 0.5) & (abs(knot - LOG_BREAK) <= 0.00005)
        )
        audit[name + "_matches_at_printed_precision"] = int(matches.sum())
    return audit


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(inputs, output):
    for filename, digest in FILES.items():
        if hashlib.sha256((inputs / filename).read_bytes()).hexdigest() != digest:
            raise ValueError("Input digest mismatch: " + filename)
    plots, axes = extract_field_panel(inputs / PDF)
    calibration = read_calibration(inputs)
    trusted = [r for r in calibration if r["new_gps"] == "n"]
    flagged = [r for r in calibration if r["new_gps"] == "y"]
    assert len(trusted) == 64 and len(flagged) == 8
    proportional = proportional_rate(trusted)
    for p in plots:
        p["proportional_annual_forecast"] = proportional * p["age25_stems_ha"] / HISTORICAL_YEARS
    primary = grouping(plots, CUTOFF)
    leave_one_out = [
        {"omitted": p["plot"], **grouping([r for r in plots if r is not p], CUTOFF)} for p in plots
    ]
    thresholds = [grouping(plots, c) for c in (10**4.7715 - 1, CUTOFF, 10**4.9453 - 1)]
    historical_jackknife = [proportional_rate([q for q in trusted if r is not q]) for r in trusted]
    audit = {
        "plots": len(plots),
        "axes": axes,
        "mean_initial": mean(p["age25_stems_ha"] for p in plots),
        "mean_final": mean(p["age35_stems_ha"] for p in plots),
        "range_final": [min(p["age35_stems_ha"] for p in plots), max(p["age35_stems_ha"] for p in plots)],
        "printed_mean_initial": 58605,
        "printed_mean_final": 39029,
        "printed_range_final": [1333, 207933],
    }
    result = {
        "audit": audit,
        "primary": primary,
        "omitting_one_plot_annual_contrast_range": [
            min(r["contrast_annual"] for r in leave_one_out),
            max(r["contrast_annual"] for r in leave_one_out),
        ],
        "graphical_bounds": [reading_bounds(plots, axes, r) for r in (0.25, 1.5)],
        "historical": {
            "refit_audit": historical_refit_audit(calibration),
            "earlier_sites": 90,
            "shared_site_names": 72,
            "no_new_gps_sites": 64,
            "new_gps_sites": 8,
            "proportional_13y_fraction_64": proportional,
            "proportional_13y_fraction_72": proportional_rate(calibration),
            "proportional_13y_fraction_drop_one_range": [
                min(historical_jackknife),
                max(historical_jackknife),
            ],
            "any_three_omitted": intercept_envelope(calibration, calibration, plots),
            "three_of_eight_new_gps_omitted": intercept_envelope(calibration, flagged, plots),
        },
        "individual_decade_mae": {
            "persistence": mean(abs(p["decade_change"]) for p in plots),
            "smooth_proportional": mean(
                abs(LATER_YEARS * p["proportional_annual_forecast"] - p["decade_change"]) for p in plots
            ),
        },
    }
    output.mkdir(parents=True, exist_ok=True)
    for filename, table in [
        ("pairs.csv", plots),
        ("training.csv", calibration),
        ("omit_one.csv", leave_one_out),
        ("thresholds.csv", thresholds),
    ]:
        write_csv(output / filename, table)
    (output / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    analyze(args.inputs, args.output)
