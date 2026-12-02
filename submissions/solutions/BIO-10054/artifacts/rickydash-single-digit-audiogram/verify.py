"""Independent XLSX/XML parser, direct outer refits and bootstrap verification."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
PENALTIES = (None, 1000, 100, 10, 1)


def same(a, b, tol=1e-8):
    np.testing.assert_allclose(a, b, rtol=0, atol=tol)


def raw_sheet(path):
    source = json.loads((HERE / "sources.json").read_text())
    if path is None:
        with urlopen(source["url"], timeout=90) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("Workbook checksum mismatch")
    with ZipFile(io.BytesIO(data)) as z:
        shared = ET.fromstring(z.read("xl/sharedStrings.xml"))
        strings = ["".join(t.text or "" for t in item.iterfind(".//{*}t")) for item in shared]
        xml = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    table = []
    for row in xml.findall(".//{*}sheetData/{*}row"):
        fields = {}
        for cell in row.findall("{*}c"):
            val = cell.findtext("{*}v")
            if val is None:
                continue
            col = re.match(r"[A-Z]+", cell.get("r"))[0]
            fields[col] = strings[int(val)] if cell.get("t") == "s" else float(val)
        if "A" in fields:
            table.append(fields)
    head, *rows = table
    by_digit = {}
    for col, name in head.items():
        found = re.fullmatch(r"(\d)\s*\((R?T[12])\)", str(name).strip())
        if found:
            by_digit[found[2], int(found[1])] = col
    if len(by_digit) != 40 or len({r["A"] for r in rows}) != len(rows):
        raise ValueError("Invalid digit-column map or duplicated listener")
    blocks = np.array([[[row[by_digit[b, d]] for d in range(10)] for row in rows]
                       for b in ("T1", "RT1", "T2", "RT2")])
    tones = np.array([[r[c] for c in "BCDEF"] for r in rows])
    target = (tones[:, 2] + tones[:, 3] + tones[:, 4]) / 3 - (tones[:, 0] + tones[:, 1]) / 2
    stored = np.array([[r[c] for r in rows] for c in ("T", "AG", "AT", "BG")])
    tr = np.array([[r[c] for r in rows] for c in ("BJ", "BL")])
    stored_pta = np.array([r["G"] for r in rows])
    sides = [r["I"] for r in rows]
    return blocks.reshape(2, 2, len(rows), 10), stored.reshape(2, 2, len(rows)), tr, target, tones, stored_pta, sides


def ranks(x, y):
    return np.corrcoef(rankdata(x), rankdata(y))[0, 1]


def compare_audit(expected, digits, stored, tones, stored_pta, target, sides):
    n = len(target)
    assert expected["source_listeners"] == expected["complete"] == n
    assert expected["ears"] == {s: sides.count(s) for s in set(sides)}
    pta = tones[:, :4].mean(axis=1)
    same(expected["max_4fpta_discrepancy_db"], max(abs(pta - stored_pta)))
    same([expected[g] for g in ("flat", "sloping", "reverse")],
         [sum(abs(target) < 15), sum(target >= 15), sum(target <= -15)])
    for d, v, key in zip(digits, stored, ("T1", "T2")):
        a = expected["procedures"][key]
        same(a["stored_test_retest_spearman"], ranks(*v))
        same(a["initial_stored_vs_4fpta_spearman"], ranks(v[0], pta))
        diff = np.abs(d.mean(axis=-1) - v)
        same(a["mean_discrepancy_above_0_05"], (np.round(diff, 6) > 0.05).sum(axis=1))
        same(a["max_mean_discrepancy_db_snr"], diff.max(axis=1))


def features(scores, value):
    centered = scores - scores.mean(axis=1, keepdims=True)
    return np.column_stack([np.ones(len(value)), value, centered])


def literal_one(x, z, y, w, outer):
    """Double leave-out by explicit augmented least squares, no deletion identity."""
    def fit(keep, penalty):
        xx = x if penalty is not None else x[:, :2]
        design = xx[keep] * np.sqrt(w[keep, None])
        response = y[keep] * np.sqrt(w[keep])
        if penalty is not None:
            regularize = np.zeros((10, 12))
            regularize[:, 2:] = np.sqrt(penalty) * np.eye(10)
            design = np.vstack([design, regularize])
            response = np.r_[response, np.zeros(10)]
        return np.linalg.lstsq(design, response, rcond=None)[0]
    keep = np.arange(len(y)) != outer
    losses, predictions = [], []
    for penalty in PENALTIES:
        errors = []
        for inner in np.flatnonzero(keep):
            coeff = fit(keep & (np.arange(len(y)) != inner), penalty)
            errors.append((x[inner, :len(coeff)] @ coeff - y[inner]) ** 2)
        losses.append(np.average(errors, weights=w[keep]))
        coeff = fit(keep, penalty)
        predictions.append([x[outer, :len(coeff)] @ coeff, z[outer, :len(coeff)] @ coeff])
    choice = int(np.argmin(losses))
    return np.column_stack([predictions[0], predictions[choice]]), choice


def refit_one(x, z, y, w, literal=False):
    """Fit every outer training set directly; use a single deletion only inside it."""
    n = len(y)
    outer_weights = np.repeat(w[None, :], n, axis=0)
    np.fill_diagonal(outer_weights, 0)
    scores, forecasts = [], []
    for penalty in PENALTIES:
        xx = x if penalty is not None else x[:, :2]
        zz = z if penalty is not None else z[:, :2]
        p = xx.shape[1]
        cross = (xx[:, :, None] * xx[:, None, :]).reshape(n, p * p)
        gram = (outer_weights @ cross).reshape(n, p, p)
        if penalty is not None:
            gram[:, 2:, 2:] += penalty * np.eye(10)
        inverse = np.linalg.inv(gram)
        rhs = outer_weights @ (xx * y[:, None])
        coeff = (inverse @ rhs[:, :, None]).squeeze(-1)
        resid = y[None, :] - coeff @ xx.T
        leverage = (inverse.reshape(n, -1) @ cross.T) * outer_weights
        deleted = resid / (1.0 - leverage)
        scores.append((outer_weights * deleted**2).sum(axis=1) / outer_weights.sum(axis=1))
        forecasts.append(np.stack([(coeff * xx).sum(axis=1), (coeff * zz).sum(axis=1)]))
    selected = np.argmin(scores, axis=0)
    forecasts = np.stack(forecasts)             # penalty, visit, listener
    chosen = np.stack([forecasts[selected, visit, np.arange(n)] for visit in (0, 1)])
    out = np.stack((forecasts[0], chosen), axis=-1)
    if literal:
        for i in {0, n // 2, n - 1}:
            exact, opt = literal_one(x, z, y, w, i)
            same(out[:, i], exact)
            assert selected[i] == opt
    return out, selected


def refit(x, z, y, w, literal=False):
    fitted = [refit_one(a, b, y, w, literal) for a, b in zip(x, z)]
    return np.stack([pair[0] for pair in fitted], axis=1), np.stack([pair[1] for pair in fitted])


def check_summary(result, pred, y):
    for label, forecasts in (("T1", pred[:1]), ("T2", pred[1:]), ("pooled", pred)):
        err = forecasts - y.reshape(1, -1, 1)
        r = np.sqrt((err ** 2).sum(axis=(0, 1)) / (err.size / 2))
        m = abs(err).mean(axis=(0, 1))
        out = result[label]
        same([out["mean_rmse_db"], out["pattern_rmse_db"], out["gain_db"]], [*r, r[0] - r[1]])
        same([out["mean_mae_db"], out["pattern_mae_db"]], m)
        same(out["shape_class_correct"], ((forecasts >= 15) == (y.reshape(1, -1, 1) >= 15)).sum((0, 1)))
        assert out["decisions"] == err.size // 2


def verify(data, result):
    d, v, tr, y, tones, reported_pta, sides = data
    compare_audit(result["source_audit"], d, v, tones, reported_pta, y, sides)
    n = len(y)
    w = np.ones(n)
    def make(run, deposited=False):
        return np.stack([features(b, m if deposited else b.sum(axis=1) / 10)
                         for b, m in zip(d[:, run], v[:, run])])
    x, z = make(0), make(1)
    nominal, sel = refit(x, z, y, w, literal=True)
    digest = hashlib.sha256(np.rint(nominal * 1e6).astype("<i8").tobytes()).hexdigest()
    assert digest == result["prediction_sha256_microdb"]
    for group, labels in zip(("T1", "T2"), sel):
        observed = {("mean_only" if p is None else str(p)): int(sum(labels == i))
                    for i, p in enumerate(PENALTIES) if (labels == i).any()}
        assert observed == result["penalty_counts"][group]
    check_summary(result["initial_to_repeat"], nominal[1], y)
    sensitivity = result["sensitivities"]
    check_summary(sensitivity["initial_to_initial"], nominal[0], y)
    back, _ = refit(z, x, y, w)
    check_summary(sensitivity["repeat_to_initial"], back[1], y)
    recorded, _ = refit(make(0, True), make(1, True), y, w)
    check_summary(sensitivity["deposited_overall_score"], recorded[1], y)
    triplet = []
    for k in range(n):
        keep = np.arange(n) != k
        a = np.column_stack([np.ones(n - 1), tr[0, keep]])
        coeff = np.linalg.lstsq(a, y[keep], rcond=None)[0]
        triplet.append(coeff[0] + coeff[1] * tr[1, k])
    same(result["conventional_triplet_repeat_rmse_db"], np.sqrt(np.mean((triplet - y) ** 2)))

    expected = result["two_stage_bootstrap"]
    rng = np.random.default_rng(expected["seed"])
    gains = []
    for replicate in range(expected["resamples"]):
        ids, counts = np.unique(rng.integers(n, size=n), return_counts=True)
        forecasts, _ = refit(x[:, ids], z[:, ids], y[ids], counts, literal=(replicate == 0))
        mean_squared = np.average((forecasts[1] - y[None, ids, None]) ** 2, weights=counts, axis=1)
        pair = np.sqrt(np.vstack([mean_squared, mean_squared.mean(axis=0)]))
        gains.append(pair[:, 0] - pair[:, 1])
    for ci, label in zip(np.percentile(gains, [2.5, 97.5], axis=0).T, ("T1", "T2", "pooled")):
        same(expected["gain_ci95_db"][label], ci)
    ordered = np.asarray(gains)[:, [2, 0, 1]]
    signature = hashlib.sha256(np.rint(ordered * 1e6).astype("<i8").tobytes()).hexdigest()
    assert signature == expected["gain_draws_sha256_microdb"]
    print(f"Verified {n} ears, both nested prediction models on both runs, all sensitivities, "
          f"and all {len(gains)} refitted bootstrap draws for the interval calculation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Optional local copy of the versioned XLSX")
    parser.add_argument("--result", type=Path, default=HERE / "result.json")
    args = parser.parse_args()
    verify(raw_sheet(args.source), json.loads(args.result.read_text()))
