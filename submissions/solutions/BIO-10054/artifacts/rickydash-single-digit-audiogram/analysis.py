"""Cross-validated audiogram configuration from two monaural digit-in-noise procedures."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from openpyxl import load_workbook
from scipy.linalg import helmert
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
PROCEDURES = ("T1", "T2")
PENALTIES = ("mean_only", "1000", "100", "10", "1")
REPLICATES = 2000
SEED = 10054


@dataclass
class Cohort:
    tones: np.ndarray
    digits: np.ndarray          # procedure, run, listener, digit
    deposited: np.ndarray       # procedure, run, listener
    triplet: np.ndarray         # run, listener
    stored_pta: np.ndarray
    counts: dict

    @property
    def shape(self):
        return self.tones[:, 2:].mean(axis=1) - self.tones[:, :2].mean(axis=1)


def read_data(path):
    src = json.loads((HERE / "sources.json").read_text())
    if path is None:
        with urlopen(src["url"], timeout=90) as response:
            blob = response.read()
    else:
        blob = path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != src["sha256"]:
        raise ValueError("Source XLSX checksum mismatch")
    book = load_workbook(BytesIO(blob), read_only=True, data_only=True)
    rows = iter(book["Phase_2"].values)
    header = next(rows)
    col = {"".join(str(v).upper().split()): i for i, v in enumerate(header) if v is not None}
    tone_cols = [col[h] for h in ("500HZ", "1KHZ", "2KHZ", "4KHZ", "8KHZ")]
    blocks = ("T1", "RT1", "T2", "RT2")
    digit_cols = [[col[f"{d}({block})"] for d in range(10)] for block in blocks]
    avg_cols = [col[h] for h in ("AVERAGE(T1)", "AVE(RT1)", "AVE(T2)", "AVE(RT2)")]
    other_cols = [col[h] for h in ("DINSRT", "DINSRTRT", "AVE(4F)")]
    numeric = tone_cols + [i for block in digit_cols for i in block] + avg_cols + other_cols
    subjects, tones, digits, overall, others, ears = set(), [], [], [], [], Counter()
    for row in rows:
        person = row[col["PARTICIPANT#"]]
        if person is None:
            continue
        if person in subjects:
            raise ValueError("Duplicate listener identifier")
        subjects.add(person)
        side = row[col["EAR(L/R)"]]
        if side not in {"L", "R"} or any(not isinstance(row[i], (int, float)) or
                                           not np.isfinite(row[i]) for i in numeric):
            continue
        tones.append([row[i] for i in tone_cols])
        digits.append([[row[i] for i in block] for block in digit_cols])
        overall.append([row[i] for i in avg_cols])
        others.append([row[i] for i in other_cols])
        ears[side] += 1
    book.close()
    n = len(tones)
    digit_values = np.asarray(digits).transpose(1, 0, 2).reshape(2, 2, n, 10)
    overall_values = np.asarray(overall).T.reshape(2, 2, n)
    other = np.asarray(others).T
    return Cohort(np.asarray(tones), digit_values, overall_values, other[:2], other[2],
                  {"source_listeners": len(subjects), "complete": n, "ears": dict(ears)})


def design(digits, mean):
    return np.column_stack((np.ones(len(mean)), mean, digits @ helmert(10).T))


def deleted_predictions(x, z, y, w, penalty):
    """One- and two-listener deletions from a weighted penalized linear fit.

    H_ij = K_ij w_j. The two-deletion system (I-H_{ij,ij}) times
    deleted residuals equals the full-fit residuals at listeners i,j.
    Its j component provides a validation residual inside outer fold i.
    """
    if penalty == "mean_only":
        x, z = x[:, :2], z[:, :2]
    gram = x.T @ (w[:, None] * x)
    if penalty != "mean_only":
        gram[2:, 2:] += float(penalty) * np.eye(x.shape[1] - 2)
    inv = np.linalg.inv(gram)
    coef = inv @ (x.T @ (w * y))
    xi = x @ inv
    kernel = xi @ x.T
    residual = y - x @ coef
    d = 1.0 - np.diag(kernel) * w
    first = y - residual / d
    repeat = z @ coef - w * np.sum(z * xi, axis=1) * residual / d

    h = kernel * w[None, :]
    det = d[:, None] * d[None, :] - h * h.T
    np.fill_diagonal(det, 1.0)
    deleted = (h.T * residual[:, None] + d[:, None] * residual[None, :]) / det
    np.fill_diagonal(deleted, 0.0)
    inner_mse = (deleted ** 2 @ w) / (w.sum() - w)
    return first, repeat, inner_mse


def fit_one(x, z, y, w):
    fits = [deleted_predictions(x, z, y, w, p) for p in PENALTIES]
    losses = np.stack([f[2] for f in fits])
    selected = losses.argmin(axis=0)
    ids = np.arange(len(y))
    pred = []
    for visit in (0, 1):
        all_predictions = np.stack([f[visit] for f in fits])
        pred.append(np.column_stack((fits[0][visit], all_predictions[selected, ids])))
    return np.stack(pred), selected


def fit_both(x, z, y, w):
    fits = [fit_one(a, b, y, w) for a, b in zip(x, z)]
    # run, procedure, listener, model (mean-only or mean plus digit pattern).
    return np.stack([f[0] for f in fits], axis=1), np.stack([f[1] for f in fits])


def digest_predictions(pred):
    return hashlib.sha256(np.rint(pred * 1e6).astype("<i8").tobytes()).hexdigest()


def metrics(pred, y):
    errors = pred - y[None, :, None]
    rmse = np.sqrt(np.mean(errors ** 2, axis=(0, 1)))
    mae = np.mean(np.abs(errors), axis=(0, 1))
    correct = np.sum((pred >= 15) == (y[None, :, None] >= 15), axis=(0, 1))
    return {"mean_rmse_db": rmse[0], "pattern_rmse_db": rmse[1],
            "gain_db": rmse[0] - rmse[1], "mean_mae_db": mae[0], "pattern_mae_db": mae[1],
            "shape_class_correct": [int(i) for i in correct], "decisions": int(errors[..., 0].size)}


def summarize(pred, y):
    return {"pooled": metrics(pred, y), **{p: metrics(a[None, ...], y) for p, a in zip(PROCEDURES, pred)}}


def source_audit(data):
    audit = {}
    pta = data.tones[:, :4].mean(axis=1)
    for j, proc in enumerate(PROCEDURES):
        values = data.deposited[j]
        gap = np.abs(data.digits[j].mean(axis=-1) - values)
        audit[proc] = {"stored_test_retest_spearman": spearmanr(*values).statistic,
                       "initial_stored_vs_4fpta_spearman": spearmanr(values[0], pta).statistic,
                       "mean_discrepancy_above_0_05": (gap > 0.05 + 1e-12).sum(axis=1).tolist(),
                       "max_mean_discrepancy_db_snr": gap.max(axis=1).tolist()}
    return {**data.counts, "flat": int(sum(abs(data.shape) < 15)),
            "sloping": int(sum(data.shape >= 15)), "reverse": int(sum(data.shape <= -15)),
            "max_4fpta_discrepancy_db": np.max(abs(data.stored_pta - pta)),
            "procedures": audit}


def cluster_bootstrap(x, z, y):
    rng = np.random.default_rng(SEED)
    n = len(y)
    gains = np.empty((REPLICATES, 3))
    for b in range(REPLICATES):
        weights = np.bincount(rng.integers(n, size=n), minlength=n)
        take = weights > 0
        w, reference = weights[take], y[take]
        predictions, _ = fit_both(x[:, take], z[:, take], reference, w)
        squared = (predictions[1] - reference[None, :, None]) ** 2
        mse = np.average(squared, weights=w, axis=1)
        rmses = np.sqrt(np.vstack((mse.mean(axis=0), mse)))
        gains[b] = rmses[:, 0] - rmses[:, 1]
    ci = np.quantile(gains, [0.025, 0.975], axis=0)
    return {"resamples": REPLICATES, "seed": SEED, "gain_draws_sha256_microdb": digest_predictions(gains),
            "gain_ci95_db": {name: ci[:, j].tolist() for j, name in enumerate(("pooled", *PROCEDURES))}}


def analyze(data):
    digits = data.digits
    y = data.shape
    w = np.ones(len(y))
    x, z = (np.stack([design(d, d.mean(axis=1)) for d in digits[:, run]]) for run in (0, 1))
    predictions, selected = fit_both(x, z, y, w)
    backward, _ = fit_both(z, x, y, w)
    a, b = (np.stack([design(d, v) for d, v in zip(digits[:, run], data.deposited[:, run])])
            for run in (0, 1))
    stored, _ = fit_both(a, b, y, w)
    triplet = [np.column_stack((w, scores)) for scores in data.triplet]
    _, triplet_pred, _ = deleted_predictions(*triplet, y, w, "mean_only")
    return {"source_audit": source_audit(data), "initial_to_repeat": summarize(predictions[1], y),
            "penalty_counts": {p: dict(Counter(PENALTIES[i] for i in sel))
                               for p, sel in zip(PROCEDURES, selected)},
            "prediction_sha256_microdb": digest_predictions(predictions),
            "two_stage_bootstrap": cluster_bootstrap(x, z, y),
            "sensitivities": {"initial_to_initial": summarize(predictions[0], y),
                              "repeat_to_initial": summarize(backward[1], y),
                              "deposited_overall_score": summarize(stored[1], y)},
            "conventional_triplet_repeat_rmse_db": np.sqrt(np.mean((triplet_pred - y) ** 2))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Optional local copy of the versioned XLSX")
    parser.add_argument("--output", type=Path, help="Write aggregate JSON here (default: stdout)")
    args = parser.parse_args()
    result = json.dumps(analyze(read_data(args.source)), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.output is None:
        print(result, end="")
    else:
        args.output.write_text(result)
