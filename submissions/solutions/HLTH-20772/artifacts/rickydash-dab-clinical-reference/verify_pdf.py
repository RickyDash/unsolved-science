"""Reconstruct separate error certificates from the publisher's PDF rendition of Figure 3."""
import argparse
from decimal import Decimal
from hashlib import file_digest
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageFilter
from scipy.spatial import cKDTree

from source_files import verify_sources


def pdf_image(cache):
    with TemporaryDirectory() as folder:
        prefix = str(Path(folder) / "figure")
        subprocess.run(["pdfimages", "-f", "15", "-l", "15", "-j", str(cache / "publisher.pdf"), prefix],
                       capture_output=True, check=True)
        for name in Path(folder).glob("*.jpg"):
            with Image.open(name) as image:
                if image.size == (709, 763):
                    with name.open("rb") as stream:
                        assert file_digest(stream, "sha256").hexdigest() == "94a59133a97aa155961227ad0cc139a7ae421cf2f28ca5b65247f9551cdd57e8"
                    return np.array(image.convert("RGB"), dtype=np.int16)
    raise RuntimeError("Published figure missing")


def ink_sets(rgb):
    # Derive each palette from the center of the corresponding legend symbol in this PDF.
    groups = []
    radii = []
    for row in (74, 110, 147):
        color = np.median(rgb[row - 2:row + 3, 140:145], axis=(0, 1))
        solid = np.max(abs(rgb - color), axis=2) < 15
        legend = np.argwhere(solid[row - 14:row + 15, 126:160])
        middle = (legend.max(axis=0) + legend.min(axis=0)) / 2
        radii.append(float(np.linalg.norm(legend - middle, axis=1).max()))
        # Color must persist throughout a small interior patch.
        solid = np.asarray(Image.fromarray(solid.astype("uint8") * 255).filter(ImageFilter.MinFilter(3))) > 0
        y, x = np.nonzero(solid)
        ok = (x > 97) & (x < 700) & (y > 8) & (y < 684) & ((x > 301) | (y > 173))
        groups.append(np.column_stack((x[ok], y[ok])))
    assert max(radii) <= 11.5
    return groups, radii


def value_range(pixel, ends, values):
    v0, v1 = values
    curves, slopes = [], []
    for left, right in product(*ends):
        a = (v1 - v0) / (right - left)
        curves.append(v0 + a * (pixel - left))
        slopes.append(abs(a))
    return np.min(curves, axis=0), np.max(curves, axis=0), max(slopes)


def error_range(p, r):
    # Locate outer tick centers anywhere within their full printed pixel bands.
    xmin, xmax, mx = value_range(p[:, 0], [(169, 171), (675, 677)], [40, 100])
    ymin, ymax, my = value_range(p[:, 1], [(33, 36), (626, 628)], [100, 20])
    pad = r * np.hypot(mx, my) + .25
    lower, upper = xmin - ymax - pad, xmax - ymin + pad
    low_abs = np.maximum.reduce([np.zeros(len(p)), lower, -upper])
    high_abs = np.maximum(abs(lower), abs(upper))
    return low_abs, high_abs


def certify(points, radius, priority):
    if len(points) == 0:
        return 0, 0., 0.
    tree = cKDTree(points)
    x, y = points.T
    best = [0, 0., 0.]
    orders = [-priority, priority]
    orders.extend(ax * x + ay * y for ax, ay in product((-3, -2, -1, 0, 1, 2, 3), repeat=2) if ax or ay)
    for key in orders:
        used = np.zeros(len(points), dtype=bool)
        rows = []
        for z in np.argsort(key, kind="stable"):
            if not used[z]:
                rows.append(z)
                used[tree.query_ball_point(points[z], 2 * radius)] = True
        for i, j in combinations(rows, 2):
            dx, dy = map(int, points[i] - points[j])
            assert dx * dx + dy * dy > (2 * radius) ** 2
        weights = priority[rows]
        scores = len(rows), weights.sum(), weights @ weights
        best = [max(a, b) for a, b in zip(best, scores)]
    return best


def pdf_certificates(groups, radius):
    n = 54
    numer, squares = 0., 0.
    bad, good = {5: 0, 10: 0}, {5: 0, 10: 0}
    for p in groups:
        lower, upper = error_range(p, radius)
        _, a, b = certify(p, radius, lower)
        numer += a
        squares += b
        for t in (5, 10):
            outside = lower > t
            inside = upper <= t
            bad[t] += certify(p[outside], radius, lower[outside])[0]
            good[t] += certify(p[inside], radius, upper[inside])[0]
    return {"radius_pixels": radius, "outside_count_bounds": {str(t): [bad[t], n - good[t]] for t in bad},
            "mae_lower_units": float(np.floor(1000 * numer / n) / 1000),
            "rmse_lower_units": float(np.floor(1000 * np.sqrt(squares / n)) / 1000)}


def run(cache):
    scores = []
    participants = []
    for name in sorted((cache / "folds").glob("*/combined_test_stats.json")):
        r = json.loads(name.read_text(), parse_float=Decimal)
        scores.append(r["Regressor Stats"]["R2 Score"])
        split = json.loads((name.parent / "iteration_data.json").read_text())
        participants.extend(split["Test Indexes"])
    assert len(scores) == 10 and sorted(participants) == list(range(80))
    values, radii = ink_sets(pdf_image(cache))
    return {"mean_mixed_fold_r2": round(float(sum(scores) / len(scores)), 9),
            "held_out_once": len(participants), "legend_marker_radii_px": np.round(radii, 3).tolist(),
            "pdf": pdf_certificates(values, 13), "larger_radius_pdf": pdf_certificates(values, 16)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    verify_sources(a.cache, a.fetch)
    record = run(a.cache)
    a.out.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record))
