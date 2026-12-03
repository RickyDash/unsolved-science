"""Apply the three published wrist cutoffs to each age window in Figure 3."""
import argparse
from fractions import Fraction
from hashlib import sha256
from io import BytesIO

import numpy as np
from PIL import Image
from pypdf import PdfReader
from scipy import ndimage

from inputs import save_json, source_files


# Pixel coordinates are in the two original image objects, before display scaling.
# Figure 3's separate plotting areas and vertical axes, from the left.
PANELS = [(26, 388, 147), (443, 803, 565), (855, 1217, 978)]
AGES = ["3-5", "5-7.5", "7.5-12"]
COUNTS = [(8, 28), (5, 12), (10, 19)]  # HAI-asymmetrical, HAI-symmetrical, Table 2
CUTOFFS = [15, 28, 35]


def calibrate(chart, left, right, axis):
    rows = np.arange(205, 214)
    widths = (chart[rows, left:right] < 155).sum(axis=1)
    zero = float(np.mean(rows[widths >= widths.max() * 0.99]))
    values, measured = [0], [zero]
    for value, rough in [(100, 53), (50, 132), (-50, 288)]:
        rows = np.arange(rough - 4, rough + 5)
        dark = (chart[rows, axis - 8:axis - 2] < 155).sum(axis=1)
        measured.append(float(np.median(rows[dark == dark.max()])))
        values.append(value)
    slope, intercept = np.polyfit(values, measured, 1)
    residual = float(np.max(np.abs(np.polyval([slope, intercept], values) - measured)))
    assert slope < 0 and residual < 0.8
    return float(slope), float(intercept), residual


def point_values(chart, panel, total_positive):
    left, right, axis = panel
    slope, intercept, residual = calibrate(chart, left, right, axis)
    crop = chart[48:295, left:right]
    dark = crop < 155
    holes = ndimage.binary_fill_holes(dark) & ~dark
    labels, _ = ndimage.label(holes)
    positive = []
    for label, (ys, xs) in enumerate(ndimage.find_objects(labels), start=1):
        width, height = xs.stop - xs.start, ys.stop - ys.start
        if 6 <= width <= 9 and 3 <= height <= 10 and np.sum(labels[ys, xs] == label) >= 17:
            cy = 48 + (ys.start + ys.stop - 1) / 2
            # On the horizontal axis the lower part of one white interior is covered.
            # Allow the range from the visible hole to a full symbol's center.
            extra = max(0, 7 - height) / 2
            positive.append(((cy - intercept) / slope, extra / abs(slope)))
    assert len(positive) == total_positive, "Compare the hollow markers with Table 2"

    radius = ndimage.distance_transform_edt(crop < 140)
    maxima = (radius == ndimage.maximum_filter(radius, size=7)) & (radius >= 4.0)
    labels, _ = ndimage.label(maxima, structure=np.ones((3, 3), dtype=bool))
    witnesses = []
    for ys, xs in ndimage.find_objects(labels):
        y = 48 + (ys.start + ys.stop - 1) / 2
        x = left + (xs.start + xs.stop - 1) / 2
        # Exclude the crowded axis crossing. A retained disk has a dark core of
        # radius four and must be farther than one symbol diameter from its peers.
        if abs(x - axis) < 24 and abs(y - intercept) < 24:
            continue
        if all(np.hypot(x - px, y - py) >= 11 for px, py in witnesses):
            witnesses.append((x, y))
    negative = [((y - intercept) / slope, 0.0) for _, y in witnesses]
    return positive, negative, {
        "vertical_zero_pixels": round(intercept, 4),
        "pixels_per_index_point": round(abs(slope), 5),
        "max_tick_residual_pixels": round(residual, 4),
    }


def bound(values, total, error, low, high=float("inf")):
    """Count values in [low, high). An unseen mark may fall on either side."""
    inside = outside = 0
    for value, extra in values:
        lower, upper = value - error - extra, value + error + extra
        inside += lower >= low and upper < high
        outside += upper < low or lower >= high
    return [int(inside), int(total - outside)]


def bounds_for_panel(pos, neg, counts, error):
    np_, nn = counts
    by_cutoff = {}
    for cutoff in CUTOFFS:
        tp = bound(pos, np_, error, cutoff)
        fp = bound(neg, nn, error, cutoff)
        by_cutoff[str(cutoff)] = {
            "true_positives": tp, "false_positives": fp,
            "sensitivity": [round(t / np_, 6) for t in tp],
            "specificity": [round(1 - f / nn, 6) for f in reversed(fp)],
        }
    differences = {}
    for low, high in [(15, 28), (28, 35), (15, 35)]:
        differences[f"{low}_to_{high}"] = {
            "true_positives_lost": bound(pos, np_, error, low, high),
            "false_positives_avoided": bound(neg, nn, error, low, high),
        }
    return {"cutoffs": by_cutoff, "raising_cutoff": differences}


def fitted_grid(a, rough, samples, vertical):
    centers = []
    for center in rough:
        indices = np.arange(center - 3, center + 4)
        strip = a[samples, :][:, indices] if vertical else a[indices, :][:, samples].T
        ink = (strip < 232).sum(axis=0)
        centers.append(float(np.mean(indices[ink >= 0.98 * ink.max()])))
    step, start = np.polyfit(np.arange(len(centers)) / 5, centers, 1)
    assert np.max(np.abs(np.array(centers) - (start + step * np.arange(len(centers)) / 5))) < 1
    return float(start), float(step)


