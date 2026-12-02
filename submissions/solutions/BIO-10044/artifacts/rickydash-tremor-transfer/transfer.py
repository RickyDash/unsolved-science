"""Transfer a published wrist-feature relationship to an independent clinical reference."""
import argparse
import io
import itertools
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np
from scipy import signal

from sources import clinical_rows, prepare

SEED = 10044
DRAWS = 9999
G_CM = 980.665
PRIMARY = "order4_zero_all"

def source_tables(cache):
    root = ET.parse(cache / "tartu.xml")
    def table(identifier):
        tab = root.find(f".//table-wrap[@id='jcm-14-02073-{identifier}']")
        return [["".join(cell.itertext()).strip() for cell in row] for row in tab.findall(".//tr")]
    score_rows = [row for row in table("t003") if row[0] in ("DBS-on", "DBS-off")]
    assert len(score_rows) == 2 and all(len(row) == 19 for row in score_rows)
    y = np.array([int(v) for row in score_rows for v in row[1:]])
    row = next(row for row in table("t004") if row[0] == "ACC")
    alpha, beta, corr, r2 = [float(v.split()[0]) for v in row[1:]]
    return y, alpha, beta, corr, r2

def valid_r2(corr, r2):
    return (max(r2 - .0005, (corr - .0005)**2), min(r2 + .0005, (corr + .0005)**2))

def source_summary(y, alpha, beta, corr, r2):
    ss = ((y - y.mean())**2).sum()
    lower, upper = valid_r2(corr, r2)
    max_sse = (alpha + .0005)**2 * ss * (1 / lower - 1)
    max_grade4_log = 4 * (alpha + .0005) + beta + .0005 + np.sqrt(max_sse)
    return {"source_participants": 18, "observations": len(y), "clinical_counts": np.bincount(y).tolist(),
            "mean_grade": y.mean(), "grade_centered_ss": ss, "alpha": alpha, "beta": beta,
            "pearson_r": corr, "reported_r2": r2, "compatible_r2_bounds": [lower, upper],
            "reverse_slope": r2/alpha, "reverse_intercept": (1-r2)*y.mean() - r2*beta/alpha,
            "apparent_reverse_rmse": np.sqrt(ss*(1-r2)/len(y)),
            "apparent_reverse_rmse_rounding_bounds": [np.sqrt(ss*(1-upper)/len(y)), np.sqrt(ss*(1-lower)/len(y))],
            "upper_bound_forward_residual_ss": max_sse,
            "upper_bound_single_grade4_acc_if_natural_log_cm_s2": np.exp(max_grade4_log),
            "min_residual_squared_at_100_if_natural_log": (np.log(100) - (4*(alpha+.0005)+beta+.0005))**2}

def feature_variants(data):
    out = {}
    for prototype in (2, 4):
        sos = signal.butter(prototype, [1, 40], fs=100, btype="bandpass", output="sos")
        zi = signal.sosfilt_zi(sos)[:, :, None] * data[0]
        for phase in ("zero", "forward"):
            if phase == "zero":
                values = signal.sosfiltfilt(sos, data, axis=0, padlen=6*prototype)
            else:
                values = signal.sosfilt(sos, data, axis=0, zi=zi)[0]
            amplitude = np.linalg.norm(values, axis=1) * G_CM
            center = (len(amplitude) - 1000) // 2
            windows = {"all": amplitude, "first": amplitude[:1000],
                       "central": amplitude[center:center+1000], "last": amplitude[-1000:]}
            for name, window in windows.items():
                out[f"order{2*prototype}_{phase}_{name}"] = float(window.mean())
    return out

def target(cache):
    rows = [r for r in clinical_rows(cache, "validation") if r["Disease"] == "PD" and r["WristAccelerometry"]]
    features, lengths = [], []
    with zipfile.ZipFile(cache / "validation-wrist.zip") as inputs:
        for row in rows:
            body = inputs.read(PurePosixPath(row["WristAccelerometry"]).name)
            data = np.loadtxt(io.BytesIO(body), delimiter=";", skiprows=1, usecols=(1, 2, 3))
            assert len(data) >= 1000 and np.isfinite(data).all()
            features.append(feature_variants(data))
            lengths.append(len(data))
    return rows, {key: np.array([f[key] for f in features]) for key in features[0]}, lengths

def grade(z, mean_y, alpha, beta, r2):
    return mean_y + r2 * ((z - beta) / alpha - mean_y)

