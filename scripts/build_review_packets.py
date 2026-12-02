#!/usr/bin/env python3
"""Deploy-time generator for /review/ expert-review packets, Atom feeds, and human-only outreach drafts (Pivot A5).

Generates deploy-only artifacts (never committed to git):
  - web/review/index.html
  - web/review/<problem-id>/<slug>/index.html
  - web/review/<problem-id>/<slug>/packet.json
  - web/data/review_queue.json
  - web/feeds/review.xml
  - web/feeds/review-<domain>.xml
  - review_drafts/<problem-id>/<slug>/*.md   (ALL drafts require human review; never auto-posted)

Also exposes deterministic verdict-transition helpers (`apply_review_verdict`) so maintainer-accepted
reviews from `.github/ISSUE_TEMPLATE/expert-review.yml` flow back into `statement_reviews.json` (T4),
`novelty_overrides.json` (`not_new` -> 0 pts), or `retracted` triage + `RETRACTIONS.md` (`wrong`).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import pathlib
import re
import sys
from typing import Any
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))

import build_community as bc  # noqa: E402
import prior_art as pa  # noqa: E402
import submission_lib as sl  # noqa: E402

SITE_BASE = "https://unsolvedscience.org"
REPO_SLUG = "Okidoki9903/unsolved-science"

ELIGIBLE_NOVELTY_CLASSES = frozenset({"new_result", "record_improvement", "contested_claim_check"})
REVIEW_STATUSES = ("awaiting", "in_review", "confirmed", "issues_found", "not_new")
DRAFT_HEADER = "DRAFT - a human must review and post this. Do not post automatically."

ERROR_PAPER_RE = re.compile(
    r"\b(?:error\s+in|unsound|flaw|bug\s+in|counterexample\s+to|omits?|missing\s+term|repairs?\s+lemma|disproves?)\b",
    re.I,
)


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or "general"


def _submission_slug(rel_path: str) -> str:
    return pathlib.Path(rel_path).stem


def _infer_review_status(
    rel_path: str,
    novelty_class: str,
    reviews_map: dict[str, list[dict[str, Any]]],
    overlay_entry: dict[str, Any] | None = None,
) -> str:
    if overlay_entry:
        explicit = str(overlay_entry.get("review_status") or "").strip().lower()
        if explicit in REVIEW_STATUSES:
            return explicit
    if novelty_class == "known_reformalization":
        return "not_new"
    reviews = reviews_map.get(rel_path) or []
    verdicts = {str(r.get("verdict") or "").strip().lower() for r in reviews}
    if verdicts & {"faithful", "faithful_partial", "confirmed", "approved", "verified"}:
        return "confirmed"
    if verdicts & {"not_faithful", "trivialized", "wrong", "disputed", "minor_issues"}:
        return "issues_found"
    return "awaiting"


def _reproduce_command(data: dict[str, Any], rel_path: str) -> str:
    payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
    if isinstance(payload.get("reproduction"), str) and payload["reproduction"].strip():
        return payload["reproduction"].strip()
    pid = str(data.get("problem_id") or "").upper()
    proof_file = str(data.get("proof_file") or "").strip()
    if proof_file:
        sub_dir = pathlib.Path(rel_path).parent.as_posix()
        full_proof = proof_file if proof_file.startswith("submissions/") else f"{sub_dir}/{proof_file}"
        return f"python tools/lean_check.py {full_proof}"
    return f"python tools/unsolved.py verify {pid} {rel_path}"


def _extract_limitations(data: dict[str, Any], impact: dict[str, Any] | None) -> str:
    if isinstance(impact, dict) and str(impact.get("limits") or "").strip():
        return str(impact["limits"]).strip()
    summary = str(data.get("summary") or "")
    m = re.search(r"(?:Scope|Limitation|Limitations|Caveat)\s*:\s*(.+)$", summary, re.I)
    if m:
        return m.group(1).strip()
    return "See the submission summary and formal statement for exact hypotheses and scope."


def build_packet(
    entry: dict[str, Any],
    submission_data: dict[str, Any],
    problem: dict[str, Any] | None,
    *,
    reviews_map: dict[str, list[dict[str, Any]]] | None = None,
    overlay_entry: dict[str, Any] | None = None,
    online_prior_art: bool = False,
) -> dict[str, Any]:
    """Build a structured review packet dict for one eligible verified submission."""
    rel_path = str(entry.get("submission_path") or "")
    pid = str(entry.get("problem_id") or submission_data.get("problem_id") or "").upper()
    slug = _submission_slug(rel_path)
    prob = problem or {}
    domain = str(prob.get("domain") or entry.get("domain") or "General")
    subdomain = str(prob.get("subdomain") or "")
    novelty_class = str(entry.get("novelty_class") or "new_result")
    novelty_label = str(entry.get("novelty_label") or novelty_class.replace("_", " "))
    status = _infer_review_status(rel_path, novelty_class, reviews_map or {}, overlay_entry)

    impact = entry.get("impact") if isinstance(entry.get("impact"), dict) else None
    if not impact and isinstance(submission_data.get("impact"), dict):
        impact = submission_data["impact"]
    if not impact and isinstance(overlay_entry, dict) and isinstance(overlay_entry.get("impact"), dict):
        impact = overlay_entry["impact"]

    payload = submission_data.get("payload") if isinstance(submission_data.get("payload"), dict) else {}
    theorems = payload.get("theorems") if isinstance(payload.get("theorems"), list) else []
    pa_report = pa.check_prior_art(
        pid,
        str(submission_data.get("summary") or ""),
        declared_class=novelty_class,
        theorem_names=[str(t) for t in theorems],
        problem=prob,
        online=online_prior_art,
    )
    proof_file = str(submission_data.get("proof_file") or "")
    if proof_file and not proof_file.startswith("submissions/"):
        proof_file_rel = f"{pathlib.Path(rel_path).parent.as_posix()}/{proof_file}"
    else:
        proof_file_rel = proof_file

    title = str(prob.get("title") or entry.get("problem_title") or pid)
    permanent_url = f"{SITE_BASE}/review/{pid}/{slug}/"
    issue_title = quote(f"Expert review: {pid} ({slug})")
    review_form_url = (
        f"https://github.com/{REPO_SLUG}/issues/new"
        f"?template=expert-review.yml&title={issue_title}"
    )

    return {
        "schema_version": "1.0",
        "problem_id": pid,
        "slug": slug,
        "submission_path": rel_path,
        "title": title,
        "domain": domain,
        "subdomain": subdomain,
        "contributor": str(entry.get("contributor") or submission_data.get("github_handle") or ""),
        "date": str(entry.get("date") or submission_data.get("date") or ""),
        "novelty_class": novelty_class,
        "novelty_label": novelty_label,
        "status": status,
        "impact": impact or {
            "in_plain_words": str(submission_data.get("summary") or "")[:300],
            "what_it_could_unlock": "Needs plain-language impact summary during review.",
            "honest_size": "building_block",
            "limits": _extract_limitations(submission_data, None),
        },
        "technical_statement": {
            "problem_statement": str(prob.get("statement") or ""),
            "source_question": str(payload.get("source_question") or ""),
            "claimed_answer": str(payload.get("answer") or ""),
            "submission_summary": str(submission_data.get("summary") or ""),
        },
        "formal_check": {
            "kind": str(entry.get("verification_kind") or ("lean4" if proof_file_rel else "machine")),
            "proof_file": proof_file_rel,
            "theorems": [str(t) for t in theorems],
            "verifier": str(entry.get("verifier") or ""),
        },
        "reproduce_command": _reproduce_command(submission_data, rel_path),
        "prior_art": {
            "status": pa_report.get("status"),
            "suggested_class": pa_report.get("suggested_class"),
            "needs_novelty_review": bool(pa_report.get("needs_novelty_review")),
            "hits": pa_report.get("hits") or [],
            "sources_checked": pa_report.get("sources_checked") or [],
        },
        "limitations": _extract_limitations(submission_data, impact),
        "references": [str(r) for r in (submission_data.get("references") or []) if str(r).strip()],
        "reviewer_questions": [
            "Faithful statement: does the Lean statement or verifier check capture the stated open problem without weakening or assuming the hard step?",
            "Novelty: is this result genuinely new (not already proved in the published literature or in Mathlib/Formal Conjectures)?",
            "Scope beyond the checker: are the prose claims and limitations accurate without overclaiming?",
        ],
        "license": "Data & write-up: CC-BY-4.0 (LICENSE-DATA); code: MIT (LICENSE).",
        "permanent_url": permanent_url,
        "source_github_url": f"https://github.com/{REPO_SLUG}/blob/main/{rel_path}",
        "review_form_url": review_form_url,
        "zenodo_dry_run_command": f"python scripts/zenodo_publish.py --problem-id {pid} --dry-run",
    }


def select_review_packets(
    *,
    submissions: list[sl.Result] | None = None,
    online_prior_art: bool = False,
) -> list[dict[str, Any]]:
    """Build review packets for all merged submissions eligible for expert review."""
    cat = sl.catalog()
    overlays = sl.load_novelty_overrides()
    reviews_map = bc.ct.load_statement_reviews_map()
    if submissions is None:
        valid = [r for r in (sl.check_submission(p, bc.verifier_for) for p in sl.all_submission_files()) if r.ok and r.data]
    else:
        valid = submissions

    showcase = bc.verified_showcase(valid)
    by_path = {r.path: r for r in valid}
    packets: list[dict[str, Any]] = []
    for entry in showcase.get("entries", []):
        rel_path = str(entry.get("submission_path") or "")
        res = by_path.get(rel_path)
        if res is None or not res.data:
            continue
        triage = str(res.data.get("triage") or "").strip().lower()
        if triage == "retracted":
            continue
        nclass = str(entry.get("novelty_class") or "")
        rec_status = str((res.verifier_report or {}).get("record_status") or "")
        if nclass not in ELIGIBLE_NOVELTY_CLASSES and rec_status != "new_record":
            continue
        pid = str(entry.get("problem_id") or "").upper()
        packets.append(
            build_packet(
                entry,
                res.data,
                cat.get(pid),
                reviews_map=reviews_map,
                overlay_entry=overlays.get(rel_path),
                online_prior_art=online_prior_art,
            )
        )
    packets.sort(key=lambda p: (p["date"], p["problem_id"], p["slug"]), reverse=True)
    return packets


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def render_packet_html(packet: dict[str, Any]) -> str:
    """Render standalone static HTML for web/review/<problem-id>/<slug>/index.html."""
    pid = _esc(packet["problem_id"])
    title = _esc(packet["title"])
    imp = packet.get("impact") or {}
    tech = packet.get("technical_statement") or {}
    fc = packet.get("formal_check") or {}
    pa_info = packet.get("prior_art") or {}
    theorems_html = (
        "<ul>" + "".join(f"<li><code>{_esc(t)}</code></li>" for t in fc.get("theorems") or []) + "</ul>"
        if fc.get("theorems")
        else "<p>See source file.</p>"
    )
    refs_html = (
        "<ul>"
        + "".join(
            f'<li><a href="{_esc(r)}" rel="noopener noreferrer">{_esc(r)}</a></li>'
            if str(r).startswith(("http://", "https://"))
            else f"<li>{_esc(r)}</li>"
            for r in (packet.get("references") or [])
        )
        + "</ul>"
        if packet.get("references")
        else "<p>None listed.</p>"
    )
    questions_html = "".join(f"<li>{_esc(q)}</li>" for q in (packet.get("reviewer_questions") or []))
    hits = pa_info.get("hits") or []
    hits_html = (
        "<ul>"
        + "".join(
            f"<li><strong>{_esc(h.get('source'))}</strong>: {_esc(h.get('title') or h.get('reason') or h.get('url'))}</li>"
            for h in hits
        )
        + "</ul>"
        if hits
        else "<p>No strong local prior-art hits recorded.</p>"
    )

    return f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Expert Review Packet · {pid} · Unsolved Science</title>
  <link rel="canonical" href="{_esc(packet['permanent_url'])}" />
  <link rel="stylesheet" href="/assets/tokens.css" />
  <link rel="stylesheet" href="/assets/styles.css" />
</head>
<body data-page="review" class="page-review">
  <header id="site-nav" class="nav"></header>
  <main class="container page-main" id="main">
    <p><a href="/review/">&larr; All review packets</a></p>
    <header class="page-head">
      <div class="section-kicker">Expert Review Packet · {pid} · {_esc(packet['status'])}</div>
      <h1 class="page-title">{title}</h1>
      <p class="page-sub">Novelty class: <strong>{_esc(packet['novelty_label'])}</strong> · Domain: {_esc(packet['domain'])} · Contributor: @{_esc(packet['contributor'])} · Date: {_esc(packet['date'])}</p>
    </header>

    <section class="card" style="padding:1.25rem;margin-bottom:1rem;">
      <h2>Plain-language summary</h2>
      <p><strong>In plain words:</strong> {_esc(imp.get('in_plain_words'))}</p>
      <p><strong>What it could unlock:</strong> {_esc(imp.get('what_it_could_unlock'))}</p>
      <p><strong>Declared scope / size:</strong> {_esc(imp.get('honest_size'))}</p>
      <p><strong>Limits:</strong> {_esc(packet.get('limitations'))}</p>
    </section>

    <section class="card" style="padding:1.25rem;margin-bottom:1rem;">
      <h2>Technical statement &amp; formal check</h2>
      <p>{_esc(tech.get('submission_summary'))}</p>
      {f'<p><strong>Source question:</strong> {_esc(tech.get("source_question"))}</p>' if tech.get('source_question') else ''}
      {f'<p><strong>Claimed answer:</strong> {_esc(tech.get("claimed_answer"))}</p>' if tech.get('claimed_answer') else ''}
      <p><strong>Proof / verifier:</strong> <code>{_esc(fc.get('proof_file') or fc.get('verifier') or packet['submission_path'])}</code></p>
      {theorems_html}
      <h3>Reproduce in one command</h3>
      <pre><code>{_esc(packet['reproduce_command'])}</code></pre>
    </section>

    <section class="card" style="padding:1.25rem;margin-bottom:1rem;">
      <h2>Prior-art check</h2>
      <p>Status: <code>{_esc(pa_info.get('status'))}</code> · Suggested class: <code>{_esc(pa_info.get('suggested_class'))}</code></p>
      {hits_html}
      <h3>References</h3>
      {refs_html}
    </section>

    <section class="card" style="padding:1.25rem;margin-bottom:1rem;">
      <h2>What a reviewer is asked to judge</h2>
      <ol>{questions_html}</ol>
      <p><a class="btn btn-primary" href="{_esc(packet['review_form_url'])}" rel="noopener noreferrer">Submit an expert review on GitHub</a>
         &nbsp; <a href="packet.json">packet.json</a>
         &nbsp; <a href="{_esc(packet['source_github_url'])}" rel="noopener noreferrer">Source submission</a></p>
      <p style="font-size:0.85rem;opacity:0.8;">{_esc(packet['license'])} · Permanent link: <code>{_esc(packet['permanent_url'])}</code></p>
    </section>
  </main>
  <footer id="site-footer" class="site-footer"></footer>
  <script src="/assets/app.js" defer></script>
</body>
</html>
"""


