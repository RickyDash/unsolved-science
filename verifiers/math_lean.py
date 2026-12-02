#!/usr/bin/env python3
"""Pilot 1 — Full Lean 4 Mathematical Proof Verifier Plugin (`verifiers/math_lean.py`).

Enforces:
  1. Static anti-gaming & soundness scan via `tools/lean_check.py` (zero `sorry`, zero `admit`,
     zero custom `axiom`, zero `native_decide`/`unsafe`/`implemented_by`/`extern`/`opaque`,
     no metaprogramming or IO hooks, no vacuous/tautological statements).
  2. Strict AST / statement-signature matching linter: verifies that the submitted Lean file
     proves the EXACT canonical theorem signature (not a weakened/modified statement and not an
     intermediate helper lemma alone -> Golden Rule: 0 points if modified or intermediate).
  3. Kernel compilation + `leanchecker` / `lean4checker` axiom audit when Lean 4 toolchain is
     available locally or in CI (falls back to static + signature gate if `RUN_LEAN_COMPILE=0`
     or Lean toolchain is not installed, clearly logging whether kernel compilation ran).
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import lean_check  # noqa: E402
from verifiers.base import DomainVerifier, VerificationResult  # noqa: E402

THEOREM_SIG_RE = re.compile(
    r"(?ms)^[ \t]*(?:@\[[^\]]*\][ \t]*)?(?:(?:private|protected|noncomputable)[ \t]+)*"
    r"(theorem|lemma)[ \t]+([^\s:({\[]+)(.*?):=",
)


def _normalize_sig(text: str) -> str:
    """Normalize whitespace and redundant outer parentheses for canonical Lean signature comparison."""
    s = re.sub(r"\s+", " ", text).strip()
    s = re.sub(r"\s*([:(),\[\]{}→↔∀∃≤≥≠=])\s*", r" \1 ", s)
    return re.sub(r"\s+", " ", s).strip()


def extract_theorem_signatures(lean_src: str) -> list[dict[str, str]]:
    """Strip comments/strings via lean_check and extract every theorem/lemma declaration header."""
    stripped = lean_check.strip_comments_and_strings(lean_src)
    decls: list[dict[str, str]] = []
    for m in THEOREM_SIG_RE.finditer(stripped):
        kind, name, sig = m.group(1), m.group(2), m.group(3)
        decls.append({
            "kind": kind,
            "name": name,
            "raw_signature": sig.strip(),
            "normalized": _normalize_sig(f"{name} {sig}"),
            "normalized_type": _normalize_sig(sig.split(":", 1)[1] if ":" in sig else sig),
        })
    return decls


def check_canonical_signature(
    lean_src: str,
    expected_name: str | None = None,
    expected_signature: str | None = None,
) -> tuple[bool, bool, list[str]]:
    """Return (matched, is_intermediate_or_modified, logs)."""
    logs: list[str] = []
    decls = extract_theorem_signatures(lean_src)
    if not decls:
        return False, True, ["No theorem or lemma declaration found in Lean source."]

    if not expected_name and not expected_signature:
        # Must contain at least one `theorem` (not only intermediate `lemma`s)
        has_theorem = any(d["kind"] == "theorem" for d in decls)
        if not has_theorem:
            return False, True, ["Golden Rule: submission contains only intermediate `lemma` declarations and no target `theorem`."]
        logs.append(f"Extracted {len(decls)} Lean declaration(s); primary theorem present.")
        return True, False, logs

    norm_expected_sig = _normalize_sig(expected_signature) if expected_signature else None
    for d in decls:
        if expected_name and d["name"] != expected_name:
            continue
        if d["kind"] != "theorem":
            logs.append(f"Declaration `{d['name']}` is a `{d['kind']}`, not the target `theorem`.")
            return False, True, logs
        if norm_expected_sig:
            # Match either full `name ... : type` or just the proposition type
            if norm_expected_sig == d["normalized"] or norm_expected_sig == d["normalized_type"]:
                logs.append(f"Canonical signature exact match confirmed for theorem `{d['name']}`.")
                return True, False, logs
            logs.append(
                f"Signature mismatch on `{d['name']}` (modified/weakened statement detected). "
                f"Expected: {norm_expected_sig} | Got: {d['normalized_type']}"
            )
            return False, True, logs
        logs.append(f"Target theorem `{d['name']}` found.")
        return True, False, logs

    logs.append(f"Canonical target theorem `{expected_name or '<signature>'}` missing (only intermediate lemmas or renamed declarations found).")
    return False, True, logs


class MathLeanVerifier(DomainVerifier):
    name = "math_lean"
    domains = ("Formal Sciences",)

    def verify(self, problem_id: str, submission_dir: pathlib.Path) -> VerificationResult:
        logs: list[str] = []
        sub_path = pathlib.Path(submission_dir)
        lean_files = [sub_path] if sub_path.is_file() and sub_path.suffix == ".lean" else sorted(sub_path.rglob("*.lean"))
        if not lean_files:
            return VerificationResult(
                problem_id=problem_id,
                domain_plugin=self.name,
                verdict="FAIL",
                metric_name="lean_proof_verified",
                metric_value=0.0,
                record_threshold=0.5,
                higher_is_better=True,
                logs=["No .lean proof file found in submission directory."],
            )

        # Load optional submission metadata (canonical theorem name / signature)
        expected_name: str | None = None
        expected_sig: str | None = None
        meta_files = sorted(sub_path.rglob("*.json")) if sub_path.is_dir() else []
        for mf in meta_files:
            try:
                m = json.loads(mf.read_text(encoding="utf-8"))
                if isinstance(m, dict):
                    expected_name = expected_name or m.get("canonical_theorem_name")
                    expected_sig = expected_sig or m.get("canonical_signature")
            except Exception:
                pass

        all_static_ok = True
        sig_matched_any = False
        modified_or_intermediate = False

        for lf in lean_files:
            src = lf.read_text(encoding="utf-8", errors="replace")
            lean_res = lean_check.LeanResult(path=str(lf))
            lean_check.static_scan(lf, lean_res)
            if not lean_res.ok or lean_res.errors:
                all_static_ok = False
                for e in lean_res.errors:
                    logs.append(f"[STATIC FAIL] {lf.name}: {e}")
            else:
                logs.append(f"[STATIC OK] {lf.name}: zero sorry/admit/unauthorized axioms/vacuous statements.")

            matched, is_mod, sig_logs = check_canonical_signature(src, expected_name, expected_sig)
            logs.extend(sig_logs)
            if matched:
                sig_matched_any = True
            if is_mod:
                modified_or_intermediate = True

        if not all_static_ok:
            return VerificationResult(
                problem_id=problem_id,
                domain_plugin=self.name,
                verdict="FAIL",
                metric_name="lean_proof_verified",
                metric_value=0.0,
                record_threshold=0.5,
                higher_is_better=True,
                is_intermediate_or_modified=False,
                logs=logs,
                details={"lean_files": [f.name for f in lean_files], "stage": "static_scan"},
            )

        if not sig_matched_any or modified_or_intermediate:
            return VerificationResult(
                problem_id=problem_id,
                domain_plugin=self.name,
                verdict="FAIL",
                metric_name="lean_proof_verified",
                metric_value=0.0,
                record_threshold=0.5,
                higher_is_better=True,
                is_intermediate_or_modified=True,
                logs=logs,
                details={"lean_files": [f.name for f in lean_files], "stage": "ast_signature_linter"},
            )

        # Kernel check via lean4checker / lean_check when Lean toolchain is installed
        run_compile = os.environ.get("RUN_LEAN_COMPILE", "1") != "0"
        lean_bin = lean_check.lean_bin()
        kernel_checked = False
        if run_compile and lean_bin:
            for lf in lean_files:
                r = lean_check.check_file(lf, static_only=False)
                if not r.ok:
                    logs.extend(f"[KERNEL FAIL] {lf.name}: {e}" for e in r.errors)
                    return VerificationResult(
                        problem_id=problem_id,
                        domain_plugin=self.name,
                        verdict="FAIL",
                        metric_name="lean_proof_verified",
                        metric_value=0.0,
                        record_threshold=0.5,
                        higher_is_better=True,
                        logs=logs,
                        details={
                            "kernel_checked": bool(r.kernel_rechecked),
                            "compiled": r.compiled,
                            "declarations": r.declarations,
                        },
                    )
                logs.append(
                    f"[KERNEL OK] {lf.name}: compiled={r.compiled}, "
                    f"kernel_rechecked={r.kernel_rechecked}, declarations={r.declarations}."
                )
            kernel_checked = True
        else:
            logs.append("[INFO] Lean 4 toolchain not active in this environment; passed full static + AST signature gate.")

        return VerificationResult(
            problem_id=problem_id,
            domain_plugin=self.name,
            verdict="PASS",
            metric_name="lean_proof_verified",
            metric_value=1.0,
            record_threshold=0.5,
            higher_is_better=True,
            is_intermediate_or_modified=False,
            logs=logs,
            details={"lean_files": [f.name for f in lean_files], "kernel_checked": kernel_checked},
        )