def metrics(y, pred):
    cat = np.clip(np.sign(pred)*np.floor(abs(pred)+.5), 0, 4).astype(int)
    err = pred - y
    return {"rmse": np.sqrt(np.mean(err**2)), "mae": np.mean(abs(err)), "mean_error": np.mean(err),
            "exact": int(np.sum(cat == y)), "over_one_apart": int(np.sum(abs(cat-y)>1)),
            "below_zero_continuous": int(np.sum(pred<0)), "above_four_continuous": int(np.sum(pred>4))}

def coefficient_rounding(y, z, mean_y, alpha, beta, corr, r2):
    corners = itertools.product([alpha-.0005, alpha+.0005], [beta-.0005, beta+.0005], valid_r2(corr, r2))
    values = np.stack([grade(z, mean_y, a, b, c) for a, b, c in corners])
    low, high = values.min(axis=0), values.max(axis=0)
    # Per-row envelopes give conservative bounds even though coefficients are common to all rows.
    mindist = np.maximum(0.0, np.maximum(low-y, y-high))
    maxdist = np.maximum(abs(low-y), abs(high-y))
    return [np.sqrt(np.mean(mindist**2)), np.sqrt(np.mean(maxdist**2))]

def validation_uncertainty(y, frozen, baseline, ids):
    groups = [ids == ident for ident in np.unique(ids)]
    n = np.array([mask.sum() for mask in groups])
    losses = np.column_stack(((frozen-y)**2, (baseline-y)**2))
    blocks = np.array([losses[mask].sum(axis=0) for mask in groups])
    draw = np.random.default_rng(SEED).integers(len(n), size=(DRAWS, len(n)))
    rmse = np.sqrt(blocks[draw].sum(axis=1) / n[draw].sum(axis=1)[:, None])
    deletions = np.sqrt((blocks.sum(axis=0)-blocks)/(len(y)-n)[:, None])
    delta = deletions[:, 1]-deletions[:, 0]
    return {"bootstrap_draws": DRAWS, "seed": SEED,
            "model_rmse_interval": np.quantile(rmse[:, 0], [.025, .975]).tolist(),
            "baseline_minus_model_rmse_interval": np.quantile(rmse[:, 1]-rmse[:, 0], [.025, .975]).tolist(),
            "delete_one_target_label_rmse_gain_range": [min(delta), max(delta)],
            "equal_target_label_rmse_model_then_mean": np.sqrt((blocks/n[:, None]).mean(axis=0)).tolist()}

def analyze(cache):
    training, alpha, beta, corr, r2 = source_tables(cache)
    src = source_summary(training, alpha, beta, corr, r2)
    rows, features, lengths = target(cache)
    y = np.array([int(row["RestingTremor"]) for row in rows])
    ids = np.array([row["SubjectID"] for row in rows])
    mean_y = training.mean()
    z = np.log10(features[PRIMARY])
    pred = grade(z, mean_y, alpha, beta, r2)
    baseline = np.full(len(y), mean_y)
    direct = (z-beta)/alpha
    sens = {key: metrics(y, grade(np.log10(values), mean_y, alpha, beta, r2)) for key, values in features.items()}
    return {"source": src,
            "target": {"recordings": len(rows), "release_labels": len(set(ids)),
                       "arms": len(set((r["SubjectID"], r["Side"]) for r in rows)),
                       "sample_length_range": [min(lengths), max(lengths)], "clinical_counts": np.bincount(y).tolist()},
            "reverse_regression": metrics(y, pred), "source_mean": metrics(y, baseline),
            "algebraic_inverse": metrics(y, direct),
            "target_pearson_r": float(np.corrcoef(y, pred)[0, 1]),
            "bounded_continuous_sensitivity": metrics(y, np.clip(pred, 0, 4)),
            "source_mean_minus_model_rmse": metrics(y, baseline)["rmse"]-metrics(y, pred)["rmse"],
            "coefficient_rounding_rmse_envelope": coefficient_rounding(y, z, mean_y, alpha, beta, corr, r2),
            "uncertainty": validation_uncertainty(y, pred, baseline, ids),
            "by_grade": [{"clinical_score": j, "trials": int(sum(y==j)),
                          "mean_prediction": float(pred[y==j].mean()), "exact": metrics(y[y==j], pred[y==j])["exact"]}
                         for j in range(5)], "filter_and_window_sensitivity": sens}

def serialize(value):
    def scalar(x):
        if isinstance(x, dict):
            return {k: scalar(v) for k, v in x.items()}
        if isinstance(x, list):
            return [scalar(v) for v in x]
        if isinstance(x, (float, np.floating)):
            return round(float(x), 7)
        return x
    return json.dumps(scalar(value), indent=2, allow_nan=False) + "\n"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    prepare(args.cache, args.fetch)
    output = serialize(analyze(args.cache))
    if args.out:
        args.out.write_text(output)
    else:
        print(output, end="")
