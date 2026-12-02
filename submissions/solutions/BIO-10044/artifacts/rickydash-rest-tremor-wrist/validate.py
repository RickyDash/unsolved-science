"""Validate the resting-wrist power regression on the published held-out arms."""
import argparse
import io
import json
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np
from scipy import optimize, signal

from sources import SOURCES, clinical_rows, prepare

SIDES = ("left", "right")
SEED = 10044
DRAWS = 9999
FIELDS = [("acc", "f8"), ("score", "i4"), ("side", "U5"),
          ("label", "U12"), ("disease", "U2")]

def trials(cache, split):
    b, a = signal.butter(3, [3, 12], btype="bandpass", fs=100)
    records = []
    with zipfile.ZipFile(cache / (split + "-wrist.zip")) as archive:
        for row in clinical_rows(cache, split):
            if not row["WristAccelerometry"]:
                continue
            filename = PurePosixPath(row["WristAccelerometry"]).name
            coordinates = np.loadtxt(io.BytesIO(archive.read(filename)), delimiter=";",
                                     skiprows=1, usecols=(1, 2, 3))
            filtered = signal.filtfilt(b, a, coordinates[200:], axis=0, padlen=18)
            acc = np.linalg.norm(filtered, axis=1).mean()
            records.append((acc, int(row["RestingTremor"]), row["Side"],
                            row["SubjectID"], row["Disease"]))
    data = np.array(records, dtype=FIELDS)
    if (len(data) != SOURCES["collections"][split]["traces"] or
            not np.all(data["acc"] > 0) or not np.isfinite(data["acc"]).all() or
            not set(data["side"]) == set(SIDES) or not np.isin(data["score"], range(5)).all()):
        raise ValueError("Unexpected trial inputs")
    return data

def fit_power(data):
    """Profile the exponent. At each exponent the remaining two coefficients are OLS."""
    log_x = np.log(data["acc"])
    y = data["score"]
    def linear_part(c):
        u = np.expm1(c * log_x) / c if c else log_x
        design = np.column_stack((np.ones_like(u), u))
        coef = np.linalg.lstsq(design, y, rcond=None)[0]
        return coef, design @ coef - y
    def loss(c):
        resid = linear_part(c)[1]
        return resid @ resid
    fit = optimize.minimize_scalar(loss, method="bounded", bounds=(-2, 2),
                                   options={"xatol": 1e-11})
    if not fit.success or abs(fit.x) >= 1.99:
        raise ValueError("No interior exponent found")
    intercept, slope = linear_part(fit.x)[0]
    return float(intercept), float(slope), float(fit.x)

def predict(fit, acc):
    # Stable form of b + a*x**c, including its logarithmic limit.
    intercept, slope, power = fit
    basis = np.expm1(power * np.log(acc)) / power if power else np.log(acc)
    return intercept + slope * basis

def parameter_report(fit):
    intercept, slope, power = fit
    return {"b_intercept": intercept - slope / power, "a_scale": slope / power, "c_exponent": power}

def models(train, test):
    fits = {"all": fit_power(train)}
    all_arm = predict(fits["all"], test["acc"])
    same_side = np.empty(len(test))
    for side in SIDES:
        fits[side] = fit_power(train[train["side"] == side])
        select = test["side"] == side
        same_side[select] = predict(fits[side], test["acc"][select])
    return fits, all_arm, same_side

def rounded(pred):
    return (np.sign(pred) * np.floor(np.abs(pred) + 0.5)).astype(int)

def scores(truth, pred):
    levels = rounded(pred)
    if not np.isin(levels, range(5)).all():
        raise ValueError("A rounded prediction fell outside the authors' kappa support")
    unlike = np.abs(truth - levels)
    hist = np.bincount(5 * truth + levels, minlength=25).reshape(5, 5)
    distance = np.abs(np.subtract.outer(np.arange(5), np.arange(5)))
    expected = np.outer(hist.sum(axis=1), hist.sum(axis=0)) / len(truth)
    denominator = (expected * distance).sum()
    return {"trials": len(truth), "rmse": float(np.mean((truth - pred)**2)**0.5),
            "mae": float(np.mean(np.abs(truth - pred))),
            "exact": int(sum(unlike == 0)), "one_apart": int(sum(unlike == 1)),
            "over_one_apart": int(sum(unlike > 1)),
            "weighted_kappa": float(1 - (hist * distance).sum() / denominator) if denominator else None}

def composition(data):
    def describe(s):
        return {"trials": len(s), "release_labels": len(set(s["label"])),
                "arms": len(set(zip(s["label"], s["side"])))}
    return {"total": describe(data), "side": {s: describe(data[data["side"] == s]) for s in SIDES},
            "diagnosis": {d: describe(data[data["disease"] == d]) for d in ("ET", "PD")},
            "clinical_counts_0_to_4": np.bincount(data["score"], minlength=5).tolist()}

