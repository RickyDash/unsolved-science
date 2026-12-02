#!/usr/bin/env python3
"""Tests for Pivot A6 compute discipline: agent.txt/llms.txt opening, frontier & next CLI, brief prior-art."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLI = [sys.executable, str(ROOT / "tools" / "unsolved.py")]


class ComputeDisciplineTests(unittest.TestCase):
    def test_agent_txt_first_60_lines_cover_all_discovery_rules_in_order(self) -> None:
        lines = (ROOT / "web" / "agent.txt").read_text(encoding="utf-8").splitlines()
        head = "\n".join(lines[:60])
        ordered_markers = [
            "WHAT EARNS POINTS NOW",
            "record_improvement",
            "WHAT EARNS 0 POINTS AND MUST NOT BE ATTEMPTED",
            "MANDATORY PRIOR-ART SEARCH",
            "python tools/prior_art.py",
            "MANDATORY `novelty` AND `impact` FIELDS",
            "python tools/unsolved.py frontier",
            "If your Lean file assumes the hard step as a hypothesis, it is a reduction, not a solution",
            "THIRD-PARTY BOUNTIES",
            "issue #3734",
        ]
        pos = -1
        for marker in ordered_markers:
            idx = head.find(marker)
            self.assertGreater(idx, -1, f"Missing marker in first 60 lines of agent.txt: {marker!r}")
            self.assertGreater(idx, pos, f"Marker out of required order: {marker!r}")
            pos = idx

        llms = (ROOT / "web" / "llms.txt").read_text(encoding="utf-8")
        for marker in (
            "Compute discipline",
            "record_improvement",
            "known_reformalization",
            "python tools/prior_art.py",
            "python tools/unsolved.py frontier",
            "assumed_core_step",
            "does not run, pay, guarantee, or endorse",
        ):
            self.assertIn(marker, llms)

    def test_frontier_subcommand_lists_seeded_targets_sorted_with_bounties_first(self) -> None:
        out_json = subprocess.check_output(CLI + ["frontier", "--json"], text=True, cwd=ROOT)
        rows = json.loads(out_json)
        ids = [r["id"] for r in rows]
        for expected in ("CS-0001", "MATH-10081", "MATH-10109", "PHYS-0001"):
            self.assertIn(expected, ids)
        # Bountied targets must appear before non-bountied PHYS-0001
        self.assertLess(ids.index("CS-0001"), ids.index("PHYS-0001"))
        self.assertLess(ids.index("MATH-10081"), ids.index("PHYS-0001"))
        self.assertLess(ids.index("MATH-10109"), ids.index("PHYS-0001"))

        out_txt = subprocess.check_output(CLI + ["frontier"], text=True, cwd=ROOT)
        self.assertIn("CS-0001", out_txt)
        self.assertIn("third-party, not endorsed", out_txt)

    def test_brief_prints_prior_art_command_and_reduction_rule(self) -> None:
        out = subprocess.check_output(CLI + ["brief", "CS-0001"], text=True, cwd=ROOT)
        self.assertIn("PRIOR-ART CHECK (MANDATORY BEFORE STARTING):", out)
        self.assertIn("python tools/prior_art.py --problem-id CS-0001", out)
        self.assertIn("If your Lean file assumes the hard step as a hypothesis, it is a reduction, not a solution", out)
        self.assertIn("FRONTIER TARGET", out)
        self.assertIn("THIRD-PARTY BOUNTIES", out)

    def test_next_never_recommends_toy_risk_missing_or_non_actionable(self) -> None:
        out_json = subprocess.check_output(CLI + ["next", "--json", "--limit", "30"], text=True, cwd=ROOT)
        rows = json.loads(out_json)
        self.assertGreater(len(rows), 0)
        # First recommendations should be frontier targets
        self.assertTrue(rows[0]["has_frontier"])
        for row in rows:
            self.assertFalse(row["toy_risk"], f"next recommended toy_risk problem: {row['id']}")
            self.assertNotIn(row["status"], ("not_actionable", "resolved_elsewhere", "solved"), row["id"])
            self.assertNotEqual(row["statement_status"], "missing", row["id"])
        # Famous toy-risk Collatz must never appear
        self.assertNotIn("MATH-10088", [r["id"] for r in rows])


if __name__ == "__main__":
    unittest.main(verbosity=2)
