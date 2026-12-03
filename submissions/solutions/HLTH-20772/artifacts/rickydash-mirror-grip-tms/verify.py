"""Independent pixel, count and statistical checks of the Windmill analysis."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
from io import BytesIO
from itertools import combinations_with_replacement, product
import json
from math import comb, isclose, lcm
from pathlib import Path
import re
from shutil import which
import subprocess
from urllib.error import URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
NAMES = ("contralateral", "bilateral", "ipsilateral")


def obtain(path, urls, hashes):
    if path:
        data = path.read_bytes()
    else:
        last = None
        for url in urls:
            try:
                with urlopen(
                    Request(url, headers={"User-Agent": "IndependentGripCheck/1.0"}),
                    timeout=40,
                ) as f:
                    data = f.read()
                break
            except (URLError, TimeoutError) as exc:
                last = exc
        else:
            raise RuntimeError("Could not read a versioned source") from last
    assert sha256(data).hexdigest() in hashes, "Source digest mismatch"
    return data


def source_rows(article):
    tree = ET.fromstring(article)

    def after(table_id, heading):
        rows = tree.findall(f".//table-wrap[@id='{table_id}']//tr")
        for i, row in enumerate(rows):
            fields = ["".join(c.itertext()).strip() for c in row]
            if fields and fields[0] == heading:
                return [
                    ["".join(c.itertext()).strip() for c in r]
                    for r in rows[i + 1 : i + 4]
                ]
        raise ValueError("Missing CST rows")

    sites = after("Tab1", "CST wiring")
    moments = after("Tab3", "CST wiring pattern")
    records = []
    for name, counts, values in zip(NAMES, sites, moments):
        assert counts[0].lower() == values[0].lower() == name
        n_l, n_m, n = (int(re.match(r"\d+", counts[i])[0]) for i in (2, 3, 5))
        mean, sd = map(F, re.findall(r"\d+\.\d+", values[1]))
        assert n_l + n_m == n
        records.append((n_l, n_m, n, mean, sd))
    return records


def component_boxes(points):
    """Use eight-neighbour flood fill on the original dark pixels."""
    boxes = []
    remaining = set(points)
    while remaining:
        queue = [remaining.pop()]
        pixels = []
        while queue:
            x, y = queue.pop()
            pixels.append((x, y))
            for xx in (x - 1, x, x + 1):
                for yy in (y - 1, y, y + 1):
                    if (xx, yy) in remaining:
                        remaining.remove((xx, yy))
                        queue.append((xx, yy))
        xs, ys = zip(*pixels)
        boxes.append((min(xs), max(xs), min(ys), max(ys)))
    return sorted(boxes, key=lambda box: box[2])


def pixel_evidence(docx, image_hash):
    with ZipFile(BytesIO(docx)) as z:
        img = z.read("word/media/image1.tiff")
    assert sha256(img).hexdigest() == image_hash
    binary = which("magick") or which("convert")
    if not binary:
        raise RuntimeError("ImageMagick is required for the independent TIFF read")
    decoded = subprocess.run(
        [binary, "tiff:-", "-alpha", "off", "-depth", "8", "rgb:-"],
        input=img,
        stdout=subprocess.PIPE,
        check=True,
    ).stdout
    width, height = 1439, 2078
    assert len(decoded) == 3 * width * height

    def dark(x, y, limit):
        i = (y * width + x) * 3
        r, g, b = decoded[i : i + 3]
        return 299 * r + 587 * g + 114 * b < 1000 * limit - 500

    levels = [F(i, 4) for i in range(4, -1, -1)]
    tick_centers = []
    for approx in (349, 441, 534, 626, 718):
        rows = [
            y
            for y in range(approx - 13, approx + 14)
            if any(dark(x, y, 130) for x in range(123, 166))
        ]
        tick_centers.append(F(min(rows) + max(rows), 2))
    xbar = sum(levels) / 5
    ybar = sum(tick_centers) / 5
    slope = sum((x - xbar) * (y - ybar) for x, y in zip(levels, tick_centers)) / sum(
        (x - xbar) ** 2 for x in levels
    )
    intercept = ybar - slope * xbar
    columns = []
    widths = []
    for xmin, xmax in ((248, 290), (397, 446), (548, 598)):
        ink = [
            (x, y)
            for x in range(xmin, xmax)
            for y in range(300, 788)
            if dark(x, y, 185)
        ]
        boxes = component_boxes(ink)
        widths.append(max(box[1] for box in boxes) - min(box[0] for box in boxes) + 1)
        columns.append([(box[2], box[3]) for box in boxes])
    geometry = {
        "tick_label_center_rows": [float(v) for v in tick_centers],
        "row_at_zero": float(intercept),
        "pixels_per_unit": float(-slope),
        "max_tick_center_residual_pixels": float(
            max(abs(y - intercept - slope * x) for x, y in zip(levels, tick_centers))
        ),
        "column_widths_pixels": widths,
        "ink_components_per_column": list(map(len, columns)),
    }
    return columns, intercept, -slope, geometry


def blocks(column, intercept, scale, cap, guard):
    result = []
    for first, last in column:
        lower = (intercept - last - guard) / scale
        upper = (intercept - first + guard) / scale
        # Count how many blocks of at most cap rows are needed to cover each component.
        required = len(range(first, last + 1, cap)) if cap else 1
        result.append((lower, upper, required))
    return result


def distances(a, b, t):
    lo = 0 if a <= t <= b else min((a - t) ** 2, (b - t) ** 2)
    return F(lo), max((a - t) ** 2, (b - t) ** 2)


def rounded_moments(intervals, record):
    """Enumerate multisets of additional marks using exact rational inequalities."""
    _, _, n, mean, sd = record
    low, high, minimum = map(list, zip(*intervals))
    margin = F(1, 200)
    inequalities = []

    def upper_bound(weights, bound):
        spare = bound - sum(w * m for w, m in zip(weights, minimum))
        factor = lcm(spare.denominator, *(w.denominator for w in weights))
        inequalities.append(([int(w * factor) for w in weights], int(spare * factor)))

    upper_bound(low, n * (mean + margin))
    upper_bound([-v for v in high], -n * (mean - margin))
    for pivot in (F(i, 8) for i in range(-2, 11)):
        minimum_sq, maximum_sq = zip(
            *(distances(a, b, pivot) for a, b in zip(low, high))
        )
        ml, mh = distances(mean - margin, mean + margin, pivot)
        upper_bound(minimum_sq, n * (sd + margin) ** 2 + n * mh)
        upper_bound([-v for v in maximum_sq], -((n - 1) * (sd - margin) ** 2 + n * ml))

    cutoff = F(3, 10)
    lower, upper, retained = n, 0, 0
    slots = n - sum(minimum)
    for extras in combinations_with_replacement(range(len(intervals)), slots):
        if any(
            sum(weights[i] for i in extras) > bound for weights, bound in inequalities
        ):
            continue
        retained += 1
        vector = [m + extras.count(i) for i, m in enumerate(minimum)]
        lower = min(lower, sum(m for m, v in zip(vector, low) if v > cutoff))
        upper = max(upper, sum(m for m, v in zip(vector, high) if v >= cutoff))
    assert retained > 0
    return [lower, upper], retained


def lower_binomial(k, n):
    if k == 0:
        return 0.0
    lo, hi = 0.0, 1.0
    for _ in range(60):
        p = (lo + hi) / 2
        tail = sum(comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k, n + 1))
        if tail < 0.025:
            lo = p
        else:
            hi = p
    return (lo + hi) / 2


def range_of(values):
    a = list(values)
    return [min(a), max(a)]


def joint_tables(pooled, records, intervals=False):
    """Enumerate the site labels directly before calculating any performance measures."""
    choices = []
    for (lower, upper), (leuven, melbourne, *_) in zip(pooled, records):
        pairs = []
        for total_high in range(lower, upper + 1):
            for melbourne_high in range(melbourne + 1):
                site_high = total_high - melbourne_high
                if 0 <= site_high <= leuven:
                    pairs.append((total_high, site_high))
        choices.append(pairs)
    grids = [set(), set()]
    for a, b, c in product(*choices):
        grids[0].add((a[0], b[0], c[0]))
        grids[1].add((a[1], b[1], c[1]))

    out = {}
    for name, grid, idx in zip(("all_sites", "leuven"), grids, (2, 0)):
        neg = records[0][idx]
        pos = records[1][idx] + records[2][idx]
        n = pos + neg
        rates = [(b + c, neg - a) for a, b, c in grid]
        tp = range_of(p for p, _ in rates)
        tn = range_of(q for _, q in rates)
        correct = range_of(p + q for p, q in rates)
        info = {
            "participants": n,
            "reference_positive": pos,
            "reference_negative": neg,
            "screen_positive_by_tms_group": {
                g: range_of(v[i] for v in grid) for i, g in enumerate(NAMES)
            },
            "true_positives": tp,
            "true_negatives": tn,
            "false_negatives": range_of(pos - v for v in tp),
            "sensitivity": range_of(v / pos for v in tp),
            "specificity": range_of(v / neg for v in tn),
            "balanced_accuracy": range_of((p / pos + q / neg) / 2 for p, q in rates),
            "correct": correct,
            "accuracy": range_of(v / n for v in correct),
            "always_positive_correct": pos,
            "always_positive_accuracy": pos / n,
            "gain_in_correct_vs_always_positive": range_of(v - pos for v in correct),
        }
        if intervals:
            info["sensitivity_binomial_95_envelope"] = [
                lower_binomial(tp[0], pos),
                1 - lower_binomial(pos - tp[1], pos),
            ]
            info["specificity_binomial_95_envelope"] = [
                lower_binomial(tn[0], neg),
                1 - lower_binomial(neg - tn[1], neg),
            ]
        out[name] = info
    return out


def check(actual, expected, path="result"):
    if isinstance(expected, dict):
        assert set(actual) == set(expected), path
        return sum(check(actual[k], v, path + "/" + k) for k, v in expected.items())
    if isinstance(expected, list):
        assert len(actual) == len(expected), path
        return sum(check(a, b, path) for a, b in zip(actual, expected))
    if isinstance(expected, float):
        assert isclose(actual, expected, rel_tol=0, abs_tol=1e-10), path
    else:
        assert actual == expected, path
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--supplement", type=Path)
    ap.add_argument("--article", type=Path, help="Pinned Europe PMC or PMC article XML")
    ap.add_argument("--result", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    src = json.loads((HERE / "sources.json").read_text())
    doc = src["supplement"]
    art = src["tables"]
    raw = obtain(args.supplement, [doc["publisher_url"], doc["url"]], {doc["sha256"]})
    xml = obtain(
        args.article,
        [art["alternate_url"], art["url"]],
        {art["alternate_sha256"], art["sha256"]},
    )
    records = source_rows(xml)
    groups = {
        k: dict(
            leuven=r[0], melbourne=r[1], total=r[2], mean=float(r[3]), sd=float(r[4])
        )
        for k, r in zip(NAMES, records)
    }
    columns, intercept, scale, geom = pixel_evidence(raw, doc["member_sha256"])
    cases = {}
    for key, cut, cap, guard in [
        ("primary", "0.30", 12, 2),
        ("cutoff_0_28", "0.28", 12, 2),
        ("cutoff_0_32", "0.32", 12, 2),
        ("larger_glyph_and_guard", "0.30", 14, 6),
        ("one_per_separate_component", "0.30", None, 2),
    ]:
        pooled = []
        for col, record in zip(columns, records):
            bs = blocks(col, intercept, scale, cap, guard)
            above = sum(m for a, b, m in bs if a > F(cut))
            below = sum(m for a, b, m in bs if b < F(cut))
            pooled.append([above, record[2] - below])
        cases[key] = {
            "cutoff": float(cut),
            "max_single_marker_rows": cap,
            "axis_guard_pixels": guard,
            **joint_tables(pooled, records, key == "primary"),
        }
    moment = [
        rounded_moments(blocks(col, intercept, scale, 12, 2), record)
        for col, record in zip(columns, records)
    ]
    result = {
        "geometry": geom,
        "group_denominators_and_reported_moments": groups,
        "screening_results": cases,
        "all_plotted_with_moment_constraints": {
            "integer_allocations_passing_necessary_checks": {
                name: r[1] for name, r in zip(NAMES, moment)
            },
            **joint_tables([r[0] for r in moment], records),
        },
    }
    number = check(result, json.loads(args.result.read_text()))
    output = {
        "aggregate_fields_checked": number,
        "maximum_allowed_absolute_discrepancy": 1e-10,
        "approach": "ImageMagick TIFF decode, 8-connected marker components, exact rational tick calibration and moment inequalities, explicit site allocations, exact-binomial tail inversion.",
        "figure_sha256": doc["member_sha256"],
    }
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
