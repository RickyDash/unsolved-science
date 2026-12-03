"""Independent checks with Poppler, legend templates, ROC column scans and rank statistics."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from scipy import ndimage, signal

from inputs import save_json, source_files


def paper_tables(pdf):
    def page(number):
        return subprocess.check_output(
            ["pdftotext", "-layout", "-f", str(number), "-l", str(number), str(pdf), "-"],
            text=True,
        )
    tab2, tab3 = page(9), page(11)
    rows = re.findall(r"Months \(n\s*¼\s*(\d+)\)\s+n\s*¼\s*(\d+)\s+n\s*¼\s*(\d+)", tab2)
    counts = []
    for row in rows:
        total, negative, positive = map(int, row)
        if (positive, negative) not in counts:
            assert total == positive + negative
            counts.append((positive, negative))
    assert len(counts) == 3
    matched = re.findall(r"Months \(n\s*¼\s*(\d+)\)\s*AIacc\s+([\d.]+)\s+[.\d]+–[.\d]+\s+(\d+)", tab3)
    assert len(matched) == 3
    roc_tables = [(int(n), float(auc), int(cut)) for n, auc, cut in matched]
    section = tab2.split("Infants with asym-")[-1].split("Mean Activity counts")[0]
    u = list(map(int, re.findall(r"U\s*¼\s*(\d+)", section)))
    assert len(u) == 3
    return counts, roc_tables, u


def template_peaks(ink, template, cutoff):
    pattern = template - template.mean()
    mean = ndimage.uniform_filter(ink, template.shape, mode="constant")
    variance = ndimage.uniform_filter(ink ** 2, template.shape, mode="constant") - mean ** 2
    corr = signal.correlate(ink, pattern, mode="same") / np.sqrt(
        template.size * np.maximum(variance, 1e-8) * np.sum(pattern ** 2)
    )
    local = (corr >= cutoff) & (corr == ndimage.maximum_filter(corr, 7))
    return list(zip(*np.nonzero(local)))


def classify(scores, total, cutoff, err):
    high = sum(v - err >= cutoff for v in scores)
    low = sum(v + err < cutoff for v in scores)
    return [int(high), int(total - low)]


def check_scatter(chart, counts, primary):
    ink = 1 - np.asarray(Image.open(chart).convert("L"), dtype=float) / 255
    square, circle = [ink[y-6:y+7, 1257:1270] for y in (102, 68)]
    # Zero and +100 tick centers read at native scale. Use each panel's two endpoints.
    panels = [(26, 388, 147, 209.5, 53), (443, 803, 565, 209.5, 54), (855, 1217, 978, 209.5, 52.5)]
    results = {}
    for age, geo, (n_pos, n_neg) in zip(["3-5", "5-7.5", "7.5-12"], panels, counts, strict=True):
        x0, x1, axis, zero, top = geo
        crop = ink[48:295, x0:x1]
        pos = [(y+48, x+x0) for y, x in template_peaks(crop, square, 0.54)]
        assert len(pos) == n_pos
        neg = []
        for y, x in template_peaks(crop, circle, 0.69):
            if y < 3 or x < 3 or np.min(crop[y-2:y+3, x-2:x+3]) < 0.68:
                continue
            y, x = int(y)+48, int(x)+x0
            if abs(x-axis) < 24 and abs(y-zero) < 24:
                continue
            if all((xx-x)**2 + (yy-y)**2 >= 121 for yy, xx in neg):
                neg.append((y, x))
        assert len(neg) <= n_neg
        pos_values, neg_values = ([(zero-y)*100/(zero-top) for y, _ in points] for points in (pos, neg))
        by_error = {}
        for err in (1, 2):
            by_cutoff = {}
            for cut in (15, 28, 35):
                target = primary[age]["error_points"][str(err)]["cutoffs"][str(cut)]
                tp = classify(pos_values, n_pos, cut, err)
                fp = classify(neg_values, n_neg, cut, err)
                # Borderline digitization differences are allowed only if the bounds intersect.
                for other, check in [(target["true_positives"], tp), (target["false_positives"], fp)]:
                    assert max(other[0], check[0]) <= min(other[1], check[1])
                by_cutoff[str(cut)] = {"true_positives": tp, "false_positives": fp}
            by_error[str(err)] = by_cutoff
        results[age] = {"squares": len(pos), "circle_witnesses": len(neg), "cutoffs_by_error_points": by_error}
    for err, expected in [("1", [9, 9]), ("2", [8, 9])]:
        assert results["7.5-12"]["cutoffs_by_error_points"][err]["15"]["true_positives"] == expected
        assert results["7.5-12"]["cutoffs_by_error_points"][err]["28"]["true_positives"] == [7, 7]
    return results


def column_heights(image, bounds, n_pos, n_neg):
    x0, x1, y0, y1 = bounds
    levels = []
    for i in range(n_neg):
        x = round(x0 + (x1 - x0) * (i + 0.5) / n_neg)
        candidates = []
        for k in range(1, n_pos + 1):
            y = round(y0 + (y1-y0) * k / n_pos)
            if np.min(image[y-2:y+3, x]) < 125:
                candidates.append(k)
        assert len(candidates) <= 1
        levels.append(candidates[0] if candidates else 0)
    assert levels == sorted(levels)
    return levels


def allowed_counts(n, pos_max, neg_max, xfraction, yfraction, width, height):
    fits = []
    for pos in range(1, pos_max+1):
        neg = n-pos
        if not 1 <= neg <= neg_max:
            continue
        xerr = abs(xfraction-round(xfraction*neg)/neg)*width
        yerr = abs(yfraction-round(yfraction*pos)/pos)*height
        if max(xerr, yerr) <= 2:
            fits.append([pos, neg])
    return fits


def check_roc(tiff, counts, tables, u, result):
    image = np.asarray(Image.open(tiff).convert("L"))
    axes = [(120, 423, 407.5, 105.5), (493, 795, 405.5, 103.5), (862.5, 1165, 408, 106)]
    bins = [column_heights(image, axis, p, n) for axis, (p, n) in zip(axes, counts, strict=True)]
    areas = [Fraction(sum(values), p*n) for values, (p, n) in zip(bins, counts, strict=True)]
    assert [sum(values) for values in bins] == u
    assert [round(float(a), 2) for a in areas] == [row[1] for row in tables]
    p, n = counts[-1]
    old = bins[-1]
    # At any fixed false-positive count, the attainable ROC can run vertically
    # between its heights in the columns immediately to the left and right.
    lo, hi = [0] + old, old + [p]
    attainable = [(fp, tp) for fp, (a,b) in enumerate(zip(lo,hi)) for tp in range(a,b+1)]
    best, = [(fp,tp) for fp,tp in attainable
             if tp*n-fp*p == max(t*n-f*p for f,t in attainable)]
    target = result["oldest_transfer"]
    assert list(reversed(best)) == target["local_max_youden_tp_fp"]
    possibilities = [fp for fp,tp in attainable if tp == target["true_positives"]]
    assert [min(possibilities), max(possibilities)] == target["false_positive_bounds"]
    # Directly measure the early curve's vertical and the middle curve's internal corner.
    early_x = 124 + float(np.median(np.flatnonzero(image[230, 124:141] < 125)))
    mid_x = 585 + float(np.median(np.flatnonzero(image[135, 585:606] < 125)))
    mid_y = 157 + float(np.median(np.flatnonzero(image[157:171, 540] < 125)))
    elbows = [(early_x, axes[0][3]), (mid_x, mid_y)]
    compatible = []
    for i, (x, y) in enumerate(elbows):
        x0,x1,y0,y1 = axes[i]
        frac_x, frac_y = (x-x0)/(x1-x0), (y-y0)/(y1-y0)
        totals = [tables[i][0], sum(counts[i])]
        compatible.append({
            "visible_corner_false_positive_fraction": round(frac_x, 6),
            "visible_corner_true_positive_fraction": round(frac_y, 6),
            "possible_positive_negative_counts_by_total": {
                str(total): allowed_counts(total, *counts[i], frac_x, frac_y, x1-x0, y0-y1)
                for total in totals
            }
        })
    return {
        "column_heights_in_true_positives": bins, "rank_numerators": u,
        "exact_auc_using_table2_counts": [str(v) for v in areas],
        "published_auc": [t[1] for t in tables],
        "early_and_middle_roc_denominator_check": compatible,
        "oldest_max_youden_true_positives": best[1], "oldest_max_youden_false_positives": best[0],
        "oldest_28_percent_false_positive_bounds": [min(possibilities), max(possibilities)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", default="source-cache")
    parser.add_argument("--result", required=True)
    parser.add_argument("--output", default="checked.json")
    args = parser.parse_args()
    primary = json.loads(Path(args.result).read_bytes())
    spec, (pdf, tiff) = source_files(args.source_dir)
    counts, tables, u = paper_tables(pdf)
    assert [sum(c) for c in counts] == primary["table2_assessments"]
    assert [t[0] for t in tables] == primary["table3_roc_n"]
    assert [t[2] for t in tables] == primary["table3_local_cutoffs"]
    with TemporaryDirectory() as temp:
        prefix = Path(temp) / "chart"
        subprocess.run(["pdfimages", "-f", "11", "-l", "11", "-j", str(pdf), str(prefix)], check=True)
        chart, = prefix.parent.glob("*.jpg")
        assert sha256(chart.read_bytes()).hexdigest() == spec["figure3_jpeg_sha256"]
        scatter = check_scatter(chart, counts, primary["panels"])
    save_json({"poppler_table2_positive_negative": counts, "poppler_table3_n_auc_cutoff": tables,
               "scatter_template_read": scatter, "supplement": check_roc(tiff, counts, tables, u, primary)}, args.output)


if __name__ == "__main__":
    main()
