#!/usr/bin/env python3
"""Offline unit tests for the Nightly ArXiv Invariant Hunter (no network required)."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import arxiv_invariant_hunter as hunter  # noqa: E402

REF_NOW = dt.datetime(2026, 12, 2, 4, 0, 0, tzinfo=dt.timezone.utc)


def _entry_xml(
    paper_id: str,
    title: str,
    abstract: str,
    *,
    published: str = "2026-12-01T18:00:00Z",
    updated: str = "2026-12-01T18:00:00Z",
    category: str = "cs.DS",
    authors: tuple[str, ...] = ("Alice Example", "Bob Researcher"),
) -> str:
    auth_xml = "".join(f"<author><name>{a}</name></author>" for a in authors)
    return (
        "<entry>"
        f"<id>http://arxiv.org/abs/{paper_id}</id>"
        f"<published>{published}</published>"
        f"<updated>{updated}</updated>"
        f"<title>{title}</title>"
        f"<summary>{abstract}</summary>"
        f"{auth_xml}"
        f'<arxiv:primary_category term="{category}" />'
        f'<category term="{category}" />'
        "</entry>"
    )


def _feed_xml(entries: list[str]) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">\n'
        + "\n".join(entries)
        + "\n</feed>\n"
    )


class _MockEmbedBackend:
    """Deterministic mock matching triage.decision_gate.HuggingFaceBackend.embed."""

    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self._vectors = vectors

    def embed(self, text: str) -> list[float] | None:
        low = text.lower()
        for key, vec in self._vectors.items():
            if key in low:
                return vec
        return [0.0, 1.0, 0.0]


class ArxivInvariantHunterTests(unittest.TestCase):
    def test_xml_parsing_and_48h_window_filter(self) -> None:
        xml = _feed_xml(
            [
                _entry_xml(
                    "2612.00101v2",
                    "Tight Worst-Case Schedulability Bound for Multi-Core Bus Arbitration",
                    "We prove Lemma 4.2 giving a tight worst-case response-time bound for schedulability under round-robin arbitration.",
                    published="2026-12-01T12:00:00Z",
                    updated="2026-12-01T15:00:00Z",
                    category="cs.DS",
                ),
                _entry_xml(
                    "2611.99999v1",
                    "Old Paper Outside 48h Window",
                    "This lemma gives a worst-case bound but was published five days ago.",
                    published="2026-11-26T00:00:00Z",
                    updated="2026-11-26T00:00:00Z",
                    category="math.CO",
                ),
            ]
        )
        papers = hunter.parse_arxiv_xml(xml, window_hours=48, now=REF_NOW)
        self.assertEqual(len(papers), 1)
        self.assertEqual(papers[0]["paper_id"], "2612.00101")
        self.assertEqual(papers[0]["primary_category"], "cs.DS")
        self.assertEqual(papers[0]["authors"], ["Alice Example", "Bob Researcher"])

    def test_signal_filtering_keeps_falsifiable_lemmas_and_drops_noise(self) -> None:
        papers = [
            {
                "paper_id": "2612.00201",
                "title": "A Sharp Worst-Case Schedulability Lemma for Partitioned Priority Queues",
                "abstract": "We establish a necessary and sufficient schedulability bound via Lemma 3.1 with O(n log n) algorithm runtime.",
                "primary_category": "cs.DS",
                "published": "2026-12-01T20:00:00Z",
            },
            {
                "paper_id": "2612.00202",
                "title": "Reflections on Community Workshops in Applied Computing",
                "abstract": "We describe notes and qualitative takeaways from a summer workshop series without formal claims.",
                "primary_category": "cs.DS",
                "published": "2026-12-01T19:00:00Z",
            },
        ]
        matched = hunter.filter_signal_papers(papers)
        self.assertEqual([p["paper_id"] for p in matched], ["2612.00201"])
        self.assertGreaterEqual(matched[0]["signal_score"], 0.5)
        self.assertIn("schedulability", matched[0]["matched_signals"])
        self.assertIn("lemma", matched[0]["matched_signals"])

    def test_strict_schema_validation_accepts_valid_and_rejects_bad_candidates(self) -> None:
        valid_cand = {
            "paper_id": "2612.00301",
            "title": "Exact Tensor Rank Bounds for Bilinear Algorithms",
            "authors": ["Jane Doe"],
            "domain": "Formal Sciences",
            "claim_or_lemma": "Lemma 2.4 claims every rank-r scheme satisfies an additive invariant over Q.",
            "implicit_invariant": "Assumes non-degenerate zero-pattern cancellation holds over all characteristics.",
            "suggested_verifier_plugin": "cs_algorithms",
            "testable_edge_case_hint": "Test small 3x3 and 4x4 sparse rank-deficient tensors for counterexamples.",
        }
        self.assertEqual(hunter.validate_candidate(valid_cand), [])

        bad_plugin = dict(valid_cand, suggested_verifier_plugin="unknown_plugin")
        self.assertTrue(any("suggested_verifier_plugin" in e for e in hunter.validate_candidate(bad_plugin)))

        bad_domain = dict(valid_cand, domain="Astrology")
        self.assertTrue(any("domain" in e for e in hunter.validate_candidate(bad_domain)))

        missing_hint = dict(valid_cand)
        del missing_hint["testable_edge_case_hint"]
        self.assertTrue(any("testable_edge_case_hint" in e for e in hunter.validate_candidate(missing_hint)))

        # >10 candidates violates hard top-10 cap
        over_cap = {
            "schema_version": "1.0",
            "generated_at": "2026-12-02T04:00:00Z",
            "window_hours": 48,
            "categories": list(hunter.TARGET_CATEGORIES),
            "model": "offline-heuristic",
            "max_candidates": 10,
            "stats": {"fetched": 11, "signal_matched": 11, "extracted": 11, "deduplicated": 0, "staged": 10},
            "candidates": [dict(valid_cand, paper_id=f"2612.{1000 + i:05d}") for i in range(11)],
        }
        self.assertTrue(any("hard cap" in e or "too long" in e for e in hunter.validate_staging_batch(over_cap)))

    def test_hf_extraction_parses_fenced_json_and_falls_back_on_error(self) -> None:
        paper = {
            "paper_id": "2612.00401",
            "arxiv_url": "https://arxiv.org/abs/2612.00401",
            "title": "New Lower Bound on Stabilizer Distance for Bivariate Bicycle Codes",
            "abstract": "We prove a worst-case distance bound for weight-6 quantum LDPC codes with cyclic shift polynomials.",
            "authors": ["Q. Researcher"],
            "primary_category": "quant-ph",
            "categories": ["quant-ph"],
            "published": "2026-12-01T14:00:00Z",
            "signal_score": 0.62,
            "matched_signals": ["bound", "worst-case"],
        }

        def fake_hf_post(url: str, payload: dict, headers: dict, timeout: int):
            self.assertIn("Bearer test-token", headers["Authorization"])
            return {
                "choices": [
                    {
                        "message": {
                            "content": "```json\n"
                            + json.dumps(
                                {
                                    "paper_id": "2612.00401",
                                    "title": paper["title"],
                                    "authors": ["Q. Researcher"],
                                    "domain": "Physical Sciences",
                                    "claim_or_lemma": "Theorem 2 asserts distance d >= 12 for every weight-6 bivariate bicycle code of length n >= 144.",
                                    "implicit_invariant": "Assumes commuting polynomial generators have no low-weight logical degeneracy.",
                                    "suggested_verifier_plugin": "physics_quantum",
                                    "testable_edge_case_hint": "Enumerate degenerate shift pairs (a, b) with shared divisor at n=72..144 via GF(2) distance check.",
                                }
                            )
                            + "\n```"
                        }
                    }
                ]
            }

        cand = hunter.extract_candidate_with_hf(paper, hf_token="test-token", http_post_json=fake_hf_post)
        self.assertEqual(cand["extraction_mode"], "hf_inference")
        self.assertEqual(cand["suggested_verifier_plugin"], "physics_quantum")
        self.assertEqual(hunter.validate_candidate(cand), [])

        # Error fallback -> clean deterministic offline extraction
        def failing_post(url: str, payload: dict, headers: dict, timeout: int):
            raise TimeoutError("HF API timed out")

        fallback = hunter.extract_candidate_with_hf(paper, hf_token="test-token", http_post_json=failing_post)
        self.assertEqual(fallback["extraction_mode"], "offline_heuristic")
        self.assertEqual(hunter.validate_candidate(fallback), [])

    def test_deduplication_against_catalog_exact_lexical_and_hf_embeddings(self) -> None:
        mini_catalog = {
            "ARXM-99901": {
                "id": "ARXM-99901",
                "title": "Existing Catalog Card Mentioning Exact ArXiv ID",
                "statement": "Known problem from https://arxiv.org/abs/2612.00501.",
                "sources": ["https://arxiv.org/abs/2612.00501"],
            },
            "CS-0001": {
                "id": "CS-0001",
                "title": "Constructive tensor-rank breakthroughs for fast small-matrix multiplication (4x4, 5x5, 6x6)",
                "statement": "Discover an exact tensor decomposition over a commutative ring beating best-known multiplication rank.",
                "sources": [],
            },
            "PHYS-0001": {
                "id": "PHYS-0001",
                "title": "Optimal fault-tolerance thresholds for low-connectivity quantum LDPC codes",
                "statement": "Construct weight-6 quantum LDPC CSS codes beating [[144,12,12]] exact distance and rate.",
                "sources": [],
            },
        }

        cands = [
            # 1. Exact arXiv ID duplicate -> dropped
            {
                "paper_id": "2612.00501",
                "title": "Completely Unrelated Title With Duplicate ArXiv ID",
                "authors": ["A. One"],
                "domain": "Formal Sciences",
                "claim_or_lemma": "Lemma 1 establishes a sharp lower bound for finite digraphs.",
                "implicit_invariant": "Assumes strong connectivity across all vertices.",
                "suggested_verifier_plugin": "math_lean",
                "testable_edge_case_hint": "Test disconnected 4-vertex directed graphs for violation.",
            },
            # 2. High lexical cosine duplicate of CS-0001 -> dropped
            {
                "paper_id": "2612.00502",
                "title": "Constructive tensor-rank breakthroughs for fast small-matrix multiplication",
                "authors": ["B. Two"],
                "domain": "Formal Sciences",
                "claim_or_lemma": "Exact tensor decomposition over a commutative ring beating best-known multiplication rank.",
                "implicit_invariant": "Assumes rational lifting preserves sparsity.",
                "suggested_verifier_plugin": "cs_algorithms",
                "testable_edge_case_hint": "Check rank-48 rational decompositions over Q.",
            },
            # 3. Embedding cosine duplicate of PHYS-0001 (lexical ~0.4, HF embedding 1.0) -> dropped
            {
                "paper_id": "2612.00503",
                "title": "Fault-tolerance thresholds for quantum LDPC codes with weight-6 stabilizers",
                "authors": ["C. Three"],
                "domain": "Physical Sciences",
                "claim_or_lemma": "Bound on exact distance and rate for low-connectivity quantum LDPC codes.",
                "implicit_invariant": "Assumes independent depolarizing noise channels.",
                "suggested_verifier_plugin": "physics_quantum",
                "testable_edge_case_hint": "Evaluate small bicycle codes under correlated errors.",
            },
            # 4. Genuinely novel candidate -> kept
            {
                "paper_id": "2612.00504",
                "title": "Carry-In Blocking Anomaly in Non-Preemptive TDMA Real-Time Arbiters",
                "authors": ["D. Four"],
                "domain": "Formal Sciences",
                "claim_or_lemma": "Lemma 5.1 bounds remote bus blocking under partitioned TDMA scheduling without carry-in jobs.",
                "implicit_invariant": "Assumes zero carried-in remote requests at synchronous release instants.",
                "suggested_verifier_plugin": "cs_algorithms",
                "testable_edge_case_hint": "Construct a 4-task 2-core instance with an active carry-in job and slot length >= 3.",
            },
        ]

        mock_hf = _MockEmbedBackend({"quantum ldpc": [1.0, 0.0, 0.0]})
        kept, dropped = hunter.deduplicate_candidates(
            cands,
            catalog=mini_catalog,
            use_hf_embeddings=True,
            hf_backend=mock_hf,
        )
        self.assertEqual([c["paper_id"] for c in kept], ["2612.00504"])
        self.assertEqual(dropped, 3)

    def test_dry_run_end_to_end_enforces_top_10_cap_and_writes_nothing(self) -> None:
        topics = [
            ("cs.DS", "Schedulability Lemma for Partitioned Multi-Core Bus Arbitration"),
            ("math.CO", "Ramsey Hypergraph Coloring Lower Bound Conjecture"),
            ("cs.LO", "Decidability Bound for Guarded Fixpoint Logics"),
            ("quant-ph", "Worst-Case Trotter Error Bound for Sparse Hamiltonians"),
            ("q-bio.QM", "Stability Bound for Stochastic Gene Regulatory Networks"),
            ("cond-mat.mtrl-sci", "Ionic Conductivity Upper Bound in Garnet Solid Electrolytes"),
            ("cs.DS", "Approximation Algorithm Worst-Case Ratio for Online Matching"),
            ("math.CO", "Extremal Turan Density Lemma for Oriented Cycles"),
            ("cs.LO", "Proof Complexity Lower Bound for Resolution Refutations"),
            ("quant-ph", "Quantum Circuit Depth Bound for Clipped QFT Synthesis"),
            ("cs.DS", "Cache-Oblivious Streaming Algorithm Memory Bound"),
            ("math.CO", "Signed Graph Spectral Radius Conjecture on Regular Trees"),
        ]
        entries = [
            _entry_xml(
                f"2612.{10000 + i}",
                title,
                f"We prove a tight worst-case lemma and algorithm bound (&lt;= O(n log n)) for {title.lower()} with exact invariant analysis.",
                category=cat,
                published=f"2026-12-01T{10 + (i % 12):02d}:00:00Z",
                updated=f"2026-12-01T{10 + (i % 12):02d}:00:00Z",
            )
            for i, (cat, title) in enumerate(topics)
        ]
        xml = _feed_xml(entries)

        with tempfile.TemporaryDirectory() as td:
            td_path = pathlib.Path(td)
            fixture = td_path / "feed.xml"
            out_file = td_path / "arxiv_candidates.json"
            fixture.write_text(xml, encoding="utf-8")

            # Direct dry-run via CLI (no network, must NOT create out_file)
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "arxiv_invariant_hunter.py"),
                    "--xml-fixture",
                    str(fixture),
                    "--window-hours",
                    "720",
                    "--max-candidates",
                    "15",  # must be hard-clamped to 10
                    "--out",
                    str(out_file),
                    "--dry-run",
                    "--json",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertFalse(out_file.exists(), "--dry-run must not write output file")
            batch = json.loads(proc.stdout)
            self.assertEqual(hunter.validate_staging_batch(batch), [])
            self.assertEqual(batch["max_candidates"], 10)
            self.assertEqual(len(batch["candidates"]), 10)
            self.assertEqual(batch["model"], "offline-heuristic")

            # Non-dry-run --offline writes valid staging JSON
            hunter.run_hunt(
                xml_text=xml,
                window_hours=48,
                now=REF_NOW,
                offline=True,
                dry_run=False,
                catalog={},
                out_path=out_file,
            )
            self.assertTrue(out_file.is_file())
            written = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(hunter.validate_staging_batch(written), [])
            self.assertEqual(len(written["candidates"]), 10)

    def test_nightly_workflow_configuration(self) -> None:
        wf = (ROOT / ".github" / "workflows" / "arxiv-invariant-hunter.yml").read_text(encoding="utf-8")
        for token in (
            "schedule:",
            "cron:",
            "workflow_dispatch:",
            "HF_TOKEN: ${{ secrets.HF_TOKEN }}",
            "contents: write",
            "pull-requests: write",
            "[Invariant Hunter] Nightly arXiv Targets",
            "--draft",
            "data/staging/arxiv_candidates.json",
        ):
            self.assertIn(token, wf)


if __name__ == "__main__":
    unittest.main(verbosity=2)
