#!/usr/bin/env python3
"""Unit tests for Pivot A1 novelty schema, cutover enforcement, and re-weighted scoring."""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / ".github" / "scripts"))

import auto_merge_submissions as ams  # noqa: E402
import submission_lib as sl  # noqa: E402


class NoveltyScoringTests(unittest.TestCase):
    def test_tiers_json_contains_all_novelty_multipliers(self) -> None:
        mults = sl.load_novelty_multipliers()
        self.assertEqual(mults["record_improvement"], 1.5)
        self.assertEqual(mults["new_result"], 1.0)
        self.assertEqual(mults["contested_claim_check"], 0.8)
        self.assertEqual(mults["special_case"], 0.1)
        self.assertEqual(mults["reproduction"], 0.0)
        self.assertEqual(mults["known_reformalization"], 0.0)
        self.assertEqual(mults["assumed_core_step"], 0.0)
        self.assertEqual(mults["unlabeled"], 1.0)

    def test_multiplier_for_every_class_and_tier_composition(self) -> None:
        mults = sl.load_novelty_multipliers()
        # record_improvement requires machine new_record for 1.5x; self-declared caps to 1.0x
        self.assertEqual(
            sl.novelty_multiplier_for("record_improvement", report={"record_status": "new_record"}, multipliers=mults),
            1.5,
        )
        self.assertEqual(
            sl.novelty_multiplier_for("record_improvement", report=None, multipliers=mults),
            1.0,
        )
        # contested_claim_check requires contested_claim citation
        cc_data = {"novelty": {"contested_claim": {"ref": "https://arxiv.org/abs/2501.00001", "why_contested": "Disputed proof, no formalization."}}}
        self.assertEqual(sl.novelty_multiplier_for("contested_claim_check", data=cc_data, multipliers=mults), 0.8)
        self.assertEqual(sl.novelty_multiplier_for("contested_claim_check", data={}, multipliers=mults), 0.0)

        # zero-point classes
        for zero_cls in ("reproduction", "known_reformalization", "assumed_core_step"):
            self.assertEqual(sl.novelty_multiplier_for(zero_cls, multipliers=mults), 0.0, zero_cls)

        # Tier x novelty composition (e.g. T2 1.5x * record_improvement 1.5x * 500 = 1125)
        base = sl.POINTS["solution"]
        tier_t2 = 1.5
        nov_rec = sl.novelty_multiplier_for("record_improvement", report={"record_status": "new_record"}, multipliers=mults)
        self.assertEqual(round(base * tier_t2 * nov_rec), 1125)

    def test_special_case_drops_to_zero_when_toy_risk_or_already_known(self) -> None:
        mults = sl.load_novelty_multipliers()
        # Ordinary special_case -> 0.1
        self.assertEqual(sl.novelty_multiplier_for("special_case", data={}, problem={"id": "MATH-1"}, multipliers=mults), 0.1)
        # Problem with toy_risk: true and no new_record -> 0.0
        self.assertEqual(
            sl.novelty_multiplier_for("special_case", data={}, problem={"id": "MATH-0001", "toy_risk": True}, multipliers=mults),
            0.0,
        )
        # Already in literature (prior_art same_result) -> 0.0
        known_data = {"novelty": {"prior_art": [{"source": "arxiv", "ref": "https://arxiv.org/abs/1234.5678", "relation": "same_result"}]}}
        self.assertEqual(sl.novelty_multiplier_for("special_case", data=known_data, multipliers=mults), 0.0)

    def test_matches_best_known_forces_reproduction_and_rejects_new_result(self) -> None:
        data = {
            "contribution_type": "milestone",
            "date": "2026-12-02",
            "novelty": {
                "class": "new_result",
                "claim_delta": "Claims rank-7 2x2 matrix multiplication is new.",
                "searched": ["arxiv"],
            },
        }
        report = {"record_status": "matches_best_known"}
        self.assertEqual(sl.resolve_novelty_class(data, report=report), "reproduction")
        errs = sl.check_novelty_fields(data, report=report)
        self.assertTrue(any("matches_best_known" in e for e in errs), errs)

    def test_cutover_requires_novelty_after_date_and_allows_pre_cutover(self) -> None:
        pre = {"contribution_type": "solution", "date": "2026-11-30"}
        self.assertEqual(sl.check_novelty_fields(pre), [])

        post_missing = {"contribution_type": "solution", "date": sl.NOVELTY_CUTOVER_DATE}
        errs = sl.check_novelty_fields(post_missing)
        self.assertTrue(any("novelty" in e for e in errs), errs)

        post_valid = {
            "contribution_type": "solution",
            "date": sl.NOVELTY_CUTOVER_DATE,
            "novelty": {
                "class": "new_result",
                "claim_delta": "Constructs an explicit counterexample not present in prior literature.",
                "searched": ["mathlib", "arxiv", "openalex"],
            },
        }
        self.assertEqual(sl.check_novelty_fields(post_valid), [])

    def test_auto_merge_blocks_needs_novelty_review_and_record_improvement(self) -> None:
        dec_label = ams.evaluate_pr_state({"state": "open", "labels": [{"name": "needs-novelty-review"}]})
        self.assertFalse(dec_label.eligible)
        self.assertIn("needs-novelty-review", dec_label.reason)

        sub = json.dumps({
            "contribution_type": "solution",
            "novelty": {"class": "record_improvement", "searched": ["arxiv"]},
        })
        dec_rec = ams.evaluate_contribution_types([({"filename": "submissions/solutions/CS-0001/a-b.json"}, sub)])
        self.assertFalse(dec_rec.eligible)
        self.assertIn("record_improvement", dec_rec.reason)

    def test_schema_validates_novelty_and_assumed_core_step_triage(self) -> None:
        schema = sl.load_schema("submission.schema.json")
        sub = {
            "schema_version": "1.0",
            "problem_id": "FORM-21939",
            "contribution_type": "solution",
            "github_handle": "tester",
            "models_or_engines": ["lean4"],
            "summary": "Valid schema test submission with novelty metadata included.",
            "date": "2026-12-02",
            "proof_file": "artifacts/p/Proof.lean",
            "novelty": {
                "class": "contested_claim_check",
                "claim_delta": "Independently verifies a disputed recent preprint claim with no prior formalization.",
                "searched": ["mathlib", "afp", "arxiv"],
                "prior_art": [{"source": "arxiv", "ref": "https://arxiv.org/abs/2501.00001", "relation": "related"}],
                "contested_claim": {
                    "ref": "https://arxiv.org/abs/2501.00001",
                    "why_contested": "Published as preprint with disputed Lemma 3 and no existing Lean formalization.",
                },
            },
            "triage": {
                "status": "assumed_core_step",
                "reason": "Test that assumed_core_step is accepted in triage.status vocabulary.",
                "source": "issue #3586",
            },
        }
        self.assertEqual(sl.validate_schema(sub, schema), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
