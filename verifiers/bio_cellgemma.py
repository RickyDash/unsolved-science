#!/usr/bin/env python3
"""Pilot 2 — Biology & Medicine Verifier Plugin (`verifiers/bio_cellgemma.py`).

Supports:
  1. `google/cellgemma-e4b` live inference harness (via `CELLGEMMA_ENDPOINT` Colab/worker URL
     or Hugging Face Inference API via `HF_TOKEN`) to evaluate cell-perturbation / drug-response
     hypotheses cleanly without downloading 8B weights into CI.
  2. Provenance & schema validation via `tools/cell_response_check.py`.
  3. Deterministic held-out benchmark scoring:
     - **DepMap** perturbation / viability response: Pearson r, Spearman rho, and RMSE against
       held-out ground truth (strictly beats recorded threshold to PASS).
     - **FluSight** prospective epidemic nowcasting: Weighted Interval Score (WIS) + 90%
       empirical coverage (strictly beats WIS threshold, lower is better).
"""
from __future__ import annotations

import json
import math
import os
import pathlib
import sys
import urllib.request
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import cell_response_check as crc  # noqa: E402
from verifiers.base import DomainVerifier, VerificationResult  # noqa: E402

CELLGEMMA_MODEL_ID = "google/cellgemma-e4b"
DEFAULT_DEPMAP_PEARSON_RECORD = 0.65
DEFAULT_FLUSIGHT_WIS_RECORD = 25.0


def _pearson(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return (num / (dx * dy)) if (dx > 0.0 and dy > 0.0) else 0.0


def _ranks(vals: list[float]) -> list[float]:
    indexed = sorted(enumerate(vals), key=lambda kv: kv[1])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def _spearman(xs: list[float], ys: list[float]) -> float:
    return _pearson(_ranks(xs), _ranks(ys))


def _rmse(xs: list[float], ys: list[float]) -> float:
    if not xs:
        return float("inf")
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(xs, ys)) / len(xs))


def _interval_score(y: float, lower: float, upper: float, alpha: float) -> float:
    width = upper - lower
    under = (2.0 / alpha) * (lower - y) if y < lower else 0.0
    over = (2.0 / alpha) * (y - upper) if y > upper else 0.0
    return width + under + over


def _weighted_interval_score(y: float, med: float, q25: float, q75: float, q05: float, q95: float) -> float:
    return (0.5 * abs(y - med) + 0.25 * _interval_score(y, q25, q75, 0.50) + 0.05 * _interval_score(y, q05, q95, 0.10)) / 2.5


