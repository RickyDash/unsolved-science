"""Forecast original aboveground stem persistence in held-out Kruger fires."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

MODELS = ("constant", "continuous", "onset_1m", "onset_2m")
PENALTY = 1e-8


def predictor(height, model):
    logh = np.log(height)
    if model == "continuous":
        return logh
    if model == "constant":
        return np.zeros_like(height)
    onset = {"onset_1m": 1, "onset_2m": 2}[model]
    return np.maximum(0, logh - np.log(onset))


def coefficients(x, y, fires):
    _, inverse, counts = np.unique(fires, return_inverse=True, return_counts=True)
    weight = 1.0 / (len(counts) * counts[inverse])
    mean = np.average(y, weights=weight)
    if not 0 < mean < 1:
        raise ValueError("A training fold lacks both fates.")
    start = np.array([logit(mean), 0.0])
    if np.ptp(x) == 0:
        return start

    def loss_gradient(par):
        z = par[0] + par[1] * x
        loss = np.dot(weight, np.logaddexp(0, z) - y * z) + PENALTY * par[1] ** 2 / 2
        residue = weight * (expit(z) - y)
        return loss, np.array([residue.sum(), residue @ x + PENALTY * par[1]])

    fit = minimize(loss_gradient, start, jac=True, method="L-BFGS-B",
                   bounds=[(None, None), (0.0, None)],
                   options={"ftol": 1e-15, "gtol": 2e-10, "maxiter": 500, "maxls": 80})
    gradient = loss_gradient(fit.x)[1]
    if fit.x[1] == 0 and gradient[1] > 0:
        gradient[1] = 0
    if not np.isfinite(fit.x).all() or np.max(np.abs(gradient)) > 1e-7:
        raise ValueError(f"Training score equations failed: {gradient}, {fit.message}")
    return fit.x


def write_csv(path, fields, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def fold_scores(rows, holdout, label):
    heights = np.array([float(r["height_m"]) for r in rows])
    y = np.array([int(r["stem_persisted"]) for r in rows])
    fires = np.array([int(r["fire"]) for r in rows])
    sites = np.array([r["landscape"] for r in rows])
    split = fires if holdout == "fire" else sites
    predictions = {}
    for model in MODELS:
        x = predictor(heights, model)
        p = np.full(len(rows), np.nan)
        for value in np.unique(split):
            test = split == value
            intercept, slope = coefficients(x[~test], y[~test], fires[~test])
            p[test] = expit(intercept + slope * x[test])
        if not np.isfinite(p).all():
            raise ValueError("Missing held-out probability.")
        predictions[model] = p

    by_fire = []
    for fire in np.unique(fires):
        idx = fires == fire
        observed = y[idx]
        scores = {mod: float(np.mean((observed - p[idx]) ** 2)) for mod, p in predictions.items()}
        by_fire.append(dict(scenario=label, fire=int(fire), landscape=sites[idx][0],
                            n=int(idx.sum()), stem_persisted=int(observed.sum()), **scores,
                            gain=scores["onset_2m"] - scores["continuous"]))
    gains = np.array([f["gain"] for f in by_fire])
    summary = {
        "records": len(rows), "fires": len(by_fire), "landscapes": len(set(sites)),
        "species": len({r["species"] for r in rows}),
        "equal_fire_brier": {m: float(np.mean([f[m] for f in by_fire])) for m in MODELS},
        "stem_weighted_brier": {m: float(np.mean((y - p) ** 2)) for m, p in predictions.items()},
        "onset_2m_minus_continuous": float(gains.mean()),
        "fire_gain_q25_median_q75": np.quantile(gains, [.25, .5, .75]).tolist(),
        "fires_favoring_continuous": int((gains > 0).sum()),
        "fires_tied": int((gains == 0).sum()),
        "landscape_mean_fire_gains": {
            site: float(np.mean([f["gain"] for f in by_fire if f["landscape"] == site]))
            for site in sorted(set(sites))
        },
    }
    return summary, by_fire, predictions


def run(path, out):
    with path.open(newline="") as handle:
        all_rows = list(csv.DictReader(handle))
    main = [row for row in all_rows if .5 <= float(row["height_m"]) <= 2.54]
    out.mkdir(parents=True, exist_ok=True)
    scenarios = (("primary", "fire", main), ("held_out_landscape", "landscape", main),
                 ("height_to_3_5m", "fire", all_rows))
    summary = {}
    by_fire = []
    for label, holdout, rows in scenarios:
        summary[label], detail, predictions = fold_scores(rows, holdout, label)
        by_fire.extend(detail)
        if label == "primary":
            forecasts = [dict(record=r["record"], fire=r["fire"],
                              **{m: format(predictions[m][i], ".12f") for m in MODELS})
                         for i, r in enumerate(rows)]
            write_csv(out / "forecasts.csv", ["record", "fire", *MODELS], forecasts)
    write_csv(out / "fire_scores.csv", list(by_fire[0]), by_fire)
    height = np.array([float(r["height_m"]) for r in main])
    y = np.array([int(r["stem_persisted"]) for r in main])
    fires = np.array([int(r["fire"]) for r in main])
    bands = np.searchsorted([1., 2.], height, side="right")
    summary["primary_bands"] = [
        dict(height_m=label, n=int((bands == i).sum()), persisted=int(y[bands == i].sum()),
             fraction=float(y[bands == i].mean()))
        for i, label in enumerate(("[0.5,1)", "[1,2)", "[2,2.54]"))
    ]
    summary["future_coefficients"] = {
        m: dict(zip(("intercept", "slope"), coefficients(predictor(height, m), y, fires).tolist()))
        for m in ("continuous", "onset_2m")
    }
    (out / "scores.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.records, args.output)
