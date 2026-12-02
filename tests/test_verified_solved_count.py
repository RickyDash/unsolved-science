#!/usr/bin/env python3
"""Tests that progress.solved and 500-point credit require a passing machine check (audit #2 / B-01)."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))
import build_community as bc  # noqa: E402
import submission_lib as sl  # noqa: E402


class VerifiedSolvedCountTests(unittest.TestCase):
    def _make_result(self, rel_path: str, pid: str, handle: str, proof_file: str | None = None,
                     report: dict | None = None) -> sl.Result:
        data = {
            "problem_id": pid,
            "contribution_type": "solution",
            "github_handle": handle,
            "models_or_engines": ["test"],
            "summary": "Test solution claim for verified-solved accounting.",
            "date": "2026-11-30",
        }
        if proof_file:
            data["proof_file"] = proof_file
        return sl.Result(
            path=rel_path,
            data=data,
            verifier_report=report,
            submission_sha256="a" * 64,
        )

    def test_unverified_solutions_go_to_claimed_unverified_and_earn_zero_points(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / "submissions" / "solutions") as td:
            td_path = pathlib.Path(td)
            art = td_path / "artifacts"
            art.mkdir()
            (art / "notes.md").write_text("informal proof\n", encoding="utf-8")
            (art / "script.py").write_text("print('ok')\n", encoding="utf-8")
            (art / "prog.cpp").write_text("int main(){return 0;}\n", encoding="utf-8")
            (art / "Proof.lean").write_text("theorem ok : 1 + 1 = 2 := rfl\n", encoding="utf-8")
            rel_dir = td_path.relative_to(ROOT).as_posix()

            r_md = self._make_result(f"{rel_dir}/u1-md.json", "MATH-10001", "u1", "artifacts/notes.md")
            r_py = self._make_result(f"{rel_dir}/u2-py.json", "MATH-10002", "u2", "artifacts/script.py")
            r_cpp = self._make_result(f"{rel_dir}/u3-cpp.json", "MATH-10003", "u3", "artifacts/prog.cpp")
            r_none = self._make_result(f"{rel_dir}/u4-none.json", "MATH-10004", "u4", None)
            r_lean = self._make_result(f"{rel_dir}/u5-lean.json", "MATH-10005", "u5", "artifacts/Proof.lean")
            r_ver = self._make_result(
                f"{rel_dir}/u6-ver.json", "CS-0001", "u6", None,
                report={"adapter": "exact_numeric_verifier", "record_status": "new_record"},
            )

            valid = [r_md, r_py, r_cpp, r_none, r_lean, r_ver]
            prog = bc.progress_summary(valid, [])
            self.assertEqual(prog["solved"], 2)
            self.assertEqual(prog["verified_solutions"], 2)
            self.assertEqual(prog["claimed_unverified"], 4)
            self.assertEqual(prog["claimed_unverified_submissions"], 4)

            people = {c["handle"]: c for c in bc.contributor_entries(valid, bc.Signer())}
            for h in ("u1", "u2", "u3", "u4"):
                self.assertEqual(people[h]["points"], 0, h)
                self.assertEqual(people[h]["solved_count"], 0, h)
                self.assertEqual(people[h]["claimed_unverified_count"], 1, h)
            # u5 is a verified Lean solution (1.0x -> 500 pts); u6 carries
            # record_status="new_record" -> record_improvement (1.5x -> 750 pts).
            expected_pts = {"u5": 500, "u6": 750}
            for h, pts in expected_pts.items():
                self.assertEqual(people[h]["points"], pts, h)
                self.assertEqual(people[h]["solved_count"], 1, h)
                self.assertEqual(people[h]["claimed_unverified_count"], 0, h)


if __name__ == "__main__":
    unittest.main(verbosity=2)
