"""Independent image, spreadsheet, regression, and bounded-variance verification."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pymupdf
from scipy import ndimage
from scipy.optimize import minimize
from scipy.stats import rankdata


def decode_scores(folder):
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(folder / "derivation.xlsx") as z:
        root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        shared = ET.fromstring(z.read("xl/sharedStrings.xml"))
    strings = ["".join(n.itertext()) for n in shared.findall("s:si", ns)]
    rows = []
    for element in root.findall(".//s:row", ns):
        row = {}
        for cell in element.findall("s:c", ns):
            v = cell.findtext("s:v", None, ns)
            if v is None:
                continue
            col = cell.attrib["r"].rstrip("0123456789")
            row[col] = strings[int(v)] if cell.get("t") == "s" else v
        if row.get("B") == "2":
            rows.append(list(map(float, [row["I"], row["H"], row["C"]])))
    assert len(rows) == 50
    return np.array(rows)


def dark_rings(pdf, page, frame, widths, areas):
    (image,) = [entry for entry in pdf[page].get_images() if entry[2] == 2000]
    pix = pymupdf.Pixmap(pdf, image[0])
    pixels = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w)
    x0, y0, x1, y1 = frame
    # Keep a narrow margin from the frame. Extract the dark outer rings themselves.
    left, right = int(x0 + 2), int(x1 - 1)
    top, base = int(y0 + 2), int(y1 - 1)
    fg = pixels[top:base, left:right] < 110
    labels, n = ndimage.label(fg, np.ones((3, 3)))
    found = []
    for label, sl in enumerate(ndimage.find_objects(labels), 1):
        sy, sx = sl
        w, h = sx.stop - sx.start, sy.stop - sy.start
        if min(w, h) < widths[0] or max(w, h) > widths[1]:
            continue
        pos = np.argwhere(labels[sl] == label)
        if not areas[0] <= len(pos) <= areas[1]:
            continue
        # Midpoint of opposite bounding-box extrema. No white-hole centroids are used.
        py, px = (pos.min(axis=0) + pos.max(axis=0)) / 2
        y100 = 100 * (y1 - (top + sy.start + py)) / (y1 - y0)
        assert abs(y100 - round(y100)) < 0.20
        found.append(((left + sx.start + px - x0) / (x1 - x0), round(y100)))
    return np.asarray(sorted(found))


def load_plots(folder):
    with pymupdf.open(folder / "swedish.pdf") as doc:
        main = dark_rings(doc, 4, (1119.0, 47.5, 1953.5, 713.5), (17, 20), (154, 210))
        daily = dark_rings(doc, 5, (66.0, 632.0, 640.0, 1090.0), (11, 15), (70, 96))
        raw = doc[4].get_text().replace(" ", "")
        assert "59.1" in raw and "13.3" in raw
    assert len(main) == 17 and len(daily) == 19
    all_y = Counter(map(int, main[:, 1])) | Counter(map(int, daily[:, 1]))
    assert sum(all_y.values()) == 19 and min(all_y) == 39 and max(all_y) == 76
    return 70 * main[:, 0], main[:, 1], all_y


def trial(train, x, y, reference):
    tx, ty, _ = train.T
    X = np.column_stack((np.ones(len(tx)), tx))
    a, b = np.linalg.lstsq(X, ty, rcond=None)[0]
    u = ty.mean()
    pred = a + b * x
    ranks = np.corrcoef(rankdata(x), rankdata(y))[0, 1]
    np.testing.assert_allclose(
        [a, b, u, ranks],
        [
            reference["intercept"],
            reference["slope_per_index_point"],
            reference["training_mean_aha"],
            reference["visible_spearman"],
        ],
        atol=1e-7,
        rtol=0,
    )
    mean_res = u - y
    mod_res = pred - y

    def rms(v):
        return np.sqrt(np.mean(v * v))

    for name, res in [("external_training_mean", mean_res), ("external_wrist_model", mod_res)]:
        stats = reference[name]
        np.testing.assert_allclose(
            [rms(res), np.mean(abs(res)), np.mean(res)],
            [stats["rmse"], stats["mae"], stats["mean_predicted_minus_observed"]],
            atol=0.045,
            rtol=0,
        )
        assert np.sum(abs(res) <= 5) == stats["within_5"]

    seed = np.random.Generator(np.random.PCG64(20772))
    training_draws = seed.integers(len(train), size=(9999, len(train)))
    test_draws = seed.integers(len(x), size=(9999, len(x)))
    deltas = []
    for tr, te in zip(training_draws, test_draws):
        c, d = np.linalg.lstsq(X[tr], ty[tr], rcond=None)[0]
        e0 = ty[tr].mean() - y[te]
        e1 = c + d * x[te] - y[te]
        deltas.append([rms(e0) - rms(e1), np.mean(abs(e0)) - np.mean(abs(e1))])
    intervals = np.percentile(deltas, [2.5, 97.5], axis=0).T
    np.testing.assert_allclose(
        intervals,
        [
            reference["visible_two_cohort_bootstrap_95_rmse_reduction"],
            reference["visible_95_mae_reduction"],
        ],
        atol=0.045,
        rtol=0,
    )
    return (a, b, u), dict(
        visible_rmse=rms(mod_res),
        visible_baseline_rmse=rms(mean_res),
        visible_bootstrap_reduction_95=intervals[0].tolist(),
    )


def verify_enclosure(x, full):
    # Independent numerical minimization over all 20 index values allowed by the figure and rounded mean.
    # Objective uses all pairwise differences rather than a formula for an imputed vector.
    n = full["reported_people"]
    k = n - len(x)
    eps = full["allowed_error_in_visible_index_points"]
    bounds = [(v - eps, v + eps) for v in x] + [(-100.0, 100.0)] * k
    start = np.r_[x, np.full(k, (n * 53.4 - x.sum()) / k)]

    def f(z):
        return np.sum((z[:, None] - z) ** 2) / (2 * n)

    def gradient(z):
        return 2 * (z - z.mean())

    result = minimize(
        f,
        start,
        jac=gradient,
        method="SLSQP",
        bounds=bounds,
        constraints=[
            {
                "type": "ineq",
                "fun": lambda z: np.array([z.sum() - n * 53.35, n * 53.45 - z.sum()]),
                "jac": lambda z: np.stack((np.ones_like(z), -np.ones_like(z))),
            }
        ],
        options={"ftol": 1e-8, "maxiter": 400},
    )
    # Also certify optimality by the gradient at the candidate, independent of the numerical stopping rule.
    xmax = x + eps
    remaining = (n * 53.35 - xmax.sum()) / k
    boundary = np.r_[xmax, np.full(k, remaining)]
    g = gradient(boundary)
    assert g[-1] > 0 and np.all(g[: len(x)] < g[-1])
    # For every feasible z, g.(z-boundary) is nonnegative: known coordinates move down,
    # their gradients are below the common missing-coordinate gradient, and total sum can only rise.
    np.testing.assert_allclose(result.x, boundary, atol=2e-4, rtol=0)
    np.testing.assert_allclose(result.fun, f(boundary), atol=5e-4, rtol=0)
    ss = f(boundary)
    observed = [np.sqrt(ss / (n - 1)), np.sqrt(ss / n)]
    assert min(observed) > 17.75
    np.testing.assert_allclose(
        observed,
        [full["minimum_full_sample_sd_given_mean"], full["minimum_full_population_sd_given_mean"]],
        atol=0.045,
        rtol=0,
    )
    return observed


def check_witnesses(x, y, all_y, params, full):
    a, b, baseline = params
    remaining = 20 * 53.4 - x.sum()
    assert 240 < remaining < 250
    deltas = []
    for (v, w, hidden_y), example in zip(
        [(79, 79.5, (40, 49, 39)), (71, 73.3, (40, 39, 49))],
        full["constructed_examples_omitting_incompatible_index_sd"],
    ):
        more = np.array([v, w, remaining - v - w])
        xx = np.r_[x, more]
        yy = np.r_[y, hidden_y]
        assert np.min(more) > 70.8 and max(more) <= 100 and Counter(map(int, yy)) >= all_y
        assert abs(yy.mean() - 59.1) < 1e-6 and 13.25 <= yy.std(ddof=1) < 13.35
        assert abs(xx.mean() - 53.4) < 1e-9 and xx.std(ddof=1) > 17.75
        corr = np.corrcoef(rankdata(xx), rankdata(yy))[0, 1]
        assert -0.705 < corr < -0.695
        gain = (np.linalg.norm(yy - baseline) - np.linalg.norm(yy - a - b * xx)) / np.sqrt(len(xx))
        assert abs(gain - example["rmse_reduction"]) < 0.04
        deltas.append(gain)
    assert deltas[0] > 0 > deltas[1]
    return deltas


def verify(folder, path):
    for item in json.loads(Path(__file__).with_name("repro.json").read_text())["datasets"]:
        assert sha256((folder / item["name"]).read_bytes()).hexdigest() == item["sha256"]
    results = json.loads(path.read_text())
    with ZipFile(folder / "clinical-summary.docx") as doc:
        text = " ".join(t for t in ET.fromstring(doc.read("word/document.xml")).itertext())
        assert "53.4" in text and "17,7" in text and "N=20" in text.replace(" ", "")
    x, y, all_y = load_plots(folder)
    tr = decode_scores(folder)
    params, main = trial(tr, x, y, results["visible_external_validation"])
    _, restricted = trial(
        tr[(tr[:, 2] >= 4) & (tr[:, 2] <= 18)], x, y, results["training_ages_4_to_18"]
    )
    sd = verify_enclosure(x, results["whole_cohort_audit"])
    alternative = check_witnesses(x, y, all_y, params, results["whole_cohort_audit"])
    return {
        "dark_ring_count_clinical": len(x),
        "dark_ring_count_Figure2d": sum(all_y.values()),
        "full_training": main,
        "limited_training": restricted,
        "independent_minimum_sample_sd": sd[0],
        "independent_minimum_population_sd": sd[1],
        "independent_constructed_RMSE_reductions": alternative,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = verify(args.source_dir, args.results)

    def encode(v):
        if isinstance(v, dict):
            return {k: encode(j) for k, j in v.items()}
        if isinstance(v, list):
            return [encode(j) for j in v]
        return round(float(v), 8) if isinstance(v, (float, np.floating)) else v

    args.out.write_text(json.dumps(encode(data), indent=2, sort_keys=True) + "\n")
