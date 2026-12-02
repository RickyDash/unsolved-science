"""External validation of a fixed wrist-to-AHA calibration using public aggregate source checks."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations_with_replacement
import json
from pathlib import Path
import re
from subprocess import run
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from openpyxl import load_workbook
from PIL import Image
from scipy import ndimage
from scipy.stats import spearmanr

N = 20
PIXEL_ALLOWANCE = 0.20
SAMPLES = 9999


def sources(folder, fetch):
    folder.mkdir(parents=True, exist_ok=True)
    recipe = json.loads(Path(__file__).with_name("repro.json").read_text())
    for item in recipe["datasets"]:
        path = folder / item["name"]
        if fetch and not path.exists():
            with urlopen(item["url"], timeout=50) as reply:
                body = reply.read()
            if sha256(body).hexdigest() != item["sha256"]:
                raise ValueError("Download differs from pinned source: " + path.name)
            path.write_bytes(body)
        if sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("Source mismatch: " + path.name)


def derivation(folder):
    wb = load_workbook(folder / "derivation.xlsx", data_only=True, read_only=True)
    rows = wb["Foglio1"].values
    header = next(rows)
    assert header[7].strip() == "AHA clinical score" and "epoch 1 sec" in header[8]
    selected = [(r[8], r[7], r[2]) for r in rows if r[1] == 2]
    wb.close()
    a = np.array(selected, dtype=float)
    assert a.shape == (50, 3) and np.isfinite(a).all()
    return a


def published(folder):
    doc = run(
        ["pdftotext", "-raw", str(folder / "swedish.pdf"), "-"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    assert "Twenty children who met" in doc
    assert re.search(r"AHA \(AHA-units\)\s+59\.1\s*±\s*13\.3\s+39[–-]76", doc)
    assert re.search(r"strong negative association.*?0\.70.*?Figure 1b", doc, re.S)
    with ZipFile(folder / "clinical-summary.docx") as z:
        root = ET.fromstring(z.read("word/document.xml"))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    rows = [
        ["".join(cell.itertext()).strip() for cell in row.findall("w:tc", ns)]
        for row in root.findall(".//w:tr", ns)
    ]
    assert rows[0][-1] == "Asymmetry index" and rows[1][0] == "AHA-test"
    assert re.fullmatch(r"53\.4\s*±\s*17[,.]7", rows[1][-1])


def extract_image(pdf, page):
    with TemporaryDirectory() as scratch:
        base = Path(scratch) / "figure"
        run(
            ["pdfimages", "-f", str(page), "-l", str(page), "-png", str(pdf), str(base)],
            check=True,
            capture_output=True,
        )
        [img] = Path(scratch).glob("figure-*.png")
        with Image.open(img) as image:
            return np.array(image.convert("L"))


def locations(dark):
    idx = np.flatnonzero(dark)
    return np.array(
        [part.mean() for part in np.split(idx, np.where(np.diff(idx) > 1)[0] + 1) if len(part)]
    )


def hole_centres(img, view, sizes):
    left, top, right, bottom = view
    light = img[top:bottom, left:right] > 145
    labels, _ = ndimage.label(light)
    found = []
    for i, sl in enumerate(ndimage.find_objects(labels), 1):
        ys, xs = sl
        area = int((labels[sl] == i).sum())
        if sizes[0] <= area <= sizes[1] and xs.stop - xs.start < 20 and ys.stop - ys.start < 20:
            py, px = ndimage.center_of_mass(light, labels, i)
            found.append((left + px, top + py))
    return np.array(sorted(found))


def observation(folder):
    pdf = folder / "swedish.pdf"
    img = extract_image(pdf, 5)
    assert img.shape == (819, 2000)
    # Calibrate both axes from the labelled range and all of the evenly spaced ticks.
    ticks_x = 1114 + locations(img[52, 1114:1958] < 140)
    ticks_y = 40 + locations(img[40:720, 1124] < 140)
    assert (len(ticks_x), len(ticks_y)) == (8, 11)
    sx, ix = np.polyfit(ticks_x, np.arange(0, 71, 10), 1)
    sy, iy = np.polyfit(ticks_y, np.arange(100, -1, -10), 1)
    assert np.max(np.abs(sx * ticks_x + ix - np.arange(0, 71, 10))) < 0.05
    assert np.max(np.abs(sy * ticks_y + iy - np.arange(100, -1, -10))) < 0.12
    pts = hole_centres(img, (1121, 49, 1952, 713), (65, 105))
    x = sx * pts[:, 0] + ix
    raw_score = sy * pts[:, 1] + iy
    assert np.max(np.abs(raw_score - np.rint(raw_score))) < 0.18
    y = np.rint(raw_score).astype(int)
    # Figure 2d supplies additional separately measured AHA values only.
    other = extract_image(pdf, 6)
    assert other.shape == (1165, 2000)
    other_pts = hole_centres(other, (69, 642, 638, 1084), (28, 60))
    raw_other = (1090 - other_pts[:, 1]) * 100 / 458
    assert np.max(np.abs(raw_other - np.rint(raw_other))) < 0.18
    other_scores = np.rint(raw_other).astype(int)
    assert len(pts) == 17 and len(other_scores) == 19
    return x, y, other_scores


def calibrate(tx, ty):
    m = tx.mean(axis=-1)
    u = ty.mean(axis=-1)
    dx = tx - m[..., None]
    b = (dx * (ty - u[..., None])).sum(axis=-1) / (dx * dx).sum(axis=-1)
    return u - b * m, b, u


def errors(y, forecast):
    residual = forecast - y
    return dict(
        rmse=float(np.sqrt(np.mean(residual**2))),
        mae=float(np.mean(abs(residual))),
        mean_predicted_minus_observed=float(residual.mean()),
        within_5=int((abs(residual) <= 5).sum()),
    )


def transport(train, x, y):
    tx, ty = train[:, :2].T
    a, b, centre = calibrate(tx, ty)
    frozen = a + b * x
    ref = errors(y, np.full_like(x, centre))
    fitted = errors(y, frozen)
    rng = np.random.default_rng(20772)
    tr = rng.integers(0, len(tx), (SAMPLES, len(tx)))
    te = rng.integers(0, len(x), (SAMPLES, len(x)))
    aa, bb, cc = calibrate(tx[tr], ty[tr])
    test_y = y[te]
    base = cc[:, None] - test_y
    residual = aa[:, None] + bb[:, None] * x[te] - test_y
    change = np.sqrt((base**2).mean(axis=1)) - np.sqrt((residual**2).mean(axis=1))
    return dict(
        training_participants=len(tx),
        visible_test_pairs=len(x),
        training_mean_aha=centre,
        intercept=a,
        slope_per_index_point=b,
        visible_spearman=float(spearmanr(x, y).statistic),
        external_training_mean=ref,
        external_wrist_model=fitted,
        rmse_reduction=ref["rmse"] - fitted["rmse"],
        visible_two_cohort_bootstrap_95_rmse_reduction=np.quantile(change, [0.025, 0.975]),
        visible_95_mae_reduction=np.quantile(
            abs(base).mean(axis=1) - abs(residual).mean(axis=1), [0.025, 0.975]
        ),
        visible_rmse_digitization_envelope=[
            np.sqrt(np.mean(np.maximum(abs(frozen - y) - abs(b) * PIXEL_ALLOWANCE, 0) ** 2)),
            np.sqrt(np.mean((abs(frozen - y) + abs(b) * PIXEL_ALLOWANCE) ** 2)),
        ],
    )


def completion_test(x, y, other, model):
    a, b, baseline = (model[k] for k in ("intercept", "slope_per_index_point", "training_mean_aha"))
    k = N - len(x)
    mean_low, mean_high = 53.35, 53.45
    hi = x + PIXEL_ALLOWANCE
    rem = (N * mean_low - hi.sum()) / k
    assert rem > max(hi) and rem > mean_high
    ss = np.sum((hi - mean_low) ** 2) + k * (rem - mean_low) ** 2
    # Exact discrete-score constraints with inclusive rounding endpoints.
    minimum_counts = Counter(map(int, y)) | Counter(map(int, other))
    allowed = []
    for hidden_y in combinations_with_replacement(range(39, 77), k):
        all_y = np.r_[y, hidden_y]
        if not (1181 <= all_y.sum() <= 1183 and 13.25 <= all_y.std(ddof=1) <= 13.35):
            continue
        if Counter(map(int, all_y)) >= minimum_counts:
            allowed.append(list(hidden_y))
    assert allowed == [[39, 40, 49], [39, 41, 49]]
    # Constructive alternatives only. Index values above the plotted x-axis cannot be seen.
    # Both alternatives preserve the published two means, AHA SD and signed rank correlation.
    expected_sum = N * 53.4 - x.sum()
    alternatives = []
    for first, second, order in [(79.0, 79.5, [40, 49, 39]), (71.0, 73.3, [40, 39, 49])]:
        added = np.array([first, second, expected_sum - first - second])
        assert np.all((added > 70.8) & (added <= 100))
        xx = np.r_[x, added]
        yy = np.r_[y, order]
        assert round(float(yy.mean()), 1) == 59.1 and round(float(yy.std(ddof=1)), 1) == 13.3
        rank = float(spearmanr(xx, yy).statistic)
        assert round(rank, 2) == -0.70 and np.isclose(xx.mean(), 53.4)
        original = errors(yy, np.full(N, baseline))
        custom = errors(yy, a + b * xx)
        alternatives.append(
            dict(
                rmse_training_mean=original["rmse"],
                rmse_wrist=custom["rmse"],
                rmse_reduction=original["rmse"] - custom["rmse"],
                spearman=rank,
                ai_sample_sd=xx.std(ddof=1),
            )
        )
    assert alternatives[0]["rmse_reduction"] > 0 > alternatives[1]["rmse_reduction"]
    return dict(
        reported_people=N,
        distinct_Figure1b_pairs=len(x),
        distinct_Figure2d_scores=len(other),
        unresolved_clinical_pairs=k,
        visible_index_mean=x.mean(),
        visible_index_sample_sd=x.std(ddof=1),
        measured_AHA_values_supported_in_two_panels=sum(minimum_counts.values()),
        possible_full_AHA_marginals_using_rounded_tables=len(allowed),
        allowed_error_in_visible_index_points=PIXEL_ALLOWANCE,
        reported_index_mean=53.4,
        reported_index_sd=17.7,
        reported_AHA_mean=59.1,
        reported_AHA_sd=13.3,
        smallest_missing_index_mean=rem,
        minimum_full_sample_sd_given_mean=np.sqrt(ss / (N - 1)),
        minimum_full_population_sd_given_mean=np.sqrt(ss / N),
        largest_SD_compatible_with_supplement_rounding=17.75,
        mean_prediction_bias_if_both_reported_means_hold=sorted(
            [a + b * mean_high - 59.15, a + b * mean_low - 59.05]
        ),
        constructed_examples_omitting_incompatible_index_sd=alternatives,
    )


def native(v):
    if isinstance(v, dict):
        return {k: native(val) for k, val in v.items()}
    if isinstance(v, (list, np.ndarray, tuple)):
        return [native(val) for val in v]
    if isinstance(v, (float, np.floating)):
        return round(float(v), 8)
    if isinstance(v, np.integer):
        return int(v)
    return v


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sources(args.source_dir, args.fetch)
    published(args.source_dir)
    training = derivation(args.source_dir)
    x, y, other = observation(args.source_dir)
    primary = transport(training, x, y)
    restricted = training[(training[:, 2] >= 4) & (training[:, 2] <= 18)]
    result = dict(
        visible_external_validation=primary,
        training_ages_4_to_18=transport(restricted, x, y),
        whole_cohort_audit=completion_test(x, y, other, primary),
    )
    args.out.write_text(json.dumps(native(result), sort_keys=True, indent=2) + "\n")
