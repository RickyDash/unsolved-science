#!/usr/bin/env python3
"""Automatic prior-art check for Unsolved Science submissions (Pivot A1.2).

Search order:
  1. Local prior-art index (from Part B4 if present: Mathlib declarations +
     docstrings, AFP titles/abstracts, Formal Conjectures statements, OpenRSI
     Physics Commons titles). Works cleanly when absent.
  2. Card's own source paper / statement check (flags cards whose own source
     already answers the question -> suggests `known_reformalization`, 0 pts).
  3. Online APIs (ONLY when `--online` is passed; unit tests run offline with
     recorded fixtures):
       - arXiv (`export.arxiv.org/api/query`)
       - OpenAlex (`api.openalex.org/works?search=`)
       - Semantic Scholar (`api.semanticscholar.org/graph/v1/paper/search`)
       - Grokipedia first, Wikipedia API fallback (`en.wikipedia.org/w/api.php`)
       - Optional Loogle (`loogle.lean-lang.org/json?q=`) for Lean theorem names

Policy:
  - Never auto-rejects on fuzzy hits.
  - Declared `new_result` / `record_improvement` + strong hit (exact title /
    declaration match or card's own source states the result) -> action
    `needs-novelty-review`, not auto-mergeable, 0 points until cleared.
  - Declared class lower than `new_result` -> informational only.
  - API timeout / error degrades to status `unchecked`, NEVER to `novel`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Callable

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import submission_lib as sl  # noqa: E402

USER_AGENT = "UnsolvedSciencePriorArt/1.0 (+https://unsolvedscience.org)"
DEFAULT_TIMEOUT_S = 10.0
DEFAULT_RATE_LIMIT_S = 0.5
DEFAULT_INDEX_CANDIDATES = (
    ROOT / "seed" / "prior_art_index.json",
    ROOT / "data" / "prior_art_index.json",
    ROOT / "web" / "data" / "prior_art_index.json",
)
STRONG_HIT_THRESHOLD = 0.90
RELATED_HIT_THRESHOLD = 0.45

# Famous / canonical known-result signatures for exact-match checking in offline/local mode
_KNOWN_CANONICAL_PATTERNS: list[tuple[re.Pattern[str], str, str, str]] = [
    (
        re.compile(r"\bstrassen\b.*\b2\s*[x×]\s*2\b|\b2\s*[x×]\s*2\b.*\bstrassen\b|\brank[- ]?7\b.*\b2\s*[x×]\s*2\b", re.I),
        "grokipedia",
        "Strassen algorithm (1969): 2x2 matrix multiplication in 7 multiplications",
        "https://grokipedia.com/page/Strassen_algorithm",
    ),
    (
        re.compile(r"\bladerman\b.*\b3\s*[x×]\s*3\b|\b3\s*[x×]\s*3\b.*\brank[- ]?23\b", re.I),
        "arxiv",
        "Laderman (1976): noncommutative 3x3 matrix multiplication in 23 multiplications",
        "https://doi.org/10.1090/S0002-9904-1976-13988-2",
    ),
    (
        re.compile(r"\balphaevolve\b.*\brank[- ]?48\b|\b4\s*[x×]\s*4\b.*\brank[- ]?48\b.*\bcomplex\b", re.I),
        "arxiv",
        "AlphaEvolve (2025): rank-48 complex 4x4 matrix multiplication",
        "https://arxiv.org/abs/2506.13131",
    ),
    (
        re.compile(r"\b\[\[72,\s*12,\s*6\]\]\b|\bbivariate bicycle\b.*\b72\b", re.I),
        "arxiv",
        "Bravyi et al. (Nature 2024): [[72,12,6]] bivariate bicycle qLDPC code",
        "https://doi.org/10.1038/s41586-024-07107-7",
    ),
]

# Detects the #4 / #23 pattern where the card's own source paper or submission states the answer is published
_SOURCE_ANSWERS_RE = re.compile(
    r"\b("
    r"formalization of the published (?:answer|proof|theorem|result|counterexample)|"
    r"already (?:proved|proven|solved|resolved|answered) in (?:the )?(?:source|literature|paper)|"
    r"re-?formaliz(?:es|ing|ation) of (?:a )?known|"
    r"proved in the (?:source|original) paper|"
    r"theorem \d+(?:\.\d+)? of the source paper"
    r")\b",
    re.I,
)

_TOKEN_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "open",
    "problem", "problems", "theorem", "lemma", "proof", "lean", "mathlib", "using",
    "under", "between", "about", "paper", "result", "results", "show", "proves",
    "proved", "known", "bound", "bounds", "case", "cases", "solution", "milestone",
})


def _tokens(text: str) -> set[str]:
    return {t.lower() for t in re.findall(r"[A-Za-z0-9_]{3,}", text or "") if t.lower() not in _TOKEN_STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return round(inter / union, 4) if union else 0.0


def load_local_index(index_path: pathlib.Path | None = None) -> list[dict[str, Any]]:
    """Load Part B4 local prior-art index if present; return [] when absent."""
    candidates = [index_path] if index_path is not None else list(DEFAULT_INDEX_CANDIDATES)
    for cand in candidates:
        if cand is not None and cand.is_file():
            try:
                raw = json.loads(cand.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return []
            if isinstance(raw, list):
                return [r for r in raw if isinstance(r, dict)]
            if isinstance(raw, dict):
                entries = raw.get("entries") or raw.get("items") or []
                if isinstance(entries, list):
                    return [r for r in entries if isinstance(r, dict)]
    return []


def search_local_index(
    query_text: str,
    theorem_names: list[str],
    index_entries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Search a loaded local index (Mathlib, AFP, Formal Conjectures, OpenRSI)."""
    hits: list[dict[str, Any]] = []
    q_tokens = _tokens(query_text)
    q_norm = re.sub(r"\s+", " ", (query_text or "").strip().lower())
    decl_norms = {t.strip().lower() for t in theorem_names if t and t.strip()}
    decl_shorts = {d.split(".")[-1] for d in decl_norms}

    for entry in index_entries:
        source = str(entry.get("source") or "local_index")
        title = str(entry.get("title") or entry.get("name") or "").strip()
        text = str(entry.get("text") or entry.get("docstring") or entry.get("abstract") or "").strip()
        url = str(entry.get("url") or entry.get("ref") or "").strip()
        if not title and not text:
            continue

        title_low = title.lower()
        title_short = title_low.split(".")[-1]
        exact = False
        score = 0.0
        if title_low and (title_low in decl_norms or title_short in decl_shorts or title_low == q_norm):
            exact = True
            score = 1.0
        elif title_low and len(title_low) >= 18 and title_low in q_norm:
            exact = True
            score = 0.95
        else:
            score = _jaccard(q_tokens, _tokens(f"{title} {text}"))

        if exact or score >= RELATED_HIT_THRESHOLD:
            hits.append({
                "source": source,
                "title": title or text[:80],
                "url": url,
                "score": score,
                "match_kind": "exact" if exact else "fuzzy",
            })

    hits.sort(key=lambda h: (-h["score"], h["source"], h["title"]))
    return hits[:10]


