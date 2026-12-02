"""Read the graphic independently and enumerate the paired margins a different way."""
import argparse
import hashlib
import itertools
import json
import math
import subprocess
import tempfile
from fractions import Fraction
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image


def bar_labels(path):
    # In Figure 6 the two categorical panels occupy the upper part of the image.
    with Image.open(path) as image:
        rgb = np.asarray(image.convert("RGB"))
    top = rgb[:round(0.46 * len(rgb))].astype(np.int16)
    palette = [(1, 99, 148), (124, 83, 150), (239, 86, 117), (255, 166, 0)]
    masks = np.stack([np.max(np.abs(top - np.asarray(color, dtype=np.int16)), axis=2) < 43
                      for color in palette])
    blue_columns = masks[0].sum(axis=0) > top.shape[0] * 0.22
    bars = []
    for colored, run in itertools.groupby(enumerate(blue_columns), key=lambda pair: pair[1]):
        indices = [index for index, _ in run]
        if not colored or len(indices) < top.shape[1] * 0.02:
            continue
        margin = len(indices) // 8
        interior = masks[:, :, indices[0] + margin:indices[-1] + 1 - margin]
        heights = (interior.mean(axis=2) > 0.5).sum(axis=1)
        raw_percent = 100 * heights / heights.sum()
        recovered = (5 * np.rint(raw_percent / 5)).astype(int)
        if max(abs(recovered - raw_percent)) >= 1:
            raise ValueError("Segment heights disagree with a five-point chart label")
        bars.append(recovered.tolist())
    assert len(bars) == 8
    return bars


def by_margins(labels):
    """Try every legal video total, peg total and joint total, not rounded cell ranges."""
    standard, wider = [], []
    for n in range(1, 38):
        for v in range(1, n + 1):
            for k in range(n + 1):
                for joint in range(max(0, v + k - n), min(v, k) + 1):
                    cells = (v - joint, k - joint, joint, n - v - k + joint)
                    worst = max(abs(200 * c - 2 * n * q) for c, q in zip(cells, labels))
                    if worst <= 10 * n:
                        wider.append((n, v, k, joint))
                        if worst <= 5 * n:
                            standard.append((n, v, k, joint))
    return standard, wider


def choose(n, k):
    return math.comb(n, k) if 0 <= k <= n else 0


@cache
def exact_interval(k, n):
    def invert_tail(first, target):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            p = (lo + hi) / 2
            tail = sum(choose(n, i) * p ** i * (1 - p) ** (n - i)
                       for i in range(first, n + 1))
            if tail < target:
                lo = p
            else:
                hi = p
        return (lo + hi) / 2
    lower = 0 if k == 0 else invert_tail(k, 0.025)
    upper = 1 if k == n else invert_tail(k + 1, 0.975)
    return lower, upper


def check_extent(values, actual):
    assert math.isclose(min(values), actual[0], abs_tol=1e-8)
    assert math.isclose(max(values), actual[1], abs_tol=1e-8)


def validate_bar(labels, bar):
    assert labels == bar["labels_percent"]
    standard, wider = by_margins(labels)
    fixed = [row for row in standard if row[0] == 37]
    clinical = 6 if bar["hand"] == "dominant" else 4
    for key, rows in (("any_n_up_to_37", standard), ("any_n_wider_5pp", wider),
                      ("n37_reported_peg_count", [r for r in fixed if r[2] == clinical])):
        expected = bar[key]
        assert len(rows) == expected["table_count"]
        assert sorted({r[0] for r in rows}) == expected["possible_n"]
        if rows:
            check_extent([j / v for _, v, _, j in rows], expected["overlap_fraction"])
        else:
            assert expected["overlap_fraction"] is None

    data = bar["n37"]
    assert len(fixed) == data["table_count"]
    check_extent([v for _, v, _, _ in fixed], data["video_positive_people"])
    check_extent([k for _, _, k, _ in fixed], data["peg_positive_people"])
    check_extent([j for _, _, _, j in fixed], data["both_people"])
    check_extent([j / v for _, v, _, j in fixed], data["overlap_fraction"])
    check_extent([j / k for _, _, k, j in fixed], data["video_among_peg_positive"])
    check_extent([j / v - (k - j) / (n - v) for n, v, k, j in fixed], data["peg_risk_difference"])
    probabilities, confidence = [], []
    for n, v, k, j in fixed:
        numer = sum(choose(k, h) * choose(n - k, v - h) for h in range(j, min(v, k) + 1))
        probabilities.append(Fraction(numer, choose(n, v)))
        confidence.extend(exact_interval(j, v))
    check_extent(probabilities, data["positive_association_fisher_p"])
    check_extent(confidence, data["exact_95_union"])

    # Check the continuous-ratio endpoints by visiting all feasible simplex vertices.
    bounds = [(Fraction(2 * q - 5, 2), Fraction(2 * q + 5, 2)) for q in labels]
    at_vertices = []
    for free in range(4):
        for ends in itertools.product((0, 1), repeat=3):
            vertex = [None] * 4
            for i, which in zip((i for i in range(4) if i != free), ends):
                vertex[i] = bounds[i][which]
            vertex[free] = 100 - sum(x for x in vertex if x is not None)
            if bounds[free][0] <= vertex[free] <= bounds[free][1]:
                at_vertices.append(vertex[2] / (vertex[2] + vertex[0]))
    check_extent(at_vertices, bar["continuous_2_5pp_overlap"])
    return {(n, k) for n, _, k, _ in standard}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    figure = args.source_dir / "ACN3-10-2394-g006.jpg"
    pdf = args.source_dir / "PMC10723247.1.pdf"
    assert hashlib.sha256(figure.read_bytes()).hexdigest() == "c87d7098a9f5a93c5408542d8b8ea349737caf8c4fcd21c0d632f231b1df802c"
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == "bdc623b265377fe42890cb4ed048f5e849bff7d44129836c8136c1d5d1ba8e6d"
    from_figure = bar_labels(figure)
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "figure"
        subprocess.run(["pdfimages", "-f", "10", "-l", "10", "-j", str(pdf), str(prefix)], check=True)
        image, = Path(tmp).glob("*.jpg")
        assert bar_labels(image) == from_figure

    result = json.loads(args.result.read_text())
    assert result["completers"] == 37 and result["rounding_half_width_pp"] == 2.5
    margin_sets = {"dominant": [], "nondominant": []}
    for labels, bar in zip(from_figure, result["categorical_bars"], strict=True):
        margin_sets[bar["hand"]].append(validate_bar(labels, bar))
    common = {h: set.intersection(*sets) for h, sets in margin_sets.items()}
    for hand, values in common.items():
        assert sorted(values) == [tuple(pair) for pair in result["common_n_and_peg_positives_by_hand"][hand]]
    both = {n for n, k in common["dominant"] if k == 6} & {n for n, k in common["nondominant"] if k == 4}
    assert sorted(both) == result["common_n_with_6_dominant_and_4_nondominant"]
    print("Verified all 32 labels from both image resolutions, all eight table families, "
          "overlap and association bounds, exact intervals and common clinical margins.")


if __name__ == "__main__":
    main()