def render_review_index_html(packets: list[dict[str, Any]]) -> str:
    """Render static /review/index.html cleanly for both 0 entries and 1+ entries."""
    counts = {s: 0 for s in REVIEW_STATUSES}
    for p in packets:
        st = str(p.get("status") or "awaiting")
        if st in counts:
            counts[st] += 1

    if not packets:
        body_html = (
            '<div class="card" style="padding:1.5rem;" data-review-empty="true">'
            "<h2>No submissions are currently awaiting external expert review</h2>"
            "<p>When a merged submission is classified as a new result, record improvement, or contested-claim check, "
            "its review packet appears here automatically at deploy time.</p>"
            "</div>"
        )
    else:
        rows = []
        for p in packets:
            href = f"/review/{_esc(p['problem_id'])}/{_esc(p['slug'])}/"
            imp = p.get("impact") or {}
            rows.append(
                f'<article class="card" style="padding:1.25rem;margin-bottom:1rem;" data-review-status="{_esc(p["status"])}">'
                f'<div class="section-kicker">{_esc(p["problem_id"])} · {_esc(p["novelty_label"])} · <strong>{_esc(p["status"])}</strong></div>'
                f'<h2><a href="{href}">{_esc(p["title"])}</a></h2>'
                f'<p>{_esc(imp.get("in_plain_words") or p["technical_statement"]["submission_summary"])}</p>'
                f'<p style="font-size:0.85rem;opacity:0.8;">Domain: {_esc(p["domain"])} · @{_esc(p["contributor"])} · {_esc(p["date"])} · '
                f'<a href="{href}">Open review packet</a> · <a href="{_esc(p["review_form_url"])}" rel="noopener noreferrer">Submit review</a></p>'
                f"</article>"
            )
        body_html = "\n".join(rows)

    summary_line = " · ".join(f"{s}: {counts[s]}" for s in REVIEW_STATUSES)
    return f"""<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Expert Review Queue · Unsolved Science</title>
  <link rel="canonical" href="{SITE_BASE}/review/" />
  <link rel="alternate" type="application/atom+xml" title="Unsolved Science Expert Review Feed" href="/feeds/review.xml" />
  <link rel="stylesheet" href="/assets/tokens.css" />
  <link rel="stylesheet" href="/assets/styles.css" />
</head>
<body data-page="review" class="page-review">
  <header id="site-nav" class="nav"></header>
  <main class="container page-main" id="main">
    <header class="page-head">
      <div class="section-kicker">External Verification · Tier 4 Pipeline</div>
      <h1 class="page-title">Expert Review Queue</h1>
      <p class="page-sub">Machine-checked new results, record improvements, and contested-claim checks awaiting or holding independent domain review ({len(packets)} total · {summary_line}). <a href="/feeds/review.xml">Atom feed</a></p>
    </header>
    <section id="review-queue" aria-live="polite">
      {body_html}
    </section>
  </main>
  <footer id="site-footer" class="site-footer"></footer>
  <script src="/assets/app.js" defer></script>
</body>
</html>
"""