def _check_canonical_known(query_text: str) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for pat, source, title, url in _KNOWN_CANONICAL_PATTERNS:
        if pat.search(query_text or ""):
            hits.append({
                "source": source,
                "title": title,
                "url": url,
                "score": 0.96,
                "match_kind": "exact",
            })
    return hits


def _check_card_source_answers(
    problem: dict[str, Any] | None,
    submission_text: str,
) -> dict[str, Any] | None:
    """Detect when the card's own source paper or statement already answers the question."""
    prob = problem or {}
    stmt = str(prob.get("statement") or "")
    status = str(prob.get("status") or "").lower()
    res_obj = prob.get("resolution") if isinstance(prob.get("resolution"), dict) else {}
    sources = prob.get("sources") if isinstance(prob.get("sources"), list) else []
    first_src = ""
    for s in sources:
        if isinstance(s, str) and s.strip():
            first_src = s.strip()
            break
        if isinstance(s, dict) and s.get("url"):
            first_src = str(s["url"]).strip()
            break

    if status in ("solved", "resolved_elsewhere") or res_obj.get("type") == "external":
        return {
            "source": "catalog_source",
            "title": f"Catalog marks problem as {status or 'externally resolved'}",
            "url": str(res_obj.get("source") or first_src),
            "score": 1.0,
            "match_kind": "card_source_answered",
        }
    if _SOURCE_ANSWERS_RE.search(submission_text or "") or _SOURCE_ANSWERS_RE.search(stmt):
        return {
            "source": "catalog_source",
            "title": "Submission or card states result is already proved in the source paper / literature",
            "url": first_src,
            "score": 0.98,
            "match_kind": "card_source_answered",
        }
    return None