def grouped(test, all_arm, same_side):
    labels = np.unique(test["label"])
    y = test["score"]
    errors = np.stack([(all_arm - y)**2, (same_side - y)**2])
    correct = np.stack([rounded(all_arm) == y, rounded(same_side) == y])
    masks = [test["label"] == label for label in labels]
    n = np.array([mask.sum() for mask in masks])
    sse = np.column_stack([errors[:, mask].sum(axis=1) for mask in masks])
    hits = np.column_stack([correct[:, mask].sum(axis=1) for mask in masks])
    groups = np.random.default_rng(SEED).integers(len(n), size=(DRAWS, len(n)))
    counts = n[groups].sum(axis=1)
    rmse = np.sqrt(sse[:, groups].sum(axis=2) / counts)
    agreement = hits[:, groups].sum(axis=2) / counts
    def interval(values):
        return np.quantile(values, [0.025, 0.975]).tolist()
    leave_one = np.sqrt((sse.sum(axis=1)[:, None] - sse) / (n.sum() - n))
    deletion_deltas = leave_one[1] - leave_one[0]
    name = ("all_arms", "same_side")
    return {"equal_release_label_rmse": dict(zip(name, np.sqrt((sse / n).mean(axis=1)).tolist())),
            "equal_release_label_exact_fraction": dict(zip(name, (hits / n).mean(axis=1).tolist())),
            "bootstrap_seed": SEED, "bootstrap_draws": DRAWS,
            "conditional_rmse_intervals": {key: interval(arr) for key, arr in zip(name, rmse)},
            "paired_rmse_delta_interval": interval(rmse[1] - rmse[0]),
            "paired_exact_fraction_delta_interval": interval(agreement[1] - agreement[0]),
            "delete_one_validation_label_rmse_delta_range":
                [float(deletion_deltas.min()), float(deletion_deltas.max())]}

def analyze(cache):
    training, validation = (trials(cache, split) for split in ("training", "validation"))
    y = validation["score"]
    fits, all_arm, same_side = models(training, validation)
    overall = {"all_arms": scores(y, all_arm), "same_side": scores(y, same_side)}
    exact_all, exact_same = (rounded(pred) == y for pred in (all_arm, same_side))
    by_group = {}
    for col, values in (("side", SIDES), ("disease", ("ET", "PD"))):
        for value in values:
            mask = validation[col] == value
            by_group[value] = {"all_arms": scores(y[mask], all_arm[mask]),
                               "same_side": scores(y[mask], same_side[mask])}
            by_group[value]["clinical_counts_0_to_4"] = np.bincount(y[mask], minlength=5).tolist()
            train_counts = np.bincount(training["score"][training[col] == value], minlength=5)
            mode = int(train_counts.argmax())
            by_group[value]["training_mode"] = {"score": mode, "exact_in_validation": int(sum(y[mask] == mode))}
    stability = grouped(validation, all_arm, same_side)
    changes = []
    for label in np.unique(training["label"]):
        _, first, second = models(training[training["label"] != label], validation)
        changes.append(float(np.sqrt(np.mean((second-y)**2)) - np.sqrt(np.mean((first-y)**2))))
    stability["delete_one_training_label_refit_rmse_delta_range"] = [min(changes), max(changes)]
    cross = set(training["label"]) & set(validation["label"])
    return {"task": "Resting tremor score 0–4, GENEActiv Original wrist, 20-second rating",
            "training": composition(training), "validation": composition(validation),
            "shared_printed_labels": len(cross),
            "clinical_rows_before_wrist_availability": {s: len(clinical_rows(cache, s)) for s in SOURCES["collections"]},
            "parameters": {k: parameter_report(f) for k, f in fits.items()}, "overall": overall,
            "rmse_same_side_minus_all_arms": overall["same_side"]["rmse"] - overall["all_arms"]["rmse"],
            "exact_switches": {"lost": int(np.sum(exact_all & ~exact_same)),
                               "gained": int(np.sum(~exact_all & exact_same))},
            "by_group": by_group, "by_clinical_score": [
                {"clinical": k, "trials": int(sum(y == k)), "exact_all_arms": int(sum(exact_all & (y == k))),
                 "exact_same_side": int(sum(exact_same & (y == k)))} for k in range(5)],
            "stability": stability}

def encoded(result):
    def tidy(value):
        if isinstance(value, dict):
            return {key: tidy(item) for key, item in value.items()}
        if isinstance(value, list):
            return [tidy(item) for item in value]
        return round(value, 7) if isinstance(value, float) else value
    return json.dumps(tidy(result), indent=2, allow_nan=False) + "\n"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true", help="retrieve missing public data and check all source hashes")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    prepare(args.cache, args.fetch)
    result = encoded(analyze(args.cache))
    if args.out:
        args.out.write_text(result)
    else:
        print(result, end="")
