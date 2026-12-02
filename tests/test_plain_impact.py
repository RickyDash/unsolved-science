#!/usr/bin/env python3
"""Unit tests for Block A4 plain-language impact schema, overclaim/readability checks, and display."""
from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_community as bc  # noqa: E402
import submission_lib as sl  # noqa: E402


def _valid_impact() -> dict:
    return {
        "what": "Finds a 4-task example where a published multicore bus timing test misses a deadline, and repairs the counting step.",
        "why_it_matters": "Helps embedded engineers avoid an unsound timing bound in real-time hardware.",
        "honest_size": "brick",
        "honest_size_reason": "Resolves one published open question with a verified counterexample, pending external review.",
        "if_scaled": "If extended to full multicore bus models, this could help build sound timing analyzers.",
        "limits": "Does not settle Q2 or provide a complete certified analyzer.",
    }


class PlainImpactTests(unittest.TestCase):
    def test_cutover_requires_impact_and_accepts_valid_plain_impact(self) -> None:
        pre = {"contribution_type": "solution", "date": "2026-11-30"}
        self.assertEqual(sl.check_impact_fields(pre), [])

        for ctype in ("solution", "milestone", "reduction", "cell_response_prediction"):
            missing = {"contribution_type": ctype, "date": sl.NOVELTY_CUTOVER_DATE}
            errs = sl.check_impact_fields(missing)
            self.assertTrue(any("impact" in e for e in errs), (ctype, errs))

        valid = {
            "contribution_type": "solution",
            "date": sl.NOVELTY_CUTOVER_DATE,
            "impact": _valid_impact(),
        }
        self.assertEqual(sl.check_impact_fields(valid), [])
        schema = sl.load_schema("submission.schema.json")
        sub = {
            "schema_version": "1.0",
            "problem_id": "FORM-21939",
            "contribution_type": "solution",
            "github_handle": "tester",
            "models_or_engines": ["lean4"],
            "summary": "Valid submission carrying both novelty and plain-language impact metadata.",
            "date": sl.NOVELTY_CUTOVER_DATE,
            "proof_file": "artifacts/p/Proof.lean",
            "novelty": {"class": "new_result", "claim_delta": "New counterexample to Q1.", "searched": ["arxiv"]},
            "impact": _valid_impact(),
        }
        self.assertEqual(sl.validate_schema(sub, schema), [])

    def test_rejects_overclaims_promise_phrasing_and_jargon(self) -> None:
        over = {
            "contribution_type": "solution",
            "date": sl.NOVELTY_CUTOVER_DATE,
            "impact": {
                **_valid_impact(),
                "what": "First ever breakthrough that completely solves the entire problem and cures disease.",
            },
        }
        errs = sl.check_impact_fields(over, tier_rank=1)
        self.assertTrue(any("overclaim" in e.lower() or "overstated" in e.lower() for e in errs), errs)

        promise = {
            "contribution_type": "solution",
            "date": sl.NOVELTY_CUTOVER_DATE,
            "impact": {
                **_valid_impact(),
                "if_scaled": "This will cure every embedded bug and guarantees that systems never fail.",
            },
        }
        errs_p = sl.check_impact_fields(promise)
        self.assertTrue(any("possibility" in e.lower() or "promise" in e.lower() for e in errs_p), errs_p)

        jargon = {
            "contribution_type": "solution",
            "date": sl.NOVELTY_CUTOVER_DATE,
            "impact": {
                **_valid_impact(),
                "what": "Pseudodifferential microlocal hyperbolicity compactification noncommutative cohomology electroencephalography.",
            },
        }
        errs_j = sl.check_impact_fields(jargon)
        self.assertTrue(any("jargon" in e.lower() for e in errs_j), errs_j)

    def test_overlay_backfills_three_drafted_examples_and_gates_landmark_until_t4(self) -> None:
        vf = bc.verified_showcase()
        by_path = {e["submission_path"]: e for e in vf["entries"]}
        for path, expected_size in (
            ("submissions/solutions/FORM-21939/unbowedgod-bus-arbitration-q1-lean4.json", "brick"),
            ("submissions/solutions/CS-0001/0jz-winograd-2x2-7m-15a.json", "ant"),
            ("submissions/solutions/HLTH-0001/darylmartis-hlth0001-solution-20261130.json", "ant"),
        ):
            e = by_path[path]
            self.assertIn("impact", e, path)
            self.assertEqual(e["impact"]["honest_size"], expected_size, path)
            self.assertEqual(e["impact"].get("author"), "maintainers (drafted)", path)
            self.assertEqual(sl.check_impact_fields({"contribution_type": "solution", "date": "2026-12-02", "impact": e["impact"]}), [])

    def test_ui_renders_plain_impact_and_honest_size_icons(self) -> None:
        app = (ROOT / "web" / "assets" / "app.js").read_text(encoding="utf-8")
        self.assertIn("HONEST_SIZE_META", app)
        self.assertIn("function vfImpactBlock(", app)
        for key in ("ant:", "brick:", "wall:", "landmark:"):
            self.assertIn(key, app, key)
        self.assertIn("Plain summary:", app)
        self.assertIn("If scaled:", app)
        self.assertIn("Limits:", app)


if __name__ == "__main__":
    unittest.main(verbosity=2)