def _default_http_get(url: str, timeout: float = DEFAULT_TIMEOUT_S) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, application/xml, text/html"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return int(resp.status), resp.read().decode("utf-8", errors="replace")


class _CachedFetcher:
    def __init__(
        self,
        fetcher: Callable[[str, float], tuple[int, str]] | None = None,
        cache_dir: pathlib.Path | None = None,
        rate_limit_s: float = DEFAULT_RATE_LIMIT_S,
        timeout_s: float = DEFAULT_TIMEOUT_S,
    ) -> None:
        self._fetcher = fetcher or _default_http_get
        self._cache_dir = cache_dir
        self._rate_limit_s = rate_limit_s
        self._timeout_s = timeout_s
        self._last_ts = 0.0

    def get(self, url: str) -> tuple[int, str]:
        if self._cache_dir is not None:
            key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
            cfile = self._cache_dir / f"{key}.json"
            if cfile.is_file():
                cached = json.loads(cfile.read_text(encoding="utf-8"))
                return int(cached["status"]), str(cached["body"])

        if self._rate_limit_s > 0 and self._last_ts > 0:
            elapsed = time.monotonic() - self._last_ts
            if elapsed < self._rate_limit_s:
                time.sleep(self._rate_limit_s - elapsed)
        self._last_ts = time.monotonic()

        status, body = self._fetcher(url, self._timeout_s)
        if self._cache_dir is not None:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
            (self._cache_dir / f"{key}.json").write_text(
                json.dumps({"url": url, "status": status, "body": body}),
                encoding="utf-8",
            )
        return status, body


