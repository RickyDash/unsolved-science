#!/usr/bin/env python3
"""Climate & Earth Sciences Verifier Plugin (`verifiers/climate_earth.py`).

Implements standard **WeatherBench 2** deterministic forecast evaluation metrics:
  - Latitude-weighted RMSE (cos(lat) area weighting, lower is better)
  - Latitude-weighted Anomaly Correlation Coefficient (ACC, when climatology is supplied)
"""
from __future__ import annotations

import json
import math
import pathlib
from typing import Any

from verifiers.base import DomainVerifier, VerificationResult


def latitude_weighted_rmse(
    latitudes_deg: list[float],
    forecast: list[float],
    truth: list[float],
) -> float:
    weights = [max(0.0, math.cos(math.radians(lat))) for lat in latitudes_deg]
    w_sum = sum(weights)
    if w_sum <= 0.0:
        raise ValueError("Sum of latitude weights must be positive.")
    mse = sum(w * ((f - y) ** 2) for w, f, y in zip(weights, forecast, truth)) / w_sum
    return round(math.sqrt(mse), 6)


def latitude_weighted_acc(
    latitudes_deg: list[float],
    forecast: list[float],
    truth: list[float],
    climatology: list[float],
) -> float:
    weights = [max(0.0, math.cos(math.radians(lat))) for lat in latitudes_deg]
    fa = [f - c for f, c in zip(forecast, climatology)]
    ta = [y - c for y, c in zip(truth, climatology)]
    num = sum(w * a * b for w, a, b in zip(weights, fa, ta))
    den = math.sqrt(sum(w * a * a for w, a in zip(weights, fa)) * sum(w * b * b for w, b in zip(weights, ta)))
    return round(num / den, 6) if den > 0.0 else 0.0


class ClimateEarthVerifier(DomainVerifier):
    name = "climate_earth"
    domains = ("Physical Sciences",)

    def verify(self, problem_id: str, submission_dir: pathlib.Path) -> VerificationResult:
        sub_path = pathlib.Path(submission_dir)
        json_files = [sub_path] if sub_path.is_file() else sorted(sub_path.rglob("*.json"))
        if not json_files:
            return VerificationResult(problem_id, self.name, "FAIL", "weatherbench2_lat_rmse", higher_is_better=False, logs=["No JSON forecast submission found."])
        payload: dict[str, Any] = json.loads(json_files[0].read_text(encoding="utf-8"))

        lats = [float(x) for x in payload.get("latitudes", [])]
        fc = [float(x) for x in payload.get("forecast", [])]
        gt = [float(x) for x in payload.get("truth", [])]
        if not lats or not (len(lats) == len(fc) == len(gt)):
            return VerificationResult(
                problem_id=problem_id,
                domain_plugin=self.name,
                verdict="FAIL",
                metric_name="weatherbench2_lat_rmse",
                higher_is_better=False,
                logs=["WeatherBench 2 requires equal-length `latitudes`, `forecast`, and `truth` arrays."],
            )
        if any(not math.isfinite(x) for x in lats + fc + gt):
            return VerificationResult(problem_id, self.name, "FAIL", "weatherbench2_lat_rmse", higher_is_better=False, logs=["Non-finite values in forecast arrays."])

        rmse = latitude_weighted_rmse(lats, fc, gt)
        acc = None
        if "climatology" in payload and len(payload["climatology"]) == len(lats):
            acc = latitude_weighted_acc(lats, fc, gt, [float(x) for x in payload["climatology"]])

        record = float(payload.get("record_threshold", rmse + 1.0))
        ok = rmse < record
        logs = [f"WeatherBench 2 evaluation: lat_weighted_rmse={rmse} (record<{record})" + (f", ACC={acc}" if acc is not None else "")]
        return VerificationResult(
            problem_id=problem_id,
            domain_plugin=self.name,
            verdict="PASS" if ok else "FAIL",
            metric_name="weatherbench2_lat_rmse",
            metric_value=rmse,
            record_threshold=record,
            higher_is_better=False,
            logs=logs,
            details={"lat_weighted_rmse": rmse, "acc": acc, "n_grid_points": len(lats)},
        )
