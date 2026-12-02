#!/usr/bin/env python3
"""Machine frontier checker for Unsolved Science (Pivot A3.2).

Generalizes the `record_status` logic in `verifiers/cs-0001-matmul-rank/verify.py`:
given a verifier report and a problem's `frontier` block (or confirmed row in
`seed/frontier_targets.json` when present from Part B2), returns one of:
  - `new_record`          strictly beats `best_known` (ONLY path to `record_improvement`; never auto-merged)
  - `matches_best_known`  ties `best_known` (forces `reproduction`, 0 points)
  - `below_record`        valid, but worse than `best_known`
  - `no_frontier`         no frontier block or comparable metric available
"""
from __future__ import annotations

import argparse
import fractions
import json
import pathlib
import re
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import submission_lib as sl  # noqa: E402

FRONTIER_SEED_PATH = ROOT / "seed" / "frontier_targets.json"
FRONTIER_STATUSES = ("new_record", "matches_best_known", "below_record", "no_frontier")
_NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?(?:/\d+)?$")


def load_seed_frontiers(path: pathlib.Path | None = None) -> dict[str, dict[str, Any]]:
    """Load confirmed frontier targets from Part B2's `seed/frontier_targets.json` if present."""
    target = path or FRONTIER_SEED_PATH
    if not target.is_file():
        return {}
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    rows = raw.get("targets") if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if isinstance(row, dict) and row.get("problem_id") and isinstance(row.get("frontier"), dict):
            out[str(row["problem_id"]).upper()] = row["frontier"]
    return out


def _to_number(val: Any) -> fractions.Fraction | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, fractions.Fraction)):
        return fractions.Fraction(val)
    if isinstance(val, float):
        return fractions.Fraction(str(val))
    if isinstance(val, str):
        s = val.strip()
        if _NUM_RE.match(s):
            try:
                return fractions.Fraction(s)
            except ZeroDivisionError:
                return None
    return None


def _extract_report_value(report: dict[str, Any]) -> fractions.Fraction | None:
    for key in ("value", "rank", "bound", "score", "size", "distance", "metric_value"):
        num = _to_number(report.get(key))
        if num is not None:
            return num
    return None


def evaluate_frontier(
    report: dict[str, Any] | None,
    problem: dict[str, Any] | None,
    *,
    seed_frontiers: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare a verifier report against a problem's frontier target."""
    prob = problem if isinstance(problem, dict) else {}
    pid = str(prob.get("id") or (report or {}).get("problem_id") or "").upper()
    frontier = prob.get("frontier") if isinstance(prob.get("frontier"), dict) else None
    if frontier is None and pid:
        sf = seed_frontiers if seed_frontiers is not None else load_seed_frontiers()
        frontier = sf.get(pid)

    rep = report if isinstance(report, dict) else {}
    ver_status = str(rep.get("record_status") or "").strip()

    # 1. Reuse verifier-reported record_status directly when present (e.g. CS-0001)
    if ver_status == "new_record":
        return {
            "problem_id": pid,
            "status": "new_record",
            "forced_novelty_class": "record_improvement",
            "auto_mergeable": False,
            "reason": "Verifier reported record_status='new_record' (requires maintainer + external verification).",
        }
    if ver_status == "matches_best_known":
        return {
            "problem_id": pid,
            "status": "matches_best_known",
            "forced_novelty_class": "reproduction",
            "auto_mergeable": True,
            "reason": "Verifier reported record_status='matches_best_known' (forced to reproduction, 0 points).",
        }
    if ver_status == "baseline_valid":
        return {
            "problem_id": pid,
            "status": "below_record",
            "forced_novelty_class": None,
            "auto_mergeable": True,
            "reason": "Verifier reported record_status='baseline_valid' (worse than current best known).",
        }

    # 2. Otherwise compare numeric value against problem.frontier
    if not isinstance(frontier, dict):
        return {
            "problem_id": pid,
            "status": "no_frontier",
            "forced_novelty_class": None,
            "auto_mergeable": True,
            "reason": "No frontier record configured for this problem.",
        }

    direction = str(frontier.get("direction") or "").strip().lower()
    best_num = _to_number(frontier.get("best_known"))
    val_num = _extract_report_value(rep)
    if direction not in ("min", "max") or best_num is None or val_num is None:
        return {
            "problem_id": pid,
            "status": "no_frontier",
            "forced_novelty_class": None,
            "auto_mergeable": True,
            "reason": "Frontier or verifier report does not contain a directly comparable scalar value.",
        }

    if val_num == best_num:
        return {
            "problem_id": pid,
            "status": "matches_best_known",
            "forced_novelty_class": "reproduction",
            "auto_mergeable": True,
            "reason": f"Reported value {val_num} equals frontier best_known {best_num} (forced to reproduction, 0 points).",
        }
    is_better = (val_num < best_num) if direction == "min" else (val_num > best_num)
    if is_better:
        return {
            "problem_id": pid,
            "status": "new_record",
            "forced_novelty_class": "record_improvement",
            "auto_mergeable": False,
            "reason": f"Reported value {val_num} strictly beats frontier best_known {best_num} ({direction}); requires maintainer + external check.",
        }
    return {
        "problem_id": pid,
        "status": "below_record",
        "forced_novelty_class": None,
        "auto_mergeable": True,
        "reason": f"Reported value {val_num} is below frontier best_known {best_num} ({direction}).",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate a verifier JSON report against a problem's frontier record.")
    ap.add_argument("problem_id", help="Catalog problem id (e.g. CS-0001).")
    ap.add_argument("report_json", type=pathlib.Path, help="Path to verifier JSON report.")
    args = ap.parse_args(argv)
    prob = sl.catalog().get(args.problem_id.upper())
    rep = json.loads(args.report_json.read_text(encoding="utf-8"))
    out = evaluate_frontier(rep, prob)
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