def render_atom_feed(
    packets: list[dict[str, Any]],
    *,
    title: str = "Unsolved Science — Expert Review Queue",
    feed_path: str = "/feeds/review.xml",
) -> str:
    """Render an Atom 1.0 XML feed for the review queue."""
    updated = (
        f"{packets[0]['date']}T00:00:00Z"
        if packets and re.match(r"^\d{4}-\d{2}-\d{2}$", str(packets[0].get("date") or ""))
        else dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    entries_xml: list[str] = []
    for p in packets:
        date_iso = (
            f"{p['date']}T00:00:00Z"
            if re.match(r"^\d{4}-\d{2}-\d{2}$", str(p.get("date") or ""))
            else updated
        )
        imp = p.get("impact") or {}
        summary = imp.get("in_plain_words") or p["technical_statement"]["submission_summary"]
        entries_xml.append(
            "  <entry>\n"
            f"    <id>{_esc(p['permanent_url'])}</id>\n"
            f"    <title>{_esc(p['problem_id'])}: {_esc(p['title'])} ({_esc(p['novelty_label'])})</title>\n"
            f"    <link href=\"{_esc(p['permanent_url'])}\" />\n"
            f"    <updated>{_esc(date_iso)}</updated>\n"
            f"    <category term=\"{_esc(p['domain'])}\" />\n"
            f"    <category term=\"{_esc(p['status'])}\" />\n"
            f"    <summary>{_esc(summary)}</summary>\n"
            "  </entry>"
        )
    entries_block = "\n".join(entries_xml)
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"  <id>{SITE_BASE}{_esc(feed_path)}</id>\n"
        f"  <title>{_esc(title)}</title>\n"
        f"  <link href=\"{SITE_BASE}{_esc(feed_path)}\" rel=\"self\" />\n"
        f"  <link href=\"{SITE_BASE}/review/\" />\n"
        f"  <updated>{_esc(updated)}</updated>\n"
        f"{entries_block}\n"
        "</feed>\n"
    )


