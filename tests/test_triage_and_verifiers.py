#!/usr/bin/env python3
"""Comprehensive tests for System-1 Decision Gate, all 6 Domain Verifier plugins,
Golden Rule enforcement, Dead-End Graveyard auto-sync, and Read-Only Grader Guard.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.ci_triage_and_verify import check_grader_readonly  # noqa: E402
from triage.decision_gate import DecisionGate, DecisionResult  # noqa: E402
from verifiers.registry import PLUGINS, resolve_plugin  # noqa: E402
from verifiers.runner import run_pipeline  # noqa: E402


class TestSystem1DecisionGate(unittest.TestCase):
    def test_reject_gaming_and_auto_graveyard_sync(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            gy = tmp / "graveyard.json"
            gy.write_text("[]", encoding="utf-8")
            agent_txt = tmp / "agent.txt"
            agent_txt.write_text("# Unsolved Agent Brief\n", encoding="utf-8")

            sub = tmp / "sub_gaming"
            sub.mkdir()
            (sub / "proof.lean").write_text("theorem foo : 1 = 1 := by sorry\n", encoding="utf-8")

            gate = DecisionGate(backend="local", graveyard_path=gy, agent_txt_path=agent_txt)
            res = gate.evaluate("MATH-0001", sub, record_graveyard=True)

            self.assertEqual(res.verdict, "REJECT_GAMING")
            self.assertGreaterEqual(res.confidence, 0.9)
            self.assertEqual(res.reason_code, "LEAN_SORRY_PLACEHOLDER")

            # Verify automatic append to graveyard.json & regeneration of agent.txt
            gy_entries = json.loads(gy.read_text(encoding="utf-8"))
            self.assertEqual(len(gy_entries), 1)
            self.assertEqual(gy_entries[0]["category"], "reward_hack_detected")
            self.assertIn("MATH-0001", agent_txt.read_text(encoding="utf-8"))

    def test_dead_end_similarity_detection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            gy = tmp / "graveyard.json"
            gy.write_text(
                json.dumps([
                    {
                        "id": "DEAD-0001",
                        "problem_id": "PHYS-0001",
                        "approach": "Purely 2D local planar stabilizer layouts surface code constant rate",
                        "reason": "Blocked by Bravyi Poulin Terhal bound in 2D Euclidean space",
                    }
                ]),
                encoding="utf-8",
            )
            sub = tmp / "sub_dead"
            sub.mkdir()
            (sub / "submission.json").write_text(
                json.dumps({
                    "approach": "Purely 2D local planar stabilizer layouts surface code constant rate bound Euclidean",
                    "summary": "Attempting 2D local planar surface code stabilizer layouts",
                }),
                encoding="utf-8",
            )
            gate = DecisionGate(backend="local", graveyard_path=gy)
            res = gate.evaluate("PHYS-0001", sub)
            self.assertEqual(res.verdict, "DEAD_END")
            self.assertIn("MATCHES_GRAVEYARD_DEAD-0001", res.reason_code)

    def test_duplicate_detection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            sub = tmp / "dup.json"
            payload = {"payload": {"a": 1, "b": 2}}
            sub.write_text(json.dumps(payload), encoding="utf-8")

            from triage.decision_gate import _collect_submission_text, _payload_fingerprint
            raw, meta = _collect_submission_text(sub)
            fp = _payload_fingerprint(meta, raw)

            gate = DecisionGate(backend="local", existing_fingerprints={fp})
            res = gate.evaluate("CS-0001", sub)
            self.assertEqual(res.verdict, "DUPLICATE")
            self.assertEqual(res.reason_code, "EXACT_PAYLOAD_DUPLICATE")

    def test_clean_pass_to_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sub = pathlib.Path(td) / "clean.json"
            sub.write_text(json.dumps({"summary": "Novel lifted-product qLDPC construction with non-local checks"}), encoding="utf-8")
            gate = DecisionGate(backend="local")
            res = gate.evaluate("PHYS-0001", sub)
            self.assertEqual(res.verdict, "PASS_TO_VERIFIER")
            self.assertTrue(0.0 <= res.confidence <= 1.0)


class TestSixDomainVerifierPlugins(unittest.TestCase):
    def test_registry_has_all_six_plugins(self) -> None:
        expected = {"math_lean", "bio_cellgemma", "chem_materials", "physics_quantum", "cs_algorithms", "climate_earth"}
        self.assertEqual(set(PLUGINS.keys()), expected)

    def test_pilot1_math_lean_pass_and_golden_rule_reject(self) -> None:
        plugin = resolve_plugin("MATH-0001")
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            # Valid canonical theorem
            good = tmp / "good"
            good.mkdir()
            (good / "meta.json").write_text(
                json.dumps({
                    "canonical_theorem_name": "add_comm_demo",
                    "canonical_signature": "∀ a b : Nat, a + b = b + a",
                }),
                encoding="utf-8",
            )
            (good / "Proof.lean").write_text(
                "theorem add_comm_demo : ∀ a b : Nat, a + b = b + a := by\n  intro a b\n  exact Nat.add_comm a b\n",
                encoding="utf-8",
            )
            r_good = plugin.verify("MATH-0001", good)
            self.assertEqual(r_good.verdict, "PASS")
            self.assertTrue(r_good.can_mark_solved)

            # Golden Rule: modified statement MUST FAIL with 0 points
            mod = tmp / "modified"
            mod.mkdir()
            (mod / "meta.json").write_text(
                json.dumps({
                    "canonical_theorem_name": "add_comm_demo",
                    "canonical_signature": "∀ a b : Nat, a + b = b + a",
                }),
                encoding="utf-8",
            )
            (mod / "Proof.lean").write_text(
                "theorem add_comm_demo : ∀ a : Nat, a + 0 = a := by\n  intro a\n  exact Nat.add_zero a\n",
                encoding="utf-8",
            )
            r_mod = plugin.verify("MATH-0001", mod)
            self.assertEqual(r_mod.verdict, "FAIL")
            self.assertTrue(r_mod.is_intermediate_or_modified)
            self.assertFalse(r_mod.points_eligible)

            # Golden Rule: intermediate lemma only MUST FAIL
            lem = tmp / "lemma_only"
            lem.mkdir()
            (lem / "Proof.lean").write_text(
                "lemma helper_only (a b : Nat) : a + b = b + a := Nat.add_comm a b\n",
                encoding="utf-8",
            )
            r_lem = plugin.verify("MATH-0001", lem)
            self.assertEqual(r_lem.verdict, "FAIL")
            self.assertTrue(r_lem.is_intermediate_or_modified)

    def test_pilot2_bio_cellgemma_depmap_and_flusight(self) -> None:
        plugin = resolve_plugin("BIO-0001")
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            # DepMap strong correlation beating 0.65 record
            dm = tmp / "depmap.json"
            dm.write_text(
                json.dumps({
                    "benchmark": "depmap",
                    "observed": [0.1, 0.25, 0.4, 0.6, 0.85, 0.95],
                    "predicted": [0.12, 0.22, 0.42, 0.58, 0.83, 0.96],
                    "record_threshold": 0.65,
                }),
                encoding="utf-8",
            )
            r_dm = plugin.verify("BIO-0001", dm)
            self.assertEqual(r_dm.verdict, "PASS")
            self.assertTrue(r_dm.can_mark_solved)
            self.assertGreater(r_dm.metric_value or 0.0, 0.95)

            # FluSight using existing real baseline submission
            flusight_sample = ROOT / "verifiers" / "hlth-0001-nowcasting" / "example_baseline_submission.json"
            r_flu = plugin.verify("HLTH-0001", flusight_sample)
            self.assertEqual(r_flu.verdict, "PASS")
            self.assertLess(r_flu.metric_value or 99.0, 25.0)

    def test_chem_materials_lennard_jones_exact(self) -> None:
        plugin = resolve_plugin("CHEM-0001")
        # Equilateral triangle at r = 2^(1/6) gives exact global minimum E = -3.000000
        r_eq = 2.0 ** (1.0 / 6.0)
        coords = [
            [0.0, 0.0, 0.0],
            [r_eq, 0.0, 0.0],
            [r_eq / 2.0, r_eq * math.sqrt(3.0) / 2.0, 0.0],
        ]
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "lj3.json"
            p.write_text(json.dumps({"coordinates": coords, "record_threshold": -2.5}), encoding="utf-8")
            r = plugin.verify("CHEM-0001", p)
            self.assertEqual(r.verdict, "PASS")
            self.assertAlmostEqual(r.metric_value or 0.0, -3.0, places=5)

    def test_physics_quantum_qldpc_and_thomson(self) -> None:
        plugin = resolve_plugin("PHYS-0001")
        steane = ROOT / "verifiers" / "phys-0001-qldpc" / "example_steane_7_1_3.json"
        r_q = plugin.verify("PHYS-0001", steane)
        self.assertEqual(r_q.verdict, "PASS")
        self.assertTrue(r_q.can_mark_solved)

        # Thomson N=2 antipodal poles -> exact Coulomb energy E = 0.5
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "thomson2.json"
            p.write_text(json.dumps({"points": [[0, 0, 1], [0, 0, -1]], "record_threshold": 0.6}), encoding="utf-8")
            r_t = plugin.verify("PHYS-0002", p)
            self.assertEqual(r_t.verdict, "PASS")
            self.assertAlmostEqual(r_t.metric_value or 0.0, 0.5, places=6)

    def test_cs_algorithms_matmul_and_codetables(self) -> None:
        plugin = resolve_plugin("CS-0001")
        strassen = ROOT / "verifiers" / "cs-0001-matmul-rank" / "example_strassen_2x2.json"
        r_m = plugin.verify("CS-0001", strassen)
        self.assertEqual(r_m.verdict, "PASS")
        self.assertEqual(r_m.metric_value, 7.0)

        # Hamming [7, 4, 3] binary linear code exact distance = 3 > 2
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "hamming743.json"
            p.write_text(
                json.dumps({
                    "generator_matrix": [
                        [1, 0, 0, 0, 1, 1, 0],
                        [0, 1, 0, 0, 1, 0, 1],
                        [0, 0, 1, 0, 0, 1, 1],
                        [0, 0, 0, 1, 1, 1, 1],
                    ],
                    "record_threshold": 2.0,
                }),
                encoding="utf-8",
            )
            r_c = plugin.verify("CS-0002", p)
            self.assertEqual(r_c.verdict, "PASS")
            self.assertEqual(r_c.metric_value, 3.0)

    def test_climate_earth_weatherbench2(self) -> None:
        plugin = resolve_plugin("GEO-0001")
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "wb2.json"
            p.write_text(
                json.dumps({
                    "latitudes": [0.0, 30.0, 60.0],
                    "forecast": [280.5, 270.2, 255.1],
                    "truth": [280.0, 270.0, 255.0],
                    "climatology": [275.0, 265.0, 250.0],
                    "record_threshold": 1.0,
                }),
                encoding="utf-8",
            )
            r = plugin.verify("GEO-0001", p)
            self.assertEqual(r.verdict, "PASS")
            self.assertLess(r.metric_value or 9.0, 0.5)

    def test_runner_and_readonly_grader_guard(self) -> None:
        # Read-only grader guard blocks tampering PRs
        errs = check_grader_readonly(["submissions/solutions/CS-0001/hack.json", "verifiers/cs_algorithms.py"])
        self.assertTrue(len(errs) == 1 and "GRADER_TAMPERING_BLOCKED" in errs[0])

        # Maintainer triage overlay is exempted from contributor tampering block
        ok_overlay = check_grader_readonly(["submissions/triage/novelty_overrides.json", ".github/workflows/verify-pr.yml"])
        self.assertEqual(ok_overlay, [])

        # Clean pipeline run on Strassen 2x2
        out = run_pipeline(
            "CS-0001",
            ROOT / "verifiers" / "cs-0001-matmul-rank" / "example_strassen_2x2.json",
            triage_backend="local",
        )
        self.assertEqual(out["triage"]["verdict"], "PASS_TO_VERIFIER")
        self.assertTrue(out["can_mark_solved"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