def roc_from_horizontal_lines(path, positives, negatives):
    a = np.array(Image.open(path).convert("L"))
    assert a.shape == (491, 1217)
    left, width = fitted_grid(a, [863, 923, 983, 1043, 1105], np.arange(246, 396), True)
    bottom, height = fitted_grid(a, [408, 348, 287, 227, 166], np.arange(905, 1140), False)
    assert width > 0 and height < 0
    steps = []
    for tp in range(1, positives):
        row = round(bottom + height * tp / positives)
        x0, x1 = int(left) - 2, round(left + width) + 3
        dark = np.any(a[row - 2:row + 3, x0:x1] < 145, axis=0)
        endpoints = np.flatnonzero(np.diff(np.r_[0, dark.astype(int), 0]))
        for begin, end in endpoints.reshape(-1, 2):
            if end - begin < 8:
                continue
            bounds = (np.array([begin, end - 1]) + x0 - left) / width * negatives
            assert np.max(np.abs(bounds - bounds.round())) * width / negatives < 2.2
            lower, upper = (int(v) for v in bounds.round())
            steps.append((lower, upper, tp))
    assert steps[0][0] == 0 and steps[-1][1] == negatives
    assert all(b == c and p < q for (_, b, p), (c, _, q) in zip(steps, steps[1:]))
    heights = {x: tp for low, high, tp in steps for x in range(low, high)}
    assert set(heights) == set(range(negatives))
    points = set()
    for fp in range(negatives + 1):
        lo = heights.get(fp - 1, 0)
        hi = heights.get(fp, positives)
        points.update((fp, tp) for tp in range(lo, hi + 1))
    auc = Fraction(sum(heights.values()), positives * negatives)
    youden = {(fp, tp): Fraction(tp, positives) - Fraction(fp, negatives) for fp, tp in points}
    best, = [p for p, value in youden.items() if value == max(youden.values())]
    return {
        "horizontal_runs_fp_from_to_tp": [list(s) for s in steps],
        "auc_fraction": str(auc), "auc": round(float(auc), 6),
        "max_youden_fp_tp": list(best),
    }, points


def oldest_transfer(panel, roc, points):
    measured = panel["error_points"]["1"]["cutoffs"]["28"]["true_positives"]
    np_, nn = COUNTS[-1]
    fp_local, tp_local = roc["max_youden_fp_tp"]
    possibilities = sorted((fp, tp) for fp, tp in points if measured[0] <= tp <= measured[1])
    assert possibilities and measured[0] == measured[1]
    fp = [p[0] for p in possibilities]
    def balanced_accuracy(false, true):
        return (Fraction(true, np_) + 1 - Fraction(false, nn)) / 2
    b_local = balanced_accuracy(fp_local, tp_local)
    b_transfer = sorted(balanced_accuracy(f, t) for f, t in possibilities)
    return {
        "cutoff_percent": 28, "true_positives": measured[0], "false_positive_bounds": [min(fp), max(fp)],
        "local_max_youden_tp_fp": [tp_local, fp_local],
        "true_positives_lost": tp_local - measured[0],
        "sensitivity_loss_percentage_points": round(100 * (tp_local - measured[0]) / np_, 6),
        "false_positives_avoided_bounds": [fp_local - max(fp), fp_local - min(fp)],
        "specificity_gain_percentage_points": [round(100 * k / nn, 6) for k in (fp_local - max(fp), fp_local - min(fp))],
        "local_balanced_accuracy": round(float(b_local), 6),
        "transferred_balanced_accuracy": [round(float(v), 6) for v in (b_transfer[0], b_transfer[-1])],
        "balanced_accuracy_loss_percentage_points": [round(100 * float(b_local - v), 6) for v in (b_transfer[-1], b_transfer[0])],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", default="source-cache")
    parser.add_argument("--output", default="replay.json")
    args = parser.parse_args()
    spec, (pdf, tiff) = source_files(args.source_dir)
    page = PdfReader(pdf).pages[spec["figure3_pdf_page"] - 1]
    data = page["/Resources"]["/XObject"][spec["figure3_object"]].get_object().get_data()
    assert sha256(data).hexdigest() == spec["figure3_jpeg_sha256"]
    chart = np.array(Image.open(BytesIO(data)).convert("L"))
    assert chart.shape == (315, 1525)
    panels = {}
    for age, panel, counts in zip(AGES, PANELS, COUNTS, strict=True):
        pos, neg, scale = point_values(chart, panel, counts[0])
        assert len(neg) <= counts[1]
        panels[age] = {
            "hai_positive": counts[0], "hai_negative": counts[1],
            "squares_resolved": len(pos), "separated_filled_markers_used": len(neg),
            "calibration": scale,
            "error_points": {str(e): bounds_for_panel(pos, neg, counts, e) for e in [1, 2]},
        }
    roc, points = roc_from_horizontal_lines(tiff, *COUNTS[-1])
    results = {
        "table2_assessments": [sum(c) for c in COUNTS], "table3_roc_n": [35, 15, 29],
        "table3_roc_auc": [0.96, 0.93, 0.88], "table3_local_cutoffs": [28, 35, 15],
        "unique_infants": 50, "minimum_infants_in_both_youngest_and_oldest": sum(COUNTS[0]) + sum(COUNTS[-1]) - 50,
        "panels": panels, "oldest_supplement_roc": roc, "oldest_transfer": oldest_transfer(panels[AGES[-1]], roc, points),
    }
    assert round(roc["auc"], 2) == results["table3_roc_auc"][-1]
    save_json(results, args.output)


if __name__ == "__main__":
    main()