def generate_external_drafts(packet: dict[str, Any], problem: dict[str, Any] | None = None) -> dict[str, str]:
    """Generate human-review-only outreach drafts. Never posts anything externally."""
    pid = packet["problem_id"]
    title = packet["title"]
    imp = packet.get("impact") or {}
    tech = packet.get("technical_statement") or {}
    fc = packet.get("formal_check") or {}
    url = packet["permanent_url"]
    src_url = packet["source_github_url"]
    repro = packet["reproduce_command"]
    domain_l = f"{packet.get('domain', '')} {packet.get('subdomain', '')}".lower()
    summary = str(tech.get("submission_summary") or "")
    plain = str(imp.get("in_plain_words") or summary)
    limits = str(packet.get("limitations") or "")
    refs = packet.get("references") or []

    drafts: dict[str, str] = {}

    if fc.get("proof_file"):
        drafts["lean-zulip.md"] = (
            f"{DRAFT_HEADER}\n\n"
            f"# Lean Zulip draft — {pid}\n\n"
            f"**Suggested stream / topic:** `#mathlib4` or `#general` > `{pid}: {title[:60]}`\n\n"
            f"Hello — an AI-assisted submission on Unsolved Science compiled a Lean 4 formalization "
            f"(zero `sorry`, standard axioms only) addressing **{pid}** ({title}).\n\n"
            f"- **Plain summary:** {plain}\n"
            f"- **Lean file:** `{fc['proof_file']}` ({src_url})\n"
            f"- **Reproduce:** `{repro}`\n"
            f"- **Review packet:** {url}\n"
            f"- **Declared limits:** {limits}\n\n"
            "We would welcome feedback on whether the formal statement faithfully captures the problem "
            "and whether this result is already known.\n"
        )

    drafts["mathoverflow.md"] = (
        f"{DRAFT_HEADER}\n\n"
        f"# MathOverflow research-question draft — {pid}\n\n"
        f"**Note on MO etiquette:** Post ONLY if this is a genuine research-level question "
        "(e.g. asking whether a counterexample or theorem is already known in the literature). "
        "Do not ask volunteers to proofread an AI proof or promote a platform.\n\n"
        f"**Draft title:** Is a counterexample / resolution already known for {pid} ({title[:70]})?\n\n"
        f"**Context (disclosing AI/agent origin openly):** While investigating an open question cataloged "
        f"from the literature ({refs[0] if refs else pid}), an AI-assisted workflow produced a machine-checked "
        f"artifact (`{fc.get('proof_file') or fc.get('verifier') or packet['submission_path']}`) claiming:\n\n"
        f"> {plain}\n\n"
        f"Before treating this as a new observation, we would like to know:\n"
        "1. Has this specific counterexample / result already appeared in the literature (or been repaired in a follow-up paper)?\n"
        "2. Are there known subtleties in the standard model assumptions that affect the statement?\n\n"
        f"Full technical details and reproduction command (`{repro}`): {url}\n"
    )

    drafts["openreview-or-overlay.md"] = (
        f"{DRAFT_HEADER}\n\n"
        f"# OpenReview / Overlay Journal Submission Note — {pid}\n\n"
        f"- **Problem:** {pid} — {title}\n"
        f"- **Novelty class (provisional, pre-T4):** {packet['novelty_label']}\n"
        f"- **Plain summary:** {plain}\n"
        f"- **Technical summary:** {summary}\n"
        f"- **Declared limits:** {limits}\n"
        f"- **Machine check:** `{repro}`\n"
        f"- **Packet:** {url}\n"
    )

    if ERROR_PAPER_RE.search(summary) or ERROR_PAPER_RE.search(str(tech.get("claimed_answer") or "")):
        drafts["pubpeer.md"] = (
            f"{DRAFT_HEADER}\n\n"
            f"# PubPeer factual note draft — {pid}\n\n"
            "**Tone check:** Strictly neutral, factual, citing the exact lemma/counterexample and machine-checked file.\n\n"
            f"While formally checking a question related to this paper ({', '.join(refs[:3]) or pid}), "
            "a Lean 4 / machine-checked counterexample was constructed:\n\n"
            f"- **Observation:** {plain}\n"
            f"- **Technical detail:** {summary}\n"
            f"- **Declared limits:** {limits}\n"
            f"- **Verification file & reproduction:** `{repro}`\n"
            f"- **Public review packet:** {url}\n\n"
            "Comments and corrections from the authors or domain experts are very welcome.\n"
        )

    author_hint = ""
    if pid == "FORM-21939":
        author_hint = "Arora, Maia, and Rashid (2021) — RTNS / JSA bus-blocking analysis authors"
    elif refs:
        author_hint = f"Authors of {refs[0]}"
    else:
        author_hint = "Authors of the source paper"

    drafts["author-email.md"] = (
        f"{DRAFT_HEADER}\n\n"
        f"# Courteous author outreach draft — {pid}\n\n"
        f"**To:** {author_hint}\n"
        f"**Subject:** Machine-checked note regarding your open question ({pid})\n\n"
        "Dear Authors,\n\n"
        "We are writing to share a machine-checked note that addresses an open question from your paper "
        "(AI-assisted, independently verified with zero `sorry` / exact machine check) before we consider "
        "it reviewed:\n\n"
        f"- **Summary:** {plain}\n"
        f"- **Limits:** {limits}\n"
        f"- **Reproduce locally:** `{repro}`\n"
        f"- **Full review packet:** {url}\n\n"
        "We would be grateful for any reaction — especially if the formal model misses an implicit "
        "assumption from your paper, or if this question has already been settled in follow-up work.\n\n"
        "Best regards,\n"
        "Unsolved Science maintainers\n"
    )

    if any(k in domain_l for k in ("life", "health", "bio", "med", "epidemi", "cell")):
        drafts["biorxiv-medrxiv-note.md"] = (
            f"{DRAFT_HEADER}\n\n"
            f"# bioRxiv / medRxiv comment draft — {pid}\n\n"
            f"- **Summary:** {plain}\n"
            f"- **Declared limits (in-silico / benchmark scope):** {limits}\n"
            f"- **Reproduce:** `{repro}`\n"
            f"- **Review packet:** {url}\n"
        )

    if any(k in domain_l for k in ("chem", "material", "molecul", "cataly")):
        drafts["chemrxiv-note.md"] = (
            f"{DRAFT_HEADER}\n\n"
            f"# ChemRxiv comment draft — {pid}\n\n"
            f"- **Summary:** {plain}\n"
            f"- **Declared limits:** {limits}\n"
            f"- **Reproduce:** `{repro}`\n"
            f"- **Review packet:** {url}\n"
        )

    return drafts


