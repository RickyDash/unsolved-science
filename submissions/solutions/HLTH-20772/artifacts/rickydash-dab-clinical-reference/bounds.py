"""Partial identification of clinical agreement from the public held-out scatterplot."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, find_objects, label

from source_files import verify_sources


PALETTE = ((249, 217, 73), (242, 169, 59), (234, 51, 35))
N_CLINICAL = 54
X_LABELS = [40, 50, 60, 70, 80, 90, 100]
Y_LABELS = [100, 80, 60, 40, 20]


def fold_summary(cache):
    results, ids = [], []
    for i in range(10):
        folder = cache / "folds" / f"Iteration_{i}"
        split = json.loads((folder / "iteration_data.json").read_text())
        train, test = set(split["Train Indexes"]), set(split["Test Indexes"])
        assert len(train) == 72 and len(test) == 8 and not train & test
        assert train | test == set(range(80))
        ids.extend(test)
        stats = json.loads((folder / "combined_test_stats.json").read_text())
        results.append(stats["Regressor Stats"]["R2 Score"])
    assert sorted(ids) == list(range(80))
    return {"folds": len(results), "unique_held_out": len(ids), "mean_r2": round(float(np.mean(results)), 9),
            "range_r2": np.round([min(results), max(results)], 9).tolist()}


def grid_centers(signal, minimum, expected):
    bands = [r[0] for r in find_objects(label(signal > minimum)[0]) if r]
    # The strong bands span the two spines as well as the labelled interior grid lines.
    assert len(bands) == len(expected) + 2
    return np.array([(s.start + s.stop - 1) / 2 for s in bands[1:-1]])


def axes(image):
    gray = (np.ptp(image, axis=2) < 5) & (image.max(axis=2) < 235)
    xs = grid_centers(gray[175:649].sum(axis=0), 210, X_LABELS)
    ys = grid_centers(gray[:, 305:670].sum(axis=1), 160, Y_LABELS)
    fx, fy = np.polyfit(xs, X_LABELS, 1), np.polyfit(ys, Y_LABELS, 1)
    residual = max(abs(np.polyval(fx, xs) - X_LABELS).max(), abs(np.polyval(fy, ys) - Y_LABELS).max())
    assert residual < .12
    return fx, fy, float(residual)


def clinical_ink(image):
    y, x = np.indices(image.shape[:2])
    plot = (x > 96) & (x < 700) & (y > 7) & (y < 683)
    legend = (x < 301) & (y < 172)
    groups, radii = [], []
    for rgb in PALETTE:
        solid = np.max(np.abs(image - rgb), axis=2) <= 4
        # A 3-by-3 patch rejects antialiased boundaries and grid/text colors.
        interior = binary_erosion(solid, structure=np.ones((3, 3), dtype=bool))
        ly, lx = np.where(solid & (x >= 122) & (x <= 157) & (y <= 160))
        assert len(lx) > 90
        lxmid, lymid = (lx.min() + lx.max()) / 2, (ly.min() + ly.max()) / 2
        radii.append(float(np.max(np.hypot(lx - lxmid, ly - lymid))))
        py, px = np.where(interior & plot & ~legend)
        assert len(px) > 500
        groups.append(np.column_stack([px, py]))
    return groups, radii


def packing(points, order, radius):
    # A certificate is valid regardless of whether this greedy selection is maximal.
    live = np.ones(len(points), dtype=bool)
    chosen = []
    for i in order:
        if live[i]:
            chosen.append(i)
            d = points - points[i]
            live[(d * d).sum(1) <= (2 * radius) ** 2] = False
    c = np.array(chosen, dtype=int)
    if len(c) > 1:
        delta = points[c, None] - points[c][None, :]
        distance2 = (delta * delta).sum(axis=2)
        assert np.all(distance2[np.triu_indices(len(c), k=1)] > (2 * radius) ** 2)
    return c


def candidates(points, radius, priority):
    if not len(points):
        return [np.array([], dtype=int)]
    orders = [np.argsort(-priority, kind="stable"), np.argsort(priority, kind="stable")]
    for angle in np.linspace(0, 2 * np.pi, 24, endpoint=False):
        direction = np.array([np.cos(angle), np.sin(angle)])
        orders.append(np.argsort(points @ direction, kind="stable"))
    return [packing(points, idx, radius) for idx in orders]


def best_count(points, radius, mask, priority):
    return max(len(p) for p in candidates(points[mask], radius, priority[mask]))


def clinical_bounds(groups, fx, fy, radius, margin):
    # Moving a point by r pixels changes linear DAB-AHA by at most r times the gradient norm.
    allowance = radius * np.hypot(fx[0], fy[0]) + margin
    outcome_allowance = radius * abs(fy[0]) + margin
    certified, absolute_sum, square_sum = 0, 0.0, 0.0
    bad = {t: 0 for t in [5, 10]}
    good = bad.copy()
    # SST <= sum((y-m)^2) for any m. Each unseen clinical AHA belongs to [0,100].
    m = np.arange(0., 100.125, .25)
    unconstrained = np.maximum(m * m, (100 - m) ** 2)
    sst_upper = N_CLINICAL * unconstrained
    for pts in groups:
        dab = np.polyval(fx, pts[:, 0])
        aha = np.polyval(fy, pts[:, 1])
        loss = np.abs(dab - aha)
        error_low = np.maximum(0., loss - allowance)
        error_high = loss + allowance
        certs = candidates(pts, radius, error_low)
        certified += max(map(len, certs))
        absolute_sum += max(error_low[ix].sum() for ix in certs)
        square_sum += max(np.square(error_low[ix]).sum() for ix in certs)
        lo = np.clip(aha - outcome_allowance, 0, 100)
        hi = np.clip(aha + outcome_allowance, 0, 100)
        gain = unconstrained - np.maximum(np.square(lo[:, None] - m), np.square(hi[:, None] - m))
        sst_upper -= np.maximum.reduce([gain[ix].sum(axis=0) for ix in certs])
        for t in bad:
            bad[t] += best_count(pts, radius, error_low > t, error_low)
            good[t] += best_count(pts, radius, error_high <= t, error_high)
    assert certified <= N_CLINICAL and all(bad[t] + good[t] <= N_CLINICAL for t in bad)
    # Round outwards so that the printed inequalities remain conservative.
    down = lambda x: float(np.floor(x * 1000) / 1000)
    up = lambda x: float(np.ceil(x * 1000) / 1000)
    return {"clinical_n": N_CLINICAL, "radius_pixels": radius, "axis_margin_units": margin,
            "per_pixel_abs_error_allowance": up(allowance), "distinct_clinical_markers_at_least": certified,
            "outside_count_bounds": {str(t): [bad[t], N_CLINICAL - good[t]] for t in bad},
            "inside_count_bounds": {str(t): [good[t], N_CLINICAL - bad[t]] for t in bad},
            "mae_lower_units": down(absolute_sum / N_CLINICAL),
            "rmse_lower_units": down(np.sqrt(square_sum / N_CLINICAL)),
            "pooled_clinical_r2_upper": up(1 - square_sum / sst_upper.min())}


def analyze(cache):
    image = np.asarray(Image.open(cache / "fig3.png").convert("RGB"), dtype=np.int16)
    assert image.shape == (761, 707, 3)
    fx, fy, residual = axes(image)
    groups, measured_radii = clinical_ink(image)
    assert max(measured_radii) < 11
    return {"mixed_group_fold_summaries": fold_summary(cache), "typical_controls_assigned_100": 26,
            "axis_max_grid_residual_units": round(residual, 5),
            "legend_solid_marker_radii_px": np.round(measured_radii, 3).tolist(),
            "primary": clinical_bounds(groups, fx, fy, 13, .5),
            "larger_tolerance": clinical_bounds(groups, fx, fy, 16, 1.)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    verify_sources(args.cache, args.fetch)
    result = analyze(args.cache)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["primary"]))
