#!/usr/bin/env python3
"""End-to-end test of the contributor pipeline (no network, leaves the repo unchanged).

Simulates a contributor PR: creates temporary submissions (valid and bogus), runs the CLI,
scripts/verify_submissions.py and scripts/build_community.py, checks that valid files are
credited on the leaderboard and dead ends reach the Graveyard, that bogus files are
rejected, then deletes every temporary file and rebuilds so the data files are
byte-identical to before.

  python tests/e2e_submission_pipeline.py
"""
from __future__ import annotations

import copy
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import submission_lib as sl  # noqa: E402
PY = sys.executable
SUB = ROOT / "submissions"
DATA = ROOT / "web" / "data"
TRACKED = [DATA / "leaderboard.json", DATA / "graveyard.json", DATA / "verified.json", DATA / "empirical_track.json"]
PASSED: list[str] = []
FAILED: list[str] = []


def check(cond: bool, label: str) -> None:
    (PASSED if cond else FAILED).append(label)
    print(("PASS " if cond else "FAIL ") + label, flush=True)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, *args], cwd=ROOT, capture_output=True, text=True)


def put(rel: str, obj) -> pathlib.Path:
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj, indent=2), encoding="utf-8")
    return p


def base(pid: str, ctype: str, handle: str, **extra) -> dict:
    d = {"schema_version": "1.0", "problem_id": pid, "contribution_type": ctype, "github_handle": handle,
         "models_or_engines": ["e2e-test-engine"], "summary": "Temporary end-to-end test submission, safe to delete.",
         "date": "2026-11-29"}
    d.update(extra)
    return d


def toric(L: int):
    n = 2 * L * L
    def e(i, j, d): return 2 * ((i % L) * L + (j % L)) + d
    HX, HZ = [], []
    for i in range(L):
        for j in range(L):
            v = [0] * n
            for q in (e(i, j, 0), e(i, j, 1), e(i - 1, j, 0), e(i, j - 1, 1)):
                v[q] = 1
            HX.append(v)
            z = [0] * n
            for q in (e(i, j, 0), e(i, j, 1), e(i + 1, j, 1), e(i, j + 1, 0)):
                z[q] = 1
            HZ.append(z)
    return HX, HZ


def cleanup(before_files: set[pathlib.Path], before_dirs: set[pathlib.Path]) -> None:
    for p in sorted({q for q in SUB.rglob("*") if q.is_file()} - before_files):
        p.unlink()
    for d in sorted({q for q in SUB.rglob("*") if q.is_dir()} - before_dirs, key=lambda x: len(x.parts), reverse=True):
        if not any(d.iterdir()):
            d.rmdir()