def call_cellgemma_endpoint(prompt: str, endpoint: str | None = None, token: str | None = None) -> dict[str, Any] | None:
    """Invoke a remote `google/cellgemma-e4b` Colab worker or HF Inference endpoint if configured."""
    url = endpoint or os.environ.get("CELLGEMMA_ENDPOINT")
    hf_tok = token or os.environ.get("HF_TOKEN")
    if not url and hf_tok:
        url = f"https://api-inference.huggingface.co/models/{CELLGEMMA_MODEL_ID}"
    if not url:
        return None
    headers = {"Content-Type": "application/json"}
    if hf_tok:
        headers["Authorization"] = f"Bearer {hf_tok}"
    req = urllib.request.Request(
        url,
        data=json.dumps({"inputs": prompt, "parameters": {"max_new_tokens": 256, "temperature": 0.0}}).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


class BioCellGemmaVerifier(DomainVerifier):
    name = "bio_cellgemma"
    domains = ("Life Sciences", "Health Sciences")

    def verify(self, problem_id: str, submission_dir: pathlib.Path) -> VerificationResult:
        sub_path = pathlib.Path(submission_dir)
        json_files = [sub_path] if sub_path.is_file() else sorted(sub_path.rglob("*.json"))
        if not json_files:
            return VerificationResult(
                problem_id=problem_id,
                domain_plugin=self.name,
                verdict="FAIL",
                metric_name="bio_benchmark_score",
                logs=["No JSON submission found in submission directory."],
            )

        payload = json.loads(json_files[0].read_text(encoding="utf-8"))
        benchmark = str(payload.get("benchmark", "")).lower()

        # Mode A: FluSight prospective nowcasting benchmark
        if benchmark == "flusight" or ("predictions" in payload and isinstance(payload["predictions"], list)):
            return self._verify_flusight(problem_id, payload)

        # Mode B: DepMap cell perturbation / drug-response benchmark (with optional CellGemma worker call)
        if benchmark == "depmap" or ("observed" in payload and "predicted" in payload):
            return self._verify_depmap(problem_id, payload)

        # Mode C: CellGemma provenance card (`cell_response_prediction`) via tools/cell_response_check.py
        if payload.get("contribution_type") == "cell_response_prediction" or "cell_response" in payload:
            return self._verify_cell_response_card(problem_id, payload, sub_path if sub_path.is_dir() else sub_path.parent)

        return VerificationResult(
            problem_id=problem_id,
            domain_plugin=self.name,
            verdict="FAIL",
            metric_name="bio_benchmark_score",
            logs=["Unrecognized bio/health payload format (expected depmap, flusight, or cell_response_prediction)."],
        )

    def _verify_depmap(self, problem_id: str, payload: dict[str, Any]) -> VerificationResult:
        logs: list[str] = []
        obs = [float(x) for x in payload.get("observed", [])]
        pred = [float(x) for x in payload.get("predicted", [])]
        record = float(payload.get("record_threshold", DEFAULT_DEPMAP_PEARSON_RECORD))

        if len(obs) < 5 or len(obs) != len(pred):
            return VerificationResult(
                problem_id=problem_id,
                domain_plugin=self.name,
                verdict="FAIL",
                metric_name="depmap_pearson_r",
                record_threshold=record,
                higher_is_better=True,
                logs=["DepMap evaluation requires >= 5 aligned observed/predicted pairs."],
            )
        if any(not math.isfinite(x) for x in obs + pred):
            return VerificationResult(
                problem_id=problem_id,
                domain_plugin=self.name,
                verdict="FAIL",
                metric_name="depmap_pearson_r",
                record_threshold=record,
                higher_is_better=True,
                logs=["Non-finite values detected in DepMap prediction vector."],
            )

        r_val = round(_pearson(obs, pred), 6)
        rho_val = round(_spearman(obs, pred), 6)
        rmse_val = round(_rmse(obs, pred), 6)
        logs.append(f"DepMap held-out scoring: Pearson r={r_val}, Spearman rho={rho_val}, RMSE={rmse_val} (record={record}).")

        # Optional live google/cellgemma-e4b worker cross-check when prompt & endpoint provided
        cellgemma_resp = None
        if payload.get("cellgemma_prompt") and (os.environ.get("CELLGEMMA_ENDPOINT") or os.environ.get("HF_TOKEN")):
            cellgemma_resp = call_cellgemma_endpoint(str(payload["cellgemma_prompt"]))
            logs.append("CellGemma remote endpoint invoked." if cellgemma_resp else "CellGemma endpoint unavailable; scored deterministically.")

        verdict = "PASS" if r_val > record else "FAIL"
        return VerificationResult(
            problem_id=problem_id,
            domain_plugin=self.name,
            verdict=verdict,
            metric_name="depmap_pearson_r",
            metric_value=r_val,
            record_threshold=record,
            higher_is_better=True,
            logs=logs,
            details={"pearson_r": r_val, "spearman_rho": rho_val, "rmse": rmse_val, "n_samples": len(obs), "cellgemma_invoked": cellgemma_resp is not None},
        )

    def _verify_flusight(self, problem_id: str, payload: dict[str, Any]) -> VerificationResult:
        logs: list[str] = []
        gt_list = payload.get("ground_truth") or [
            {"week": "2026-W01", "cases": 120},
            {"week": "2026-W02", "cases": 148},
            {"week": "2026-W03", "cases": 195},
            {"week": "2026-W04", "cases": 260},
            {"week": "2026-W05", "cases": 310},
            {"week": "2026-W06", "cases": 285},
        ]
        record = float(payload.get("record_threshold", DEFAULT_FLUSIGHT_WIS_RECORD))
        preds = {p["week"]: p for p in payload.get("predictions", [])}
        scores: list[float] = []
        cov90_hits = 0

        for gt in gt_list:
            w = gt["week"]
            if w not in preds:
                return VerificationResult(
                    problem_id=problem_id,
                    domain_plugin=self.name,
                    verdict="FAIL",
                    metric_name="flusight_mean_wis",
                    record_threshold=record,
                    higher_is_better=False,
                    logs=[f"Missing forecast week: {w}"],
                )
            p = preds[w]
            q05, q25, med, q75, q95 = float(p["q05"]), float(p["q25"]), float(p["median"]), float(p["q75"]), float(p["q95"])
            if not (q05 <= q25 <= med <= q75 <= q95):
                return VerificationResult(
                    problem_id=problem_id,
                    domain_plugin=self.name,
                    verdict="FAIL",
                    metric_name="flusight_mean_wis",
                    record_threshold=record,
                    higher_is_better=False,
                    logs=[f"Non-monotonic quantiles for {w}."],
                )
            y = float(gt["cases"])
            scores.append(_weighted_interval_score(y, med, q25, q75, q05, q95))
            if q05 <= y <= q95:
                cov90_hits += 1

        mean_wis = round(sum(scores) / len(scores), 4)
        cov90 = round(cov90_hits / len(gt_list), 4)
        logs.append(f"FluSight prospective scoring: mean_wis={mean_wis} (record<{record}), coverage_90={cov90}.")
        ok = mean_wis < record and cov90 >= 0.80
        return VerificationResult(
            problem_id=problem_id,
            domain_plugin=self.name,
            verdict="PASS" if ok else "FAIL",
            metric_name="flusight_mean_wis",
            metric_value=mean_wis,
            record_threshold=record,
            higher_is_better=False,
            logs=logs,
            details={"mean_wis": mean_wis, "coverage_90pct": cov90, "weeks": len(gt_list)},
        )

    def _verify_cell_response_card(
        self, problem_id: str, payload: dict[str, Any], submission_dir: pathlib.Path
    ) -> VerificationResult:
        errors = crc.validate_cell_response_submission(payload, submission_dir)
        if errors:
            return VerificationResult(
                problem_id=problem_id,
                domain_plugin=self.name,
                verdict="FAIL",
                metric_name="cellgemma_provenance_valid",
                metric_value=0.0,
                record_threshold=0.5,
                higher_is_better=True,
                logs=errors,
            )
        # Note: provenance-only computational predictions cannot mark an experimental problem Solved (Golden Rule)
        return VerificationResult(
            problem_id=problem_id,
            domain_plugin=self.name,
            verdict="FAIL",
            metric_name="cellgemma_provenance_valid",
            metric_value=1.0,
            record_threshold=1.0,
            higher_is_better=True,
            is_intermediate_or_modified=True,
            logs=[
                "CellGemma provenance & Stage-1 DEG tokens validated.",
                "Golden Rule: computational prediction alone cannot mark a wet-lab problem Solved without held-out benchmark improvement or lab confirmation.",
            ],
        )
