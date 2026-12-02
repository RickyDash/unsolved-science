#!/usr/bin/env python3
"""Tests for Block A2 reversible novelty relabeling overlay and /verified/ view."""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_community as bc  # noqa: E402
import submission_lib as sl  # noqa: E402


class NoveltyRelabelTests(unittest.TestCase):
    def test_overlay_validates_against_schema_and_all_paths_exist(self) -> None:
        schema = sl.load_schema("novelty-overrides.schema.json")
        raw = json.loads(sl.NOVELTY_OVERRIDES_PATH.read_text(encoding="utf-8"))
        errs = sl.validate_schema(raw, schema)
        self.assertEqual(errs, [], f"Overlay schema errors: {errs}")
        seen: set[str] = set()
        for row in raw["overrides"]:
            relp = row["submission_path"]
            self.assertNotIn(relp, seen, f"Duplicate submission_path in overlay: {relp}")
            seen.add(relp)
            self.assertTrue((ROOT / relp).is_file(), f"Missing target submission file: {relp}")

    def test_verified_showcase_keeps_all_130_and_moves_assumed_core_step_off_solutions(self) -> None:
        vf = bc.verified_showcase()
        self.assertEqual(vf["counts"]["total"], 130)
        by_path = {e["submission_path"]: e for e in vf["entries"]}

        # PHYS-0005 (#3672) and #3586 model tautologies must be assumed_core_step, 0 pts, off machine_checked_solution
        for path in (
            "submissions/solutions/PHYS-0005/nathanielshorb-sharp-spherical-wall-bound.json",
            "submissions/solutions/ARXC-30147/noeloo6-unit-radius-extrema.json",
            "submissions/solutions/ARXM-30144/noeloo6-four-dimensional-branching.json",
            "submissions/solutions/ARXC-30079/noeloo6-effective-midpoint-stumps.json",
        ):
            e = by_path[path]
            self.assertEqual(e["novelty_class"], "assumed_core_step", path)
            self.assertEqual(e["novelty_multiplier"], 0.0, path)
            self.assertNotEqual(e["evidence_level"], "machine_checked_solution", path)
            self.assertEqual(e.get("display_rung"), "checks a reduction only", path)

        # FORM-21939 leading candidate
        f = by_path["submissions/solutions/FORM-21939/unbowedgod-bus-arbitration-q1-lean4.json"]
        self.assertEqual(f["novelty_class"], "new_result")
        self.assertEqual(f["novelty_multiplier"], 1.0)
        self.assertGreaterEqual(vf["novelty_split"]["new_or_record"], 1)

    def test_verified_ui_defaults_to_new_or_record_with_plain_badges(self) -> None:
        app = (ROOT / "web" / "assets" / "app.js").read_text(encoding="utf-8")
        self.assertIn('vfNovelty: "discovery"', app)
        self.assertIn("New or record", app)
        self.assertIn("All machine-checked", app)
        for label in (
            "New result",
            "Beats the record",
            "Checks a disputed claim",
            "Small case",
            "Known result, re-checked",
            "Reproduction",
            "Assumes the hard step",
            "Checks a reduction only",
        ):
            self.assertIn(label, app, label)


if __name__ == "__main__":
    unittest.main(verbosity=2)