def main() -> int:
    backups = {p: p.read_bytes() for p in TRACKED}
    # Real contributor submissions may already exist (merged, or added by the PR under test):
    # measure the baseline first so the checks below only count the temporary e2e files.
    base_run = run("scripts/verify_submissions.py")
    m = re.search(r"Summary: (\d+) passed, (\d+) failed", base_run.stdout)
    base_passed, base_failed = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    run("scripts/build_community.py")
    baseline_built = {p: p.read_bytes() for p in TRACKED}
    before_files = {p for p in SUB.rglob("*") if p.is_file()}
    before_dirs = {p for p in SUB.rglob("*") if p.is_dir()}
    strassen = json.loads((ROOT / "verifiers/cs-0001-matmul-rank/example_strassen_2x2.json").read_text())
    hx, hz = toric(3)
    try:
        # ---------------- valid submissions -----------------------------------------
        put("submissions/solutions/CS-0001/e2e-alice-strassen-identity.json",
            base("CS-0001", "milestone", "e2e-alice", milestone_id="CS-0001.M2", payload=strassen))
        put("submissions/solutions/PHYS-0001/e2e-alice-toric-l3.json",
            base("PHYS-0001", "milestone", "e2e-alice", milestone_id="PHYS-0001.M1",
                 payload={"name": "toric L=3", "H_X": hx, "H_Z": hz, "max_weight_limit": 6, "claimed_distance": 3}))
        put("submissions/solutions/MAT-0001/artifacts/e2e-bob-proof/notes.md", "temporary proof notes\n")
        put("submissions/solutions/MAT-0001/e2e-bob-electrolyte-claim.json",
            base("MAT-0001", "solution", "e2e-bob", proof_file="artifacts/e2e-bob-proof/notes.md"))
        put("submissions/solutions/MAT-0001/artifacts/e2e-bob-lean/Proof.lean", "theorem e2e_ok : 1 + 1 = 2 := rfl\n")
        put("submissions/solutions/MAT-0001/e2e-bob-lean-solution.json",
            base("MAT-0001", "solution", "e2e-bob", proof_file="artifacts/e2e-bob-lean/Proof.lean"))
        cli_gy = run("tools/unsolved.py", "graveyard-add", "PHYS-0001", "--handle", "e2e-alice", "--model", "e2e-test-engine",
                     "--approach", "Temporary e2e approach: planar layout with constant rate",
                     "--reason", "Temporary e2e reason: blocked by the BPT bound k*d^2 = O(n) in 2D.",
                     "--category", "theoretical_barrier", "--slug", "e2e-planar")
        check(cli_gy.returncode == 0, "CLI graveyard-add writes a schema-valid dead end")
        cli_sa = run("tools/unsolved.py", "submit-init", "MAT-0001", "--type", "spec_audit", "--handle", "e2e-bob",
                     "--model", "e2e-test-engine", "--summary", "Temporary e2e spec audit, safe to delete.",
                     "--loophole", "Conductivity temperature is not pinned, so a hot measurement could pass.",
                     "--fix", "Require EIS at 25 C +/- 1 C with the cell geometry reported.", "--slug", "e2e-temp")
        check(cli_sa.returncode == 0, "CLI submit-init writes a schema-valid spec audit")
        cli_bad = run("tools/unsolved.py", "submit-init", "CS-0001", "--type", "solution", "--handle", "e2e-carol",
                      "--model", "x", "--slug", "e2e-todo")
        check(cli_bad.returncode == 1 and "TODO" in cli_bad.stdout, "CLI submit-init flags unfilled TODO fields")
        (ROOT / "submissions/solutions/CS-0001/e2e-carol-e2e-todo.json").unlink(missing_ok=True)

        ok_run = run("scripts/verify_submissions.py")
        print(ok_run.stdout)
        check(ok_run.returncode == 0, "verify_submissions.py passes on 6 valid submissions")
        check(f"Summary: {base_passed + 6} passed, {base_failed} failed" in ok_run.stdout, "all 6 valid submissions counted")
        check('"code_parameters": "[[18,2,3]]"' in ok_run.stdout and '"distance_status": "exact"' in ok_run.stdout,
              "PHYS-0001 verifier ran on the contributor payload and computed the exact distance")
        check('"record_status": "matches_best_known"' in ok_run.stdout, "CS-0001 verifier ran on the payload and compared to best known rank")

        # ---------------- build: credit + graveyard ---------------------------------
        b = run("scripts/build_community.py", "--strict")
        check(b.returncode == 0, "build_community.py --strict succeeds")
        lb = json.loads((DATA / "leaderboard.json").read_text())
        people = {c["handle"]: c for c in lb["contributors"]}
        check(people.get("e2e-alice", {}).get("points") == 0 + 150 + 20, "e2e-alice credited 170 pts (Strassen matches_best_known reproduction 0 + toric milestone 150 + dead end 20)")
        check(people.get("e2e-bob", {}).get("points") == 500 + 50, "e2e-bob credited 550 pts (machine-checked Lean solution + spec audit; unverified .md earns 0)")
        check(people.get("e2e-bob", {}).get("solved_count") == 1 and people.get("e2e-bob", {}).get("claimed_unverified_count") == 1,
              "e2e-bob has 1 verified solve and 1 unverified claim")
        real = [c for c in lb["contributors"] if not c.get("reference")]
        refs_last = all(c.get("reference") for c in lb["contributors"][len(real):])
        check(refs_last and lb["contributors"][-1]["reference"] is True
              and all(a["points"] >= b["points"] for a, b in zip(real, real[1:]))
              and real.index(people["e2e-bob"]) < real.index(people["e2e-alice"]),
              "contributors ranked by points, reference entries listed last and marked")
        certs = [v["certificate"] for v in people["e2e-alice"]["verified_baselines"]]
        check(all(len(c["payload_sha256"]) == 64 and "signature" not in c and c["signature_scheme"].startswith("none") for c in certs),
              "certificates are SHA-256 content hashes and honestly marked unsigned")
        check(lb["certificates"]["signed"] is False, "leaderboard does not claim Ed25519 without a key")
        gy = json.loads((DATA / "graveyard.json").read_text())
        check(any(g["id"] == "DEAD-PHYS-0001-e2e-alice-e2e-planar" and g["contributor"] == "e2e-alice" for g in gy),
              "dead end merged into web/data/graveyard.json")
        snap = (DATA / "leaderboard.json").read_bytes(), (DATA / "graveyard.json").read_bytes()
        run("scripts/build_community.py")
        check(snap == ((DATA / "leaderboard.json").read_bytes(), (DATA / "graveyard.json").read_bytes()),
              "build_community.py is idempotent (second run byte-identical)")

        # ---------------- bogus submissions must fail ------------------------------
        bad_strassen = copy.deepcopy(strassen)
        bad_strassen["U"][0][0][0] = 2
        hl = {"model_name": "copy-the-truth", "predictions": [
            {"week": f"2026-W0{i + 1}", "q05": y - 1, "q25": y, "median": y, "q75": y, "q95": y + 1}
            for i, y in enumerate([120, 148, 195, 260, 310, 285])]}
        audit = {"loophole": "x" * 25, "proposed_fix": "y" * 25}
        dead = {"approach": "a" * 20, "reason": "b" * 40}
        bogus = {
            "solution that does not beat the record": ("submissions/solutions/CS-0001/e2e-mallory-strassen-solution.json",
                base("CS-0001", "solution", "e2e-mallory", payload=strassen), "record_status='matches_best_known'"),
            "wrong decomposition rejected by verifier": ("submissions/solutions/CS-0001/e2e-mallory-broken.json",
                base("CS-0001", "milestone", "e2e-mallory", milestone_id="CS-0001.M2", payload=bad_strassen), "verifier rejected"),
            "unknown problem id": ("submissions/solutions/CS-9999/e2e-mallory-ghost.json",
                base("CS-9999", "spec_audit", "e2e-mallory", spec_issue=audit), "does not exist"),
            "schema: summary too short + unknown field": ("submissions/solutions/CS-0001/e2e-mallory-short.json",
                {**base("CS-0001", "spec_audit", "e2e-mallory", spec_issue=audit), "summary": "too short", "email": "x"}, "schema"),
            "file name does not match handle": ("submissions/solutions/CS-0001/someoneelse-thing.json",
                base("CS-0001", "spec_audit", "e2e-mallory", spec_issue=audit), "file name"),
            "folder does not match problem_id": ("submissions/solutions/PHYS-0001/e2e-mallory-wrongdir.json",
                base("CS-0001", "spec_audit", "e2e-mallory", spec_issue=audit), "folder"),
            "HLTH overfit to public truth": ("submissions/solutions/HLTH-0001/e2e-mallory-overfit.json",
                base("HLTH-0001", "milestone", "e2e-mallory", milestone_id="HLTH-0001.M1", payload=hl), "verifier rejected"),
            "PHYS claimed distance too high": ("submissions/solutions/PHYS-0001/e2e-mallory-d4.json",
                base("PHYS-0001", "milestone", "e2e-mallory", milestone_id="PHYS-0001.M1",
                     payload={"H_X": hx, "H_Z": hz, "claimed_distance": 4}), "verifier rejected"),
            "artifact path escapes artifacts/": ("submissions/solutions/CS-0001/e2e-mallory-escape.json",
                base("CS-0001", "milestone", "e2e-mallory", milestone_id="CS-0001.M2", artifact_file="artifacts/../../../README.md"), "inside"),
            "duplicate payload of another submission": ("submissions/solutions/CS-0001/e2e-trudy-copy.json",
                base("CS-0001", "milestone", "e2e-trudy", milestone_id="CS-0001.M2", payload=strassen), "duplicate"),
            "reserved handle": ("submissions/graveyard/PHYS-0001/reference-audit-fake.json",
                {k: v for k, v in base("PHYS-0001", "dead_end", "reference-audit", category="failed_attempt", **dead).items() if k != "summary"}, "reserved"),
            "dead end with invalid category": ("submissions/graveyard/PHYS-0001/e2e-mallory-badcat.json",
                {k: v for k, v in base("PHYS-0001", "dead_end", "e2e-mallory", category="vibes", **dead).items() if k != "summary"}, "category"),
            "milestone from another problem": ("submissions/solutions/CS-0001/e2e-mallory-wrongms.json",
                base("CS-0001", "milestone", "e2e-mallory", milestone_id="PHYS-0001.M1", payload=strassen), "belongs to"),
            "misplaced JSON outside a problem folder": ("submissions/solutions/e2e-mallory-loose.json",
                base("CS-0001", "spec_audit", "e2e-mallory"), "wrong location"),
            "invalid JSON": ("submissions/solutions/CS-0001/e2e-mallory-garbage.json", "{not json", "invalid JSON"),
        }
        for label, (relpath, obj, needle) in bogus.items():
            p = put(relpath, obj)
            r = run("scripts/verify_submissions.py", relpath)
            good = r.returncode == 1 and needle in r.stdout
            check(good, f"rejects: {label}")
            if not good:
                print(r.stdout)
            p.unlink()
        for relpath, obj, _ in list(bogus.values())[:3]:
            put(relpath, obj)
        full = run("scripts/verify_submissions.py")
        check(full.returncode == 1 and "3 failed" in full.stdout, "full-repo mode fails CI when any submission is bogus")
        strict = run("scripts/build_community.py", "--strict")
        check(strict.returncode == 1, "build_community.py --strict refuses to build with invalid submissions")
        for relpath, _, _ in list(bogus.values())[:3]:
            (ROOT / relpath).unlink()

        # ---------------- root artifacts/ must fail with a git mv hint --------------
        gy_rel = "submissions/graveyard/PHYS-0001/e2e-mallory-root-art.json"
        art_rel = "artifacts/e2e-mallory-script.py"
        put(gy_rel, {k: v for k, v in base("PHYS-0001", "dead_end", "e2e-mallory",
                                           category="failed_attempt", **dead).items() if k != "summary"})
        art_path = put(art_rel, "print('temporary e2e artifact')\n")
        try:
            layout = sl.check_artifact_layout([art_rel, gy_rel])
            check(len(layout) == 1 and not layout[0].ok, "layout check flags a repo-root artifacts/ file")
            dest = "submissions/graveyard/PHYS-0001/artifacts/e2e-mallory-script.py"
            err = layout[0].errors[0]
            check(dest in err and f"git mv {art_rel} {dest}" in err,
                  "layout error names the exact destination and a copy-paste git mv command")
            full = run("scripts/verify_submissions.py")
            check(full.returncode == 1 and art_rel in full.stdout and "git mv" in full.stdout,
                  "full-repo verify rejects a leftover root artifacts/ folder")
        finally:
            art_path.unlink(missing_ok=True)
            art_dir = ROOT / "artifacts"
            if art_dir.is_dir() and not any(art_dir.iterdir()):
                art_dir.rmdir()
            (ROOT / gy_rel).unlink(missing_ok=True)

        # ---------------- PR mode uses verifier from base ref -----------------------
        spec = importlib.util.spec_from_file_location("vs", ROOT / "scripts/verify_submissions.py")
        vs = importlib.util.module_from_spec(spec); spec.loader.exec_module(vs)
        real = ROOT / "verifiers/cs-0001-matmul-rank/verify.py"
        original = real.read_bytes()
        try:
            real.write_text("import sys,json\nprint(json.dumps({'record_status':'new_record'}))\nsys.exit(0)\n")
            resolver = vs.BaseRefVerifiers("HEAD")
            resolved = resolver("CS-0001")
            check(resolved is not None and resolved.read_bytes() != real.read_bytes(),
                  "PR mode runs the verifier from the base ref, not a tampered working copy")
        finally:
            real.write_bytes(original)

        # ---------------- CS-0001 record logic (in-process) -------------------------
        spec = importlib.util.spec_from_file_location("cs", real)
        cs = importlib.util.module_from_spec(spec); spec.loader.exec_module(cs)
        cs.BEST_KNOWN_RANK_Q[(2, 2, 2)] = {"rank": 8, "source": "test"}
        check(cs.verify_tensor_decomposition(strassen)[1]["record_status"] == "new_record", "CS-0001 reports new_record when rank beats the table")
        cs.BEST_KNOWN_RANK_Q[(2, 2, 2)] = {"rank": 6, "source": "test"}
        check(cs.verify_tensor_decomposition(strassen)[1]["record_status"] == "baseline_valid", "CS-0001 reports baseline_valid when above best known")
    finally:
        cleanup(before_files, before_dirs)
        run("scripts/build_community.py")
    check({p for p in SUB.rglob("*") if p.is_file()} == before_files, "temporary submission files removed")
    check(all(p.read_bytes() == baseline_built[p] for p in TRACKED),
          "rebuild after cleanup is byte-identical to the pre-test build (no e2e residue)")
    for p, data in backups.items():
        p.write_bytes(data)
    check(all(p.read_bytes() == backups[p] for p in TRACKED), "leaderboard.json and graveyard.json restored byte-identical")
    print(f"\n{len(PASSED)} passed, {len(FAILED)} failed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
