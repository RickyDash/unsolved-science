#!/usr/bin/env python3
"""GitHub-native expert-review routing helper (Pivot A5.2).

Opens ONE idempotent GitHub issue per eligible merged submission (`new_result`,
`record_improvement`, `contested_claim_check`, or `new_record`) with:
  - Title:  Expert review requested: <ID> <short title>
  - Labels: `expert-review` + domain label (created if missing, NEVER deleted)
  - Marker: `<!-- review-request:v1 -->` (idempotent across reruns)
  - Mentions: up to 5 matching watchers from `.github/watchers.json` (0 if absent)

Strictly talks ONLY to `https://api.github.com/`. Never posts to any external host.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_review_packets as brp  # noqa: E402

GITHUB_API_BASE = "https://api.github.com"
REVIEW_REQUEST_MARKER = "<!-- review-request:v1 -->"
MAX_WATCHER_MENTIONS = 5
DEFAULT_WATCHERS_PATH = ROOT / ".github" / "watchers.json"

Requester = Callable[[str, str, dict[str, Any] | None], tuple[int, Any]]


def _assert_github_api_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.netloc.lower() != "api.github.com":
        raise ValueError(f"Refusing non-GitHub API URL: {url!r}")


def _default_requester(token: str) -> Requester:
    def _req(method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
        url = f"{GITHUB_API_BASE}{path}"
        _assert_github_api_url(url)
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "unsolved-science-review-router/1.0",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body)
            except json.JSONDecodeError:
                parsed = {"message": body}
            return exc.code, parsed

    return _req


def load_watchers(path: pathlib.Path | None = None) -> list[dict[str, Any]]:
    """Load optional `.github/watchers.json`. Returns [] cleanly when absent."""
    target = path or DEFAULT_WATCHERS_PATH
    if not target.is_file():
        return []
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rows = raw.get("watchers") if isinstance(raw, dict) else raw
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def match_watchers(
    packet: dict[str, Any],
    watchers: list[dict[str, Any]],
    *,
    max_mentions: int = MAX_WATCHER_MENTIONS,
) -> list[str]:
    """Return up to `max_mentions` unique handles matching domain/subdomain/tags, excluding submitter."""
    domain = str(packet.get("domain") or "").strip().lower()
    subdomain = str(packet.get("subdomain") or "").strip().lower()
    pid = str(packet.get("problem_id") or "").strip().lower()
    submitter = str(packet.get("contributor") or "").strip().lower()
    targets = {t for t in (domain, subdomain, pid) if t}
    matched: list[str] = []
    seen: set[str] = set()
    for w in watchers:
        handle = str(w.get("handle") or w.get("github_handle") or "").strip().lstrip("@")
        if not handle or handle.lower() == submitter or handle.lower() in seen:
            continue
        w_domains = {str(x).strip().lower() for x in (w.get("domains") or []) if str(x).strip()}
        w_tags = {str(x).strip().lower() for x in (w.get("tags") or []) if str(x).strip()}
        if (w_domains & targets) or (w_tags & targets) or ("*" in w_domains):
            seen.add(handle.lower())
            matched.append(handle)
            if len(matched) >= max_mentions:
                break
    return matched


def _domain_label(domain: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (domain or "general").lower()).strip("-")
    return f"domain:{slug or 'general'}"


def ensure_label(repo: str, name: str, color: str, description: str, requester: Requester) -> None:
    encoded = urllib.parse.quote(name, safe="")
    status, _ = requester("GET", f"/repos/{repo}/labels/{encoded}", None)
    if status == 200:
        return
    if status == 404:
        requester(
            "POST",
            f"/repos/{repo}/labels",
            {"name": name, "color": color, "description": description},
        )


def build_issue_body(packet: dict[str, Any], mentions: list[str]) -> str:
    imp = packet.get("impact") or {}
    lines = [
        REVIEW_REQUEST_MARKER,
        f"<!-- submission-path:{packet['submission_path']} -->",
        "",
        f"## Expert review requested: `{packet['problem_id']}`",
        "",
        f"- **Problem:** {packet['title']}",
        f"- **Novelty class (provisional):** `{packet['novelty_class']}` ({packet['novelty_label']})",
        f"- **Domain:** {packet['domain']}",
        f"- **Submission:** `{packet['submission_path']}`",
        f"- **Review packet:** {packet['permanent_url']}",
        f"- **Reproduce in one command:** `{packet['reproduce_command']}`",
        "",
        "### Plain-language summary",
        str(imp.get("in_plain_words") or packet["technical_statement"]["submission_summary"]),
        "",
        "### Declared limitations",
        str(packet.get("limitations") or ""),
        "",
        "### How to submit a review (flows into Tier 4)",
        f"Use the [Expert Review form]({packet['review_form_url']}) or reply with your verdict "
        "(`confirms | minor_issues | wrong | not_new`), affiliation/ORCID, and conflict-of-interest check.",
    ]
    if mentions:
        lines += ["", "### Domain watchers", " ".join(f"@{h}" for h in mentions)]
    return "\n".join(lines) + "\n"


def open_review_issue_for_packet(
    packet: dict[str, Any],
    *,
    repo: str,
    token: str = "",
    watchers_path: pathlib.Path | None = None,
    requester: Requester | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Idempotently open one GitHub issue for an eligible review packet."""
    req = requester or _default_requester(token)
    watchers = load_watchers(watchers_path)
    mentions = match_watchers(packet, watchers)
    labels = ["expert-review", _domain_label(packet.get("domain") or "general")]
    short_title = str(packet["title"])[:64].strip()
    title = f"Expert review requested: {packet['problem_id']} {short_title}"
    body = build_issue_body(packet, mentions)

    if dry_run:
        return {"action": "dry_run", "title": title, "labels": labels, "mentions": mentions, "body": body}

    status, existing = req("GET", f"/repos/{repo}/issues?labels=expert-review&state=all&per_page=100", None)
    if status == 200 and isinstance(existing, list):
        sub_marker = f"<!-- submission-path:{packet['submission_path']} -->"
        for iss in existing:
            iss_body = str(iss.get("body") or "")
            if REVIEW_REQUEST_MARKER in iss_body and sub_marker in iss_body:
                return {
                    "action": "skipped_existing",
                    "issue_number": iss.get("number"),
                    "url": iss.get("html_url"),
                    "mentions": mentions,
                }

    ensure_label(repo, "expert-review", "5319e7", "Machine-checked discovery awaiting external domain review", req)
    ensure_label(repo, labels[1], "1d76db", f"Domain routing label ({packet.get('domain')})", req)

    c_status, created = req(
        "POST",
        f"/repos/{repo}/issues",
        {"title": title, "body": body, "labels": labels},
    )
    if c_status not in (200, 201):
        raise RuntimeError(f"GitHub issue creation failed ({c_status}): {created}")
    return {
        "action": "created",
        "issue_number": created.get("number"),
        "url": created.get("html_url"),
        "labels": labels,
        "mentions": mentions,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=brp.REPO_SLUG)
    ap.add_argument("--submission-path", action="append", default=[], help="Limit to specific merged submission path(s)")
    ap.add_argument("--watchers", default=str(DEFAULT_WATCHERS_PATH))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    import os
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token and not args.dry_run:
        print("GITHUB_TOKEN is required unless --dry-run is set", file=sys.stderr)
        return 1

    packets = brp.select_review_packets(online_prior_art=False)
    wanted = {p.replace("\\", "/") for p in args.submission_path if p.strip()}
    if wanted:
        packets = [p for p in packets if p["submission_path"] in wanted]

    results = []
    for pkt in packets:
        res = open_review_issue_for_packet(
            pkt,
            repo=args.repo,
            token=token,
            watchers_path=pathlib.Path(args.watchers),
            dry_run=args.dry_run,
        )
        results.append({"submission_path": pkt["submission_path"], **res})
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