def apply_review_verdict(
    *,
    submission_path: str,
    submitter_handle: str,
    problem_id: str,
    reviewer_handle: str,
    verdict: str,
    note: str,
    orcid: str | None = None,
    affiliation: str = "independent",
    coi: bool = False,
    reference_url: str | None = None,
    date: str | None = None,
    reviewers_data: dict[str, Any] | None = None,
    reviews_data: dict[str, Any] | None = None,
    overlay_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically apply an expert-review verdict into registry/review/overlay structures.

    Enforces COI: self-reviews or coi=True are rejected.
    - confirms     -> adds reviewer + faithful review in statement_reviews (T4) + Zenodo dry-run hint
    - not_new      -> overlay sets novelty_class='known_reformalization' (0 points)
    - wrong        -> overlay sets triage='retracted' + returns RETRACTIONS.md entry
    - minor_issues -> overlay sets review_status='issues_found'
    """
    rev = reviewer_handle.strip().lstrip("@")
    sub = submitter_handle.strip().lstrip("@")
    if not rev:
        raise ValueError("reviewer_handle is required")
    if coi or rev.lower() == sub.lower():
        raise ValueError("Conflict of interest: reviewer cannot confirm or judge their own submission")

    v = verdict.strip().lower()
    if v not in ("confirms", "minor_issues", "wrong", "not_new"):
        raise ValueError(f"Unsupported verdict: {verdict!r}")

    today = date or dt.date.today().isoformat()
    pid = problem_id.upper()

    if v == "confirms":
        if reviewers_data is not None:
            revs = reviewers_data.setdefault("reviewers", [])
            existing = {
                str(r.get("handle") or r.get("github_handle") or "").lower()
                for r in revs
                if isinstance(r, dict)
            }
            if rev.lower() not in existing:
                entry = {"handle": rev, "affiliation": affiliation or "independent"}
                if orcid:
                    entry["orcid"] = orcid
                revs.append(entry)
        if reviews_data is not None:
            rows = reviews_data.setdefault("reviews", [])
            row = {
                "submission_path": submission_path,
                "reviewer": rev,
                "verdict": "faithful",
                "affiliation": affiliation or "independent",
                "note": note,
                "date": today,
            }
            if orcid:
                row["orcid"] = orcid
            rows.append(row)
        if overlay_data is not None:
            ov = overlay_data.setdefault("overrides", {}).setdefault(submission_path, {})
            ov["review_status"] = "confirmed"
        return {
            "action": "t4_upgrade",
            "target_tier": "T4",
            "review_status": "confirmed",
            "zenodo_dry_run_command": f"python scripts/zenodo_publish.py --problem-id {pid} --dry-run",
        }

    if v == "not_new":
        if not (reference_url and reference_url.strip()):
            raise ValueError("not_new verdict requires reference_url pointing to the prior work")
        if overlay_data is not None:
            ov = overlay_data.setdefault("overrides", {}).setdefault(submission_path, {})
            ov["novelty_class"] = "known_reformalization"
            ov["review_status"] = "not_new"
            ov["reason"] = f"Independent reviewer @{rev}: already known ({reference_url.strip()}). {note}".strip()
            ov["reviewed_by"] = rev
            ov["reviewed_date"] = today
        return {
            "action": "relabel_known",
            "novelty_class": "known_reformalization",
            "points_multiplier": 0.0,
            "review_status": "not_new",
        }

    if v == "wrong":
        if overlay_data is not None:
            ov = overlay_data.setdefault("overrides", {}).setdefault(submission_path, {})
            ov["triage"] = "retracted"
            ov["novelty_class"] = "reproduction"
            ov["review_status"] = "issues_found"
            ov["reason"] = f"Retracted after expert review by @{rev}: {note}".strip()
            ov["reviewed_by"] = rev
            ov["reviewed_date"] = today
        retractions_entry = (
            f"- **{today} · `{pid}` (`{submission_path}`):** Retracted following expert review by `@{rev}` — {note}"
        )
        return {
            "action": "retract",
            "triage": "retracted",
            "points_multiplier": 0.0,
            "review_status": "issues_found",
            "retractions_entry": retractions_entry,
        }

    # minor_issues
    if overlay_data is not None:
        ov = overlay_data.setdefault("overrides", {}).setdefault(submission_path, {})
        ov["review_status"] = "issues_found"
        ov["review_note"] = f"@{rev}: {note}".strip()
    return {
        "action": "issues_found",
        "review_status": "issues_found",
    }


def build_all(
    web_dir: pathlib.Path,
    *,
    drafts_dir: pathlib.Path | None = None,
    packets: list[dict[str, Any]] | None = None,
    online_prior_art: bool = False,
) -> dict[str, Any]:
    """Write /review/, /data/review_queue.json, /feeds/review*.xml, and optional review_drafts/."""
    cat = sl.catalog()
    pkts = select_review_packets(online_prior_art=online_prior_art) if packets is None else list(packets)

    review_root = web_dir / "review"
    feeds_root = web_dir / "feeds"
    data_root = web_dir / "data"
    review_root.mkdir(parents=True, exist_ok=True)
    feeds_root.mkdir(parents=True, exist_ok=True)
    data_root.mkdir(parents=True, exist_ok=True)

    # /review/index.html
    (review_root / "index.html").write_text(render_review_index_html(pkts), encoding="utf-8", newline="\n")

    # /review/<problem-id>/<slug>/index.html + packet.json
    draft_files: list[str] = []
    by_domain: dict[str, list[dict[str, Any]]] = {}
    for p in pkts:
        pdir = review_root / p["problem_id"] / p["slug"]
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "packet.json").write_text(
            json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        (pdir / "index.html").write_text(render_packet_html(p), encoding="utf-8", newline="\n")
        by_domain.setdefault(_slugify(p.get("domain") or "general"), []).append(p)

        if drafts_dir is not None:
            ddir = drafts_dir / p["problem_id"] / p["slug"]
            ddir.mkdir(parents=True, exist_ok=True)
            drafts = generate_external_drafts(p, cat.get(p["problem_id"]))
            for fname, content in sorted(drafts.items()):
                out = ddir / fname
                out.write_text(content, encoding="utf-8", newline="\n")
                draft_files.append(f"{p['problem_id']}/{p['slug']}/{fname}")

    # /data/review_queue.json
    queue_payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(pkts),
        "statuses": list(REVIEW_STATUSES),
        "entries": [
            {
                "problem_id": p["problem_id"],
                "slug": p["slug"],
                "submission_path": p["submission_path"],
                "title": p["title"],
                "domain": p["domain"],
                "contributor": p["contributor"],
                "date": p["date"],
                "novelty_class": p["novelty_class"],
                "novelty_label": p["novelty_label"],
                "status": p["status"],
                "permanent_url": p["permanent_url"],
                "packet_url": f"/review/{p['problem_id']}/{p['slug']}/packet.json",
            }
            for p in pkts
        ],
    }
    (data_root / "review_queue.json").write_text(
        json.dumps(queue_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    # /feeds/review.xml + per-domain Atom feeds
    (feeds_root / "review.xml").write_text(
        render_atom_feed(pkts, title="Unsolved Science — Expert Review Queue", feed_path="/feeds/review.xml"),
        encoding="utf-8",
        newline="\n",
    )
    domain_feeds: list[str] = []
    for dslug, dpkts in sorted(by_domain.items()):
        fname = f"review-{dslug}.xml"
        (feeds_root / fname).write_text(
            render_atom_feed(
                dpkts,
                title=f"Unsolved Science — Expert Review ({dpkts[0]['domain']})",
                feed_path=f"/feeds/{fname}",
            ),
            encoding="utf-8",
            newline="\n",
        )
        domain_feeds.append(fname)

    return {
        "packet_count": len(pkts),
        "packets": [f"{p['problem_id']}/{p['slug']}" for p in pkts],
        "draft_files": draft_files,
        "domain_feeds": domain_feeds,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--web-dir", default=str(ROOT / "web"), help="Output web root (default: web/)")
    ap.add_argument("--drafts-dir", default="", help="Optional output directory for human-only outreach drafts")
    ap.add_argument("--online-prior-art", action="store_true", help="Enable live prior-art lookups")
    ap.add_argument("--json", action="store_true", help="Print JSON summary")
    args = ap.parse_args(argv)

    summary = build_all(
        pathlib.Path(args.web_dir),
        drafts_dir=pathlib.Path(args.drafts_dir) if args.drafts_dir else None,
        online_prior_art=args.online_prior_art,
    )
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"Review packets: {summary['packet_count']} generated, "
            f"{len(summary['draft_files'])} draft(s), {len(summary['domain_feeds'])} domain feed(s)."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