def _query_online_sources(
    query: str,
    theorem_names: list[str],
    fetcher: _CachedFetcher,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Query arXiv, OpenAlex, Semantic Scholar, Grokipedia->Wikipedia, and Loogle."""
    hits: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    q_tokens = _tokens(query)
    q_enc = urllib.parse.quote_plus(query[:180])

    # 1. arXiv
    try:
        st, body = fetcher.get(f"https://export.arxiv.org/api/query?search_query=all:{q_enc}&max_results=5")
        if st == 200:
            root = ET.fromstring(body)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns):
                title = re.sub(r"\s+", " ", (entry.findtext("atom:title", default="", namespaces=ns) or "").strip())
                url = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
                score = _jaccard(q_tokens, _tokens(title))
                if score >= RELATED_HIT_THRESHOLD:
                    hits.append({
                        "source": "arxiv",
                        "title": title,
                        "url": url,
                        "score": score,
                        "match_kind": "exact" if score >= STRONG_HIT_THRESHOLD else "fuzzy",
                    })
    except Exception as exc:
        errors.append({"source": "arxiv", "error": str(exc)})

    # 2. OpenAlex
    try:
        st, body = fetcher.get(f"https://api.openalex.org/works?search={q_enc}&per-page=5")
        if st == 200:
            data = json.loads(body)
            for work in (data.get("results") or [])[:5]:
                title = str(work.get("title") or "").strip()
                url = str(work.get("doi") or work.get("id") or "").strip()
                score = _jaccard(q_tokens, _tokens(title))
                if score >= RELATED_HIT_THRESHOLD:
                    hits.append({
                        "source": "openalex",
                        "title": title,
                        "url": url,
                        "score": score,
                        "match_kind": "exact" if score >= STRONG_HIT_THRESHOLD else "fuzzy",
                    })
    except Exception as exc:
        errors.append({"source": "openalex", "error": str(exc)})

    # 3. Semantic Scholar
    try:
        st, body = fetcher.get(
            f"https://api.semanticscholar.org/graph/v1/paper/search?query={q_enc}&limit=5&fields=title,url,year"
        )
        if st == 200:
            data = json.loads(body)
            for work in (data.get("data") or [])[:5]:
                title = str(work.get("title") or "").strip()
                url = str(work.get("url") or "").strip()
                score = _jaccard(q_tokens, _tokens(title))
                if score >= RELATED_HIT_THRESHOLD:
                    hits.append({
                        "source": "semantic_scholar",
                        "title": title,
                        "url": url,
                        "score": score,
                        "match_kind": "exact" if score >= STRONG_HIT_THRESHOLD else "fuzzy",
                    })
    except Exception as exc:
        errors.append({"source": "semantic_scholar", "error": str(exc)})

    # 4. Grokipedia first, Wikipedia only as fallback
    grok_found = False
    slug = "_".join(re.findall(r"[A-Za-z0-9]+", query)[:4])
    if slug:
        try:
            gurl = f"https://grokipedia.com/page/{urllib.parse.quote(slug)}"
            st, body = fetcher.get(gurl)
            if st == 200 and "<title>" in body.lower():
                m = re.search(r"<title>(.*?)</title>", body, re.I | re.S)
                title = re.sub(r"\s+", " ", m.group(1)).strip() if m else slug
                score = _jaccard(q_tokens, _tokens(title))
                if score >= RELATED_HIT_THRESHOLD:
                    grok_found = True
                    hits.append({
                        "source": "grokipedia",
                        "title": title,
                        "url": gurl,
                        "score": score,
                        "match_kind": "exact" if score >= STRONG_HIT_THRESHOLD else "fuzzy",
                    })
        except Exception as exc:
            errors.append({"source": "grokipedia", "error": str(exc)})

    if not grok_found:
        try:
            wurl = (
                "https://en.wikipedia.org/w/api.php?action=query&list=search&format=json"
                f"&srlimit=3&srsearch={q_enc}"
            )
            st, body = fetcher.get(wurl)
            if st == 200:
                data = json.loads(body)
                for item in ((data.get("query") or {}).get("search") or [])[:3]:
                    title = str(item.get("title") or "").strip()
                    score = _jaccard(q_tokens, _tokens(title))
                    if score >= RELATED_HIT_THRESHOLD:
                        hits.append({
                            "source": "wikipedia",
                            "title": title,
                            "url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}",
                            "score": score,
                            "match_kind": "exact" if score >= STRONG_HIT_THRESHOLD else "fuzzy",
                        })
        except Exception as exc:
            errors.append({"source": "wikipedia", "error": str(exc)})

    # 5. Optional Loogle for Lean theorem names
    for thm in theorem_names[:2]:
        try:
            lurl = f"https://loogle.lean-lang.org/json?q={urllib.parse.quote_plus(thm)}"
            st, body = fetcher.get(lurl)
            if st == 200:
                data = json.loads(body)
                for h in (data.get("hits") or [])[:3]:
                    name = str(h.get("name") or "").strip()
                    if not name:
                        continue
                    exact = name.lower() == thm.lower() or name.lower().endswith("." + thm.lower())
                    hits.append({
                        "source": "loogle",
                        "title": name,
                        "url": f"https://loogle.lean-lang.org/?q={urllib.parse.quote_plus(name)}",
                        "score": 1.0 if exact else 0.7,
                        "match_kind": "exact" if exact else "fuzzy",
                    })
        except Exception as exc:
            errors.append({"source": "loogle", "error": str(exc)})

    hits.sort(key=lambda h: (-h["score"], h["source"], h["title"]))
    return hits[:15], errors


def check_prior_art(
    problem_id: str,
    summary: str,
    *,
    declared_class: str = "new_result",
    theorem_names: list[str] | None = None,
    problem: dict[str, Any] | None = None,
    index_entries: list[dict[str, Any]] | None = None,
    online: bool = False,
    fetcher: Callable[[str, float], tuple[int, str]] | None = None,
    cache_dir: pathlib.Path | None = None,
    rate_limit_s: float = DEFAULT_RATE_LIMIT_S,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> dict[str, Any]:
    """Run the prior-art check and return a structured report.

    Never auto-rejects on fuzzy hits. Degrades to `status: "unchecked"` on
    online API failure / timeout (never to `"novel"`).
    """
    thms = list(theorem_names or [])
    prob = problem if problem is not None else (sl.catalog().get(problem_id) or {})
    prob_title = str(prob.get("title") or "")
    combined_query = " ".join(x for x in (prob_title, summary) if x).strip()

    hits: list[dict[str, Any]] = []
    api_errors: list[dict[str, str]] = []
    checked_sources: list[str] = ["catalog_source", "canonical_known"]

    # 1. Local Part B4 index (when present)
    idx = index_entries if index_entries is not None else load_local_index()
    if idx:
        checked_sources.insert(0, "local_index")
        hits.extend(search_local_index(combined_query, thms, idx))

    # 2. Card's own source paper check (#4 / #23 pattern)
    card_hit = _check_card_source_answers(prob, summary)
    if card_hit is not None:
        hits.append(card_hit)

    # 3. Canonical known results check (offline exact signatures)
    hits.extend(_check_canonical_known(combined_query))

    # 4. Online APIs (only when requested)
    if online:
        checked_sources.extend(["arxiv", "openalex", "semantic_scholar", "grokipedia", "wikipedia"])
        if thms:
            checked_sources.append("loogle")
        cf = _CachedFetcher(fetcher=fetcher, cache_dir=cache_dir, rate_limit_s=rate_limit_s, timeout_s=timeout_s)
        online_hits, api_errors = _query_online_sources(combined_query, thms, cf)
        hits.extend(online_hits)

    # Deduplicate by (source, title)
    dedup: dict[tuple[str, str], dict[str, Any]] = {}
    for h in hits:
        key = (h["source"], h["title"])
        if key not in dedup or h["score"] > dedup[key]["score"]:
            dedup[key] = h
    final_hits = sorted(dedup.values(), key=lambda h: (-h["score"], h["source"], h["title"]))

    strong_hits = [h for h in final_hits if h["match_kind"] in ("exact", "card_source_answered") or h["score"] >= STRONG_HIT_THRESHOLD]
    card_source_answered = any(h["match_kind"] == "card_source_answered" for h in final_hits)
    claims_novel = declared_class in ("new_result", "record_improvement")

    # Determine status, action, suggested class, and auto-merge eligibility
    suggested_class: str | None = "known_reformalization" if card_source_answered else None
    labels_to_add: list[str] = []
    auto_mergeable = True
    points_hold = False

    if not claims_novel:
        status = "informational"
        action = "informational"
    elif strong_hits:
        status = "strong_hit_found"
        action = "needs-novelty-review"
        labels_to_add = ["needs-novelty-review"]
        auto_mergeable = False
        points_hold = True
    elif online and api_errors and not final_hits:
        # Critical rule: API timeout / failure degrades to "unchecked", NEVER "novel"
        status = "unchecked"
        action = "unchecked"
    else:
        status = "no_strong_hit"
        action = "pass"

    return {
        "problem_id": problem_id,
        "declared_class": declared_class,
        "status": status,
        "action": action,
        "auto_mergeable": auto_mergeable,
        "points_hold": points_hold,
        "labels": labels_to_add,
        "suggested_class": suggested_class,
        "checked_sources": checked_sources,
        "strong_hit_count": len(strong_hits),
        "hits": final_hits,
        "api_errors": api_errors,
    }


def extract_submission_inputs(path: pathlib.Path) -> tuple[str, str, str, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    pid = str(data.get("problem_id") or "")
    summary = str(data.get("summary") or "")
    nov = data.get("novelty") if isinstance(data.get("novelty"), dict) else {}
    declared = str(nov.get("class") or ("unlabeled" if data.get("contribution_type") in sl.NOVELTY_REQUIRED_TYPES else "informational"))
    theorems: list[str] = []
    payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
    if isinstance(payload.get("theorems"), list):
        theorems.extend(str(t) for t in payload["theorems"] if isinstance(t, str))
    proof_rel = data.get("proof_file")
    if isinstance(proof_rel, str) and proof_rel.endswith(".lean"):
        pfile = (path.parent / proof_rel)
        if pfile.is_file():
            txt = pfile.read_text(encoding="utf-8", errors="replace")
            theorems.extend(re.findall(r"(?m)^[ \t]*(?:theorem|lemma|def)\s+([A-Za-z_][A-Za-z0-9_.']*)", txt)[:20])
    # Deduplicate theorem names preserving order
    seen: set[str] = set()
    uniq_thms = [t for t in theorems if not (t in seen or seen.add(t))]
    return pid, summary, declared, uniq_thms


def _changed_submissions(base_ref: str) -> list[pathlib.Path]:
    res = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=AM", f"{base_ref}...HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return []
    out: list[pathlib.Path] = []
    for line in res.stdout.splitlines():
        p = ROOT / line.strip()
        if p.is_file() and sl.is_submission_file(p) and "solutions" in p.parts:
            out.append(p)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run prior-art check on submission JSON files.")
    ap.add_argument("files", nargs="*", help="Submission JSON file(s) to check.")
    ap.add_argument("--changed", default="", help="Check submission JSONs added/modified vs this git base ref.")
    ap.add_argument("--online", action="store_true", help="Enable online API queries (arXiv, OpenAlex, Semantic Scholar, Grokipedia/Wikipedia, Loogle).")
    ap.add_argument("--index", type=pathlib.Path, default=None, help="Optional local prior-art index JSON (from Part B4).")
    ap.add_argument("--cache-dir", type=pathlib.Path, default=None, help="Optional directory to cache online API responses.")
    ap.add_argument("--out", type=pathlib.Path, default=None, help="Write JSON report to this path.")
    args = ap.parse_args(argv)

    targets = [pathlib.Path(f) for f in args.files]
    if args.changed:
        targets.extend(_changed_submissions(args.changed))

    idx = load_local_index(args.index)
    reports: list[dict[str, Any]] = []
    for t in targets:
        if not t.is_file():
            continue
        try:
            pid, summary, declared, thms = extract_submission_inputs(t)
        except (OSError, json.JSONDecodeError) as exc:
            reports.append({"submission_path": sl.rel(t), "status": "unchecked", "error": str(exc)})
            continue
        rep = check_prior_art(
            pid,
            summary,
            declared_class=declared,
            theorem_names=thms,
            index_entries=idx,
            online=args.online,
            cache_dir=args.cache_dir,
        )
        rep["submission_path"] = sl.rel(t)
        reports.append(rep)

    payload = {
        "online": args.online,
        "local_index_entries": len(idx),
        "checked_count": len(reports),
        "needs_novelty_review": [r["submission_path"] for r in reports if r.get("action") == "needs-novelty-review"],
        "reports": reports,
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
