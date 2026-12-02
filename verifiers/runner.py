#!/usr/bin/env python3
"""Unified Triage + Domain Verifier Runner with Hard Timeout & Golden Rule Enforcement.

Pipeline:
  1. System-1 Decision Gate (`triage/decision_gate.py`) -> PASS_TO_VERIFIER | REJECT_GAMING | DUPLICATE | DEAD_END
  2. Dispatch to matching domain verifier plugin (`verifiers/registry.py`) under a hard timeout
  3. Enforce Golden Rule: 0 points for intermediate lemmas or modified statements; a problem
     transitions to `solved` ONLY when `verdict == "PASS"` AND `strictly_beats_record == True`.

Usage:
  python verifiers/runner.py --problem-id CS-0001 --submission-dir verifiers/cs-0001-matmul-rank/example_strassen_2x2.json
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from triage.decision_gate import DecisionGate  # noqa: E402
from verifiers.base import VerificationResult  # noqa: E402
from verifiers.registry import PLUGINS, resolve_plugin  # noqa: E402


def run_pipeline(
    problem_id: str,
    submission_dir: pathlib.Path,
    plugin_override: str | None = None,
    triage_backend: str | None = None,
    record_graveyard: bool = False,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    gate = DecisionGate(backend=triage_backend)
    decision = gate.evaluate(problem_id=problem_id, submission_dir=submission_dir, record_graveyard=record_graveyard)
    if decision.verdict != "PASS_TO_VERIFIER":
        return {
            "stage": "triage",
            "triage": decision.to_dict(),
            "verification": None,
            "can_mark_solved": False,
            "points_eligible": False,
        }

    plugin = resolve_plugin(problem_id, plugin_override=plugin_override)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        fut = pool.submit(plugin.verify, problem_id, submission_dir)
        try:
            ver_res: VerificationResult = fut.result(timeout=timeout_seconds)
        except concurrent.futures.TimeoutError:
            ver_res = VerificationResult(
                problem_id=problem_id,
                domain_plugin=plugin.name,
                verdict="FAIL",
                metric_name="timeout",
                logs=[f"Hard timeout exceeded ({timeout_seconds}s) in plugin `{plugin.name}`."],
            )

    return {
        "stage": "verified",
        "triage": decision.to_dict(),
        "verification": ver_res.to_dict(),
        "can_mark_solved": ver_res.can_mark_solved,
        "points_eligible": ver_res.points_eligible,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Unsolved Science Universal Triage + Verifier Runner")
    parser.add_argument("--problem-id", required=True)
    parser.add_argument("--submission-dir", required=True)
    parser.add_argument("--plugin", default=None, choices=sorted(PLUGINS.keys()))
    parser.add_argument("--backend", default=None, choices=["hf", "jev", "local"])
    parser.add_argument("--record-graveyard", action="store_true")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args(argv)

    out = run_pipeline(
        problem_id=args.problem_id,
        submission_dir=pathlib.Path(args.submission_dir),
        plugin_override=args.plugin,
        triage_backend=args.backend,
        record_graveyard=args.record_graveyard,
        timeout_seconds=args.timeout,
    )
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out["can_mark_solved"] else 1


if __name__ == "__main__":
    sys.exit(main())
