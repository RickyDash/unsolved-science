#!/usr/bin/env python3
"""Tests for Pivot A5 expert-review packets, GitHub-only routing, no-external-POST guard, and verdict transitions."""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_community as bc  # noqa: E402
import build_review_packets as brp  # noqa: E402
import compute_tiers as ct  # noqa: E402
import open_review_issue as ori  # noqa: E402
import submission_lib as sl  # noqa: E402

PILOT_PATH = "submissions/solutions/FORM-21939/unbowedgod-bus-arbitration-q1-lean4.json"


class ExpertReviewPipelineTests(unittest.TestCase):
    def _pilot_packet(self) -> dict:
        full = ROOT / PILOT_PATH
        data = json.loads(full.read_text(encoding="utf-8"))
        cat = sl.catalog()
        overlays = sl.load_novelty_overrides()
        entry = {
            "problem_id": "FORM-21939",
            "problem_title": cat["FORM-21939"]["title"],
            "domain": cat["FORM-21939"]["domain"],
            "submission_path": PILOT_PATH,
            "contributor": data["github_handle"],
            "date": data["date"],
            "verification_kind": "lean4",
            "novelty_class": "new_result",
            "novelty_label": "New result (unreviewed)",
        }
        return brp.build_packet(
            entry,
            data,
            cat["FORM-21939"],
            reviews_map={},
            overlay_entry=overlays.get(PILOT_PATH),
            online_prior_art=False,
        )

    def test_pilot_packet_and_drafts_generation_and_zero_vs_one_index(self) -> None:
        pkt = self._pilot_packet()
        with tempfile.TemporaryDirectory() as td:
            td_path = pathlib.Path(td)

            # 0-entry render
            empty_web = td_path / "web_empty"
            empty_summary = brp.build_all(empty_web, drafts_dir=None, packets=[])
            self.assertEqual(empty_summary["packet_count"], 0)
            empty_html = (empty_web / "review" / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-review-empty="true"', empty_html)
            self.assertIn("No submissions are currently awaiting external expert review", empty_html)
            ET.fromstring((empty_web / "feeds" / "review.xml").read_text(encoding="utf-8"))

            # 1-entry render (FORM-21939 pilot)
            web_one = td_path / "web_one"
            drafts_one = td_path / "drafts_one"
            one_summary = brp.build_all(web_one, drafts_dir=drafts_one, packets=[pkt])
            self.assertEqual(one_summary["packet_count"], 1)

            idx_html = (web_one / "review" / "index.html").read_text(encoding="utf-8")
            self.assertIn("FORM-21939", idx_html)
            self.assertIn('data-review-status="awaiting"', idx_html)

            pkt_dir = web_one / "review" / "FORM-21939" / "unbowedgod-bus-arbitration-q1-lean4"
            self.assertTrue((pkt_dir / "index.html").is_file())
            self.assertTrue((pkt_dir / "packet.json").is_file())
            loaded = json.loads((pkt_dir / "packet.json").read_text(encoding="utf-8"))
            self.assertEqual(loaded["problem_id"], "FORM-21939")
            self.assertIn("BusBlocking.lean", loaded["reproduce_command"])
            self.assertIn("LICENSE-DATA", loaded["license"])

            # Atom feed valid XML containing FORM-21939
            feed_xml = (web_one / "feeds" / "review.xml").read_text(encoding="utf-8")
            root_el = ET.fromstring(feed_xml)
            self.assertIn("FORM-21939", feed_xml)
            self.assertTrue(root_el.tag.endswith("feed"))

            # External drafts exist and every draft starts with mandatory human-only header
            d_dir = drafts_one / "FORM-21939" / "unbowedgod-bus-arbitration-q1-lean4"
            for fname in ("lean-zulip.md", "mathoverflow.md", "openreview-or-overlay.md", "pubpeer.md", "author-email.md"):
                fp = d_dir / fname
                self.assertTrue(fp.is_file(), f"missing draft: {fname}")
                txt = fp.read_text(encoding="utf-8")
                self.assertTrue(txt.startswith(brp.DRAFT_HEADER), f"{fname} missing mandatory DRAFT header")
            self.assertIn("Arora, Maia, and Rashid", (d_dir / "author-email.md").read_text(encoding="utf-8"))

    def test_idempotent_github_issue_routing_and_watchers_degradation(self) -> None:
        pkt = self._pilot_packet()
        issues: list[dict] = []
        labels_created: list[str] = []

        def fake_req(method: str, path: str, payload: dict | None = None):
            if method == "GET" and path.startswith("/repos/org/repo/issues"):
                return 200, list(issues)
            if method == "GET" and "/labels/" in path:
                return 404, {"message": "Not Found"}
            if method == "POST" and path == "/repos/org/repo/labels":
                labels_created.append(payload["name"])
                return 201, payload
            if method == "POST" and path == "/repos/org/repo/issues":
                iss = {
                    "number": len(issues) + 1,
                    "html_url": f"https://github.com/org/repo/issues/{len(issues) + 1}",
                    "title": payload["title"],
                    "body": payload["body"],
                    "labels": payload["labels"],
                }
                issues.append(iss)
                return 201, iss
            raise AssertionError(f"unexpected call: {method} {path}")

        with tempfile.TemporaryDirectory() as td:
            missing_watchers = pathlib.Path(td) / "watchers.json"
            # Missing watchers file -> 0 mentions, creates issue once
            r1 = ori.open_review_issue_for_packet(
                pkt, repo="org/repo", watchers_path=missing_watchers, requester=fake_req
            )
            self.assertEqual(r1["action"], "created")
            self.assertEqual(r1["mentions"], [])
            self.assertIn("expert-review", labels_created)
            self.assertIn(ori.REVIEW_REQUEST_MARKER, issues[0]["body"])

            # Second run is idempotent -> skips existing
            r2 = ori.open_review_issue_for_packet(
                pkt, repo="org/repo", watchers_path=missing_watchers, requester=fake_req
            )
            self.assertEqual(r2["action"], "skipped_existing")
            self.assertEqual(len(issues), 1)

            # With >5 watchers matching domain (+ submitter), caps at 5 and excludes submitter
            watchers_file = pathlib.Path(td) / "watchers_full.json"
            watchers_file.write_text(
                json.dumps(
                    {
                        "watchers": [
                            {"handle": "unbowedgod", "domains": ["Formal Sciences"]},
                            *[{"handle": f"expert{i}", "domains": ["Formal Sciences"]} for i in range(8)],
                        ]
                    }
                ),
                encoding="utf-8",
            )
            matched = ori.match_watchers(pkt, ori.load_watchers(watchers_file))
            self.assertEqual(len(matched), 5)
            self.assertNotIn("unbowedgod", matched)

    def test_no_external_http_post_anywhere_in_review_generators(self) -> None:
        """Guardrail: review scripts must never POST to any non-GitHub host."""
        for script_rel in ("scripts/build_review_packets.py", "scripts/open_review_issue.py"):
            src = (ROOT / script_rel).read_text(encoding="utf-8")
            # Find any https:// URLs that are used in urllib/requests/http POST contexts
            if script_rel == "scripts/build_review_packets.py":
                self.assertNotIn("urlopen(", src, "build_review_packets.py must not perform HTTP requests")
                self.assertNotIn("requests.post", src)
                self.assertNotIn("http.client", src)
            else:
                self.assertNotIn("requests.post", src)
                # Every API base URL in open_review_issue.py must strictly be api.github.com
                urls = re.findall(r"https?://[^\s'\"`<>)]+", src)
                for u in urls:
                    self.assertTrue(
                        u.startswith("https://api.github.com") or u.startswith("https://github.com/"),
                        f"Disallowed external host URL in {script_rel}: {u}",
                    )
        # Runtime check: non-GitHub host rejected
        with self.assertRaises(ValueError):
            ori._assert_github_api_url("https://pubpeer.com/api/post")
        with self.assertRaises(ValueError):
            ori._assert_github_api_url("https://mathoverflow.net/questions/add")

    def test_verdict_transitions_to_t4_known_retracted_and_coi_guard(self) -> None:
        reviewers = {"reviewers": []}
        reviews = {"reviews": []}
        overlay = {"overrides": {}}

        # COI / self-review rejected
        with self.assertRaises(ValueError):
            brp.apply_review_verdict(
                submission_path=PILOT_PATH,
                submitter_handle="unbowedgod",
                problem_id="FORM-21939",
                reviewer_handle="unbowedgod",
                verdict="confirms",
                note="self review",
                reviewers_data=reviewers,
                reviews_data=reviews,
                overlay_data=overlay,
            )

        # confirms -> registered reviewer + statement_reviews -> T4
        out_ok = brp.apply_review_verdict(
            submission_path=PILOT_PATH,
            submitter_handle="unbowedgod",
            problem_id="FORM-21939",
            reviewer_handle="independent-expert",
            verdict="confirms",
            orcid="0000-0002-1825-0097",
            affiliation="University of Example",
            note="Checked BusBlocking.lean against Q1; faithful and novel.",
            reviewers_data=reviewers,
            reviews_data=reviews,
            overlay_data=overlay,
        )
        self.assertEqual(out_ok["action"], "t4_upgrade")
        self.assertEqual(out_ok["target_tier"], "T4")
        self.assertIn("scripts/zenodo_publish.py --problem-id FORM-21939 --dry-run", out_ok["zenodo_dry_run_command"])

        # Verify compute_tiers promotes a documented+attributed submission to T4 with this review
        with tempfile.TemporaryDirectory(dir=ROOT / "submissions" / "solutions") as td:
            td_path = pathlib.Path(td)
            art = td_path / "artifacts"
            art.mkdir()
            (art / "paper.md").write_text(
                "# Statement\nOpen problem statement.\n"
                "## Method\nConstructive Lean 4 proof.\n"
                "## Limitations\nScope restricted to Q1 only.\n"
                "## Reproduction\n```bash\npython tools/lean_check.py Proof.lean\n```\n"
                "## References\nhttps://doi.org/10.1145/3453417.3453433\n",
                encoding="utf-8",
            )
            sub_file = td_path / "unbowedgod-t4-test.json"
            rel_sub = sub_file.relative_to(ROOT).as_posix()
            sub_data = {
                "problem_id": "FORM-21939",
                "contribution_type": "solution",
                "github_handle": "unbowedgod",
                "paper": "artifacts/paper.md",
                "orcid": "0000-0002-1825-0097",
                "summary": "Constructive Lean 4 resolution of Q1 with explicit counterexample.",
            }
            t4_reviews = {"reviews": []}
            t4_reviewers = {"reviewers": []}
            brp.apply_review_verdict(
                submission_path=rel_sub,
                submitter_handle="unbowedgod",
                problem_id="FORM-21939",
                reviewer_handle="independent-expert",
                verdict="confirms",
                orcid="0000-0002-1825-0097",
                affiliation="University of Example",
                note="Faithful and novel.",
                reviewers_data=t4_reviewers,
                reviews_data=t4_reviews,
            )
            tier_info = ct.compute_submission_tier(
                sub_file,
                sub_data,
                kind="lean4",
                offline=True,
                registered_reviewers=frozenset({r["handle"] for r in t4_reviewers["reviewers"]}),
                reviews_by_path={rel_sub: t4_reviews["reviews"]},
            )
            self.assertEqual(tier_info["tier"], "T4")

        # not_new -> known_reformalization (0 points)
        out_known = brp.apply_review_verdict(
            submission_path=PILOT_PATH,
            submitter_handle="unbowedgod",
            problem_id="FORM-21939",
            reviewer_handle="independent-expert",
            verdict="not_new",
            reference_url="https://doi.org/10.1000/prior",
            note="Already proved in Theorem 2.",
            overlay_data=overlay,
        )
        self.assertEqual(out_known["novelty_class"], "known_reformalization")
        self.assertEqual(out_known["points_multiplier"], 0.0)
        self.assertEqual(overlay["overrides"][PILOT_PATH]["novelty_class"], "known_reformalization")

        # wrong -> retracted + RETRACTIONS.md entry
        out_wrong = brp.apply_review_verdict(
            submission_path=PILOT_PATH,
            submitter_handle="unbowedgod",
            problem_id="FORM-21939",
            reviewer_handle="independent-expert",
            verdict="wrong",
            note="Vacuous hypothesis in definition.",
            overlay_data=overlay,
        )
        self.assertEqual(out_wrong["triage"], "retracted")
        self.assertEqual(out_wrong["points_multiplier"], 0.0)
        self.assertIn("FORM-21939", out_wrong["retractions_entry"])

    def test_issue_template_has_required_fields(self) -> None:
        tpl = (ROOT / ".github" / "ISSUE_TEMPLATE" / "expert-review.yml").read_text(encoding="utf-8")
        for key in ("reviewer_handle", "orcid", "affiliation", "coi", "verdict", "confirms", "minor_issues", "not_new", "wrong"):
            self.assertIn(key, tpl)


if __name__ == "__main__":
    unittest.main(verbosity=2)
