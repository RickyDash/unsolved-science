"""Patient-held-out validation of plasma concentration against measured touchscreen tapping."""

import argparse
import hashlib
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path

import numpy as np
from scipy.io import loadmat

COMMIT = "1ee59e380cd4605b0224619f940f44c26f41e8ec"
URL = f"https://codeload.github.com/ModelDBRepository/261624/zip/{COMMIT}"
ARCHIVE_SHA = "3e0a9192d12ae4f1fbbd43387df42e8949a5651dd1759d3b61b0359d1b07b33f"
TIMES = (15, 30, 45, 60, 75, 90, 120, 150, 180)
SEED = 250619
REPLICATES = 1999


def specimens(archive):
    """Read paired observed time series. The release also contains separate fitted model files."""
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("Unexpected source archive version")
    people = {}
    measured_file = re.compile(r"[^/]+/estimation/pazienteG([12])S(\d+)\.mat")
    with zipfile.ZipFile(archive) as source:
        for path in source.namelist():
            match = measured_file.fullmatch(path)
            if match is None:
                continue
            key = tuple(map(int, match.groups()))
            obj = loadmat(io.BytesIO(source.read(path)), squeeze_me=True)
            if any(len(np.unique(obj[k])) != len(obj[k]) for k in ("tfreq", "t_dop")):
                raise ValueError("Duplicate sample time")
            tapping = dict(zip(obj["tfreq"], obj["Tapping_f"], strict=True))
            plasma = dict(zip(obj["t_dop"], obj["y"], strict=True))
            if key in people or not np.isfinite(tapping[0]):
                raise ValueError("Duplicate participant or missing pre-dose reference")
            people[key] = tapping, plasma
    if len(people) != 26:
        raise ValueError("Unexpected participant count")
    return [people[key] for key in sorted(people)]


def make_rows(people, lag):
    records = []
    for tapping, plasma in people:
        rows = []
        for minute in TIMES:
            concentration = plasma.get(minute - lag, np.nan)
            response = tapping.get(minute, np.nan)
            if np.isfinite([concentration, response, plasma.get(minute, np.nan)]).all():
                rows.append((minute, tapping[0], concentration, response))
        if not rows:
            raise ValueError("No eligible paired measurements for participant")
        records.append(np.array(rows))
    return records


class HeldOutModel:
    """Cache each person's equally weighted least-squares contribution for repeated refits."""

    def __init__(self, records, times, include_plasma):
        self.design = []
        self.response = []
        for data in records:
            minute, baseline, plasma, response = data.T
            columns = [minute[:, None] == times, baseline[:, None] / 100]
            if include_plasma:
                columns.append(plasma[:, None])
            self.design.append(np.column_stack(columns))
            self.response.append(response)
        self.cross_products = np.stack([x.T @ x / len(x) for x in self.design])
        self.outcome_products = np.stack([
            x.T @ y / len(y) for x, y in zip(self.design, self.response, strict=True)
        ])
        self.outcome_squares = np.array([np.mean(y**2) for y in self.response])

    def predict_folds(self, weights):
        selected = np.flatnonzero(weights)
        # Remove every copy of the test subject before estimating their fold coefficients.
        all_xx = np.einsum("i,ijk->jk", weights, self.cross_products)
        all_xy = weights @ self.outcome_products
        fold_xx = all_xx - weights[selected, None, None] * self.cross_products[selected]
        fold_xy = all_xy - weights[selected, None] * self.outcome_products[selected]
        coeff = np.linalg.solve(fold_xx, fold_xy[:, :, None])[:, :, 0]
        return selected, coeff

    def mean_squares(self, weights):
        selected, coeff = self.predict_folds(weights)
        # E[(y - x b)^2] within each omitted participant.
        loss = (self.outcome_squares[selected]
                - 2 * np.einsum("ij,ij->i", coeff, self.outcome_products[selected])
                + np.einsum("ij,ijk,ik->i", coeff, self.cross_products[selected], coeff))
        return np.sqrt(np.average(loss, weights=weights[selected]))

    def observed_losses(self):
        selected, coefficients = self.predict_folds(np.ones(len(self.design)))
        residuals = [self.response[i] - self.design[i] @ coef
                     for i, coef in zip(selected, coefficients, strict=True)]
        return (np.array([np.mean(e**2) for e in residuals]),
                np.array([np.mean(np.abs(e)) for e in residuals]))


def compare(people, lag, resamples):
    records = make_rows(people, lag)
    time_data = np.concatenate([record[:, 0] for record in records])
    times, counts = np.unique(time_data, return_counts=True)
    models = [HeldOutModel(records, times, include_plasma=add) for add in (False, True)]
    (base_sq, base_abs), (with_sq, with_abs) = [m.observed_losses() for m in models]
    rmse_base, rmse_plasma = np.sqrt([base_sq.mean(), with_sq.mean()])
    changes = [models[0].mean_squares(w) - models[1].mean_squares(w) for w in resamples]
    return {
        "plasma_lag_minutes": lag,
        "participants": len(records),
        "observations": len(time_data),
        "by_time_minutes": {str(int(t)): int(n) for t, n in zip(times, counts, strict=True)},
        "paired_observations_per_participant_range": [min(map(len, records)), max(map(len, records))],
        "rmse_clock_and_baseline": round(float(rmse_base), 8),
        "rmse_adding_plasma": round(float(rmse_plasma), 8),
        "rmse_reduction": round(float(rmse_base - rmse_plasma), 8),
        "rmse_reduction_percentile_95": np.quantile(changes, [0.025, 0.975]).round(8).tolist(),
        "mae_clock_and_baseline": round(float(base_abs.mean()), 8),
        "mae_adding_plasma": round(float(with_abs.mean()), 8),
        "participants_with_lower_mse_adding_plasma": int((with_sq < base_sq).sum()),
    }


def analyze(path):
    people = specimens(path)
    n = len(people)
    resamples = np.random.default_rng(SEED).multinomial(n, np.full(n, 1/n), size=REPLICATES)
    return {
        "source_commit": COMMIT,
        "archive_sha256": ARCHIVE_SHA,
        "seed": SEED,
        "refitted_participant_bootstrap_replicates": REPLICATES,
        "primary": compare(people, 0, resamples),
        "earlier_plasma_sensitivity": compare(people, 30, resamples),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.fetch:
        subprocess.run(["curl", "-fLsS", "--retry", "2", "--max-time", "60",
                        URL, "-o", str(args.archive)], check=True)
    result = analyze(args.archive)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
