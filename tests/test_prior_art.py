#!/usr/bin/env python3
"""Offline unit tests for tools/prior_art.py (Pivot A1.2)."""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import prior_art as pa  # noqa: E402


class PriorArtTests(unittest.TestCase):
    def test_exact_local_index_hit_forces_needs_novelty_review(self) -> None:
        index = [
            {
                "source": "mathlib",
                "name": "Matrix.strassen_2x2_rank_le_7",
                "text": "2x2 matrix multiplication rank at most 7 over any ring",
                "url": "https://leanprover-community.github.io/mathlib4_docs/Matrix.html",
            }
        ]
        rep = pa.check_prior_art(
            "CS-0001",
            "Proves exact rank 7 decomposition for 2x2 matrix multiplication.",
            declared_class="new_result",
            theorem_names=["Matrix.strassen_2x2_rank_le_7"],
            problem={"id": "CS-0001", "title": "Matrix multiplication tensor rank", "statement": "Find minimal rank."},
            index_entries=index,
            online=False,
        )
        self.assertEqual(rep["action"], "needs-novelty-review")
        self.assertIn("needs-novelty-review", rep["labels"])
        self.assertFalse(rep["auto_mergeable"])
        self.assertTrue(rep["points_hold"])
        self.assertGreaterEqual(rep["strong_hit_count"], 1)

    def test_strassen_2x2_fixture_is_strong_hit(self) -> None:
        rep = pa.check_prior_art(
            "CS-0001",
            "Exact Strassen 2x2 matrix multiplication in 7 multiplications over Q.",
            declared_class="new_result",
            problem={"id": "CS-0001", "title": "Matrix multiplication rank", "statement": "Beat best known rank."},
            index_entries=[],
            online=False,
        )
        self.assertEqual(rep["action"], "needs-novelty-review")
        self.assertFalse(rep["auto_mergeable"])
        self.assertTrue(any("Strassen" in h["title"] for h in rep["hits"]))

    def test_form_21939_q1_fixture_has_no_strong_hit(self) -> None:
        sub_path = ROOT / "submissions" / "solutions" / "FORM-21939" / "unbowedgod-bus-arbitration-q1-lean4.json"
        pid, summary, _declared, thms = pa.extract_submission_inputs(sub_path)
        self.assertEqual(pid, "FORM-21939")
        # Evaluate against a clean offline local index with unrelated Mathlib lemmas
        index = [
            {
                "source": "mathlib",
                "name": "Nat.add_comm",
                "text": "Commutativity of natural number addition",
                "url": "https://leanprover-community.github.io/mathlib4_docs/",
            }
        ]
        rep = pa.check_prior_art(
            pid,
            summary,
            declared_class="new_result",
            theorem_names=thms,
            index_entries=index,
            online=False,
        )
        self.assertEqual(rep["status"], "no_strong_hit")
        self.assertEqual(rep["action"], "pass")
        self.assertEqual(rep["strong_hit_count"], 0)
        self.assertTrue(rep["auto_mergeable"])

    def test_api_timeout_degrades_to_unchecked_never_novel(self) -> None:
        def failing_fetcher(url: str, timeout: float) -> tuple[int, str]:
            raise TimeoutError(f"simulated timeout on {url}")

        rep = pa.check_prior_art(
            "MATH-99999",
            "Novel counterexample to an obscure combinatorial graph invariant inequality.",
            declared_class="new_result",
            problem={"id": "MATH-99999", "title": "Obscure combinatorial invariant", "statement": "Open question."},
            index_entries=[],
            online=True,
            fetcher=failing_fetcher,
            rate_limit_s=0.0,
        )
        self.assertEqual(rep["status"], "unchecked")
        self.assertEqual(rep["action"], "unchecked")
        self.assertNotEqual(rep["status"], "novel")
        self.assertTrue(len(rep["api_errors"]) >= 1)

    def test_card_source_answered_suggests_known_reformalization(self) -> None:
        rep = pa.check_prior_art(
            "FORM-20119",
            "Lean 4 formalization of the published answer to Question 9.1 in the source paper.",
            declared_class="new_result",
            problem={
                "id": "FORM-20119",
                "title": "Riordan involutions",
                "statement": "Open questions from Cheon and Kim.",
                "sources": ["https://doi.org/10.1000/example"],
            },
            index_entries=[],
            online=False,
        )
        self.assertEqual(rep["action"], "needs-novelty-review")
        self.assertEqual(rep["suggested_class"], "known_reformalization")
        self.assertFalse(rep["auto_mergeable"])

    def test_lower_declared_class_is_informational_only(self) -> None:
        rep = pa.check_prior_art(
            "CS-0001",
            "Exact Strassen 2x2 matrix multiplication in 7 multiplications over Q.",
            declared_class="reproduction",
            problem={"id": "CS-0001", "title": "Matrix multiplication rank", "statement": "Find minimal rank."},
            index_entries=[],
            online=False,
        )
        self.assertEqual(rep["action"], "informational")
        self.assertEqual(rep["labels"], [])

    def test_grokipedia_queried_before_wikipedia_fallback(self) -> None:
        called_urls: list[str] = []

        def mock_fetcher(url: str, timeout: float) -> tuple[int, str]:
            called_urls.append(url)
            if "grokipedia.com" in url:
                return 200, "<html><head><title>Cap Set Problem Bounds</title></head></html>"
            return 200, "{}"

        pa.check_prior_art(
            "MATH-10109",
            "Cap Set Problem Bounds",
            declared_class="new_result",
            problem={"id": "MATH-10109", "title": "Cap Set Problem Bounds", "statement": "Open problem."},
            index_entries=[],
            online=True,
            fetcher=mock_fetcher,
            rate_limit_s=0.0,
        )
        self.assertTrue(any("grokipedia.com" in u for u in called_urls))
        self.assertFalse(any("wikipedia.org" in u for u in called_urls))


if __name__ == "__main__":
    unittest.main(verbosity=2)
