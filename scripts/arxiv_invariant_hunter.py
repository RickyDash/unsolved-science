#!/usr/bin/env python3
"""Autonomous Nightly ArXiv Invariant Hunter for Unsolved Science.

Industrializes the FORM-21939 pattern (finding subtle counterexamples to bounded lemmas,
implicit invariants, or worst-case/schedulability claims in fresh preprints):
  1. Queries the public arXiv Atom API for papers from the last 24-48h across target
     categories (`cs.DS`, `cs.LO`, `math.CO`, `quant-ph`, `q-bio.QM`, `cond-mat.mtrl-sci`).
  2. Filters abstracts for high-signal falsifiable keywords ("lemma", "bound", "conjecture",
     "algorithm", "worst-case", "schedulability", etc.).
  3. Extracts structured JSON target candidates via Hugging Face Inference API (`HF_TOKEN`,
     default `Qwen/Qwen2.5-Coder-7B-Instruct`) with a clean deterministic offline fallback.
  4. Deduplicates against our 6,680-problem catalog using `triage/decision_gate.py`
     (exact arXiv ID check + lexical cosine + optional HF embedding cosine similarity).
  5. Writes the vetted top-10 batch to `data/staging/arxiv_candidates.json`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Callable

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import submission_lib as sl  # noqa: E402
from triage.decision_gate import (  # noqa: E402
    HuggingFaceBackend,
    _cosine_vec,
    _local_tfidf_cosine,
)
from verifiers.registry import PLUGINS  # noqa: E402

ARXIV_API_URL = "https://export.arxiv.org/api/query"
USER_AGENT = "UnsolvedScience-InvariantHunter/1.0 (+https://unsolvedscience.org)"

TARGET_CATEGORIES: tuple[str, ...] = (
    "cs.DS",
    "cs.LO",
    "math.CO",
    "quant-ph",
    "q-bio.QM",
    "cond-mat.mtrl-sci",
)

DEFAULT_HF_MODEL = os.environ.get("INVARIANT_HUNTER_MODEL", "Qwen/Qwen2.5-Coder-7B-Instruct")
FALLBACK_HF_MODEL = "Qwen/Qwen2.5-7B-Instruct"
DEFAULT_OUT_PATH = ROOT / "data" / "staging" / "arxiv_candidates.json"
SCHEMA_PATH = ROOT / "schemas" / "arxiv-candidates.schema.json"

MAX_CANDIDATES_HARD_CAP = 10

VALID_DOMAINS: tuple[str, ...] = (
    "Formal Sciences",
    "Physical Sciences",
    "Life Sciences",
    "Health Sciences",
    "Social Sciences",
    "Arts & Humanities",
)
VALID_PLUGINS = frozenset(PLUGINS.keys())

CATEGORY_DEFAULTS: dict[str, tuple[str, str]] = {
    "cs.DS": ("Formal Sciences", "cs_algorithms"),
    "cs.LO": ("Formal Sciences", "math_lean"),
    "math.CO": ("Formal Sciences", "math_lean"),
    "quant-ph": ("Physical Sciences", "physics_quantum"),
    "q-bio.QM": ("Life Sciences", "bio_cellgemma"),
    "cond-mat.mtrl-sci": ("Physical Sciences", "chem_materials"),
}

# Primary required falsifiability signals
PRIMARY_SIGNALS: dict[str, float] = {
    "lemma": 0.24,
    "bound": 0.20,
    "conjecture": 0.24,
    "algorithm": 0.16,
    "worst-case": 0.24,
    "schedulability": 0.28,
}

# Secondary sharpening signals
SECONDARY_SIGNALS: dict[str, float] = {
    "invariant": 0.14,
    "counterexample": 0.16,
    "tight": 0.10,
    "upper bound": 0.12,
    "lower bound": 0.12,
    "necessary and sufficient": 0.14,
    "exact": 0.08,
    "arbitration": 0.14,
    "threshold": 0.10,
    "approximation": 0.10,
    "optimal": 0.08,
    "hardness": 0.10,
    "stability": 0.08,
}

NEGATIVE_SURVEY_RE = re.compile(
    r"\b(?:survey\s+of|overview\s+of|review\s+article|tutorial\s+on|editorial|book\s+chapter)\b",
    re.I,
)
ARXIV_ID_RE = re.compile(r"([0-9]{4}\.[0-9]{4,5}(?:v[0-9]+)?|[a-z-]+/[0-9]{7}(?:v[0-9]+)?)", re.I)

ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

HttpGetFn = Callable[[str, int], str]
HttpPostJsonFn = Callable[[str, dict[str, Any], dict[str, str], int], Any]


def _default_http_get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/atom+xml,text/xml"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _default_http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 35) -> Any:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT, **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def normalize_arxiv_id(raw: str) -> str:
    """Extract canonical arXiv identifier (strip URL prefix and version suffix)."""
    text = (raw or "").strip()
    m = ARXIV_ID_RE.search(text)
    if not m:
        return ""
    return re.sub(r"v\d+$", "", m.group(1), flags=re.I)


def build_arxiv_query_url(
    categories: tuple[str, ...] = TARGET_CATEGORIES,
    max_results: int = 100,
    start: int = 0,
) -> str:
    cat_expr = " OR ".join(f"cat:{c}" for c in categories)
    params = urllib.parse.urlencode(
        {
            "search_query": f"({cat_expr})",
            "start": start,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    return f"{ARXIV_API_URL}?{params}"


def _parse_iso_utc(ts: str) -> dt.datetime | None:
    s = (ts or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        parsed = dt.datetime.fromisoformat(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except ValueError:
        return None


def parse_arxiv_xml(
    xml_text: str,
    *,
    window_hours: int | None = 48,
    now: dt.datetime | None = None,
) -> list[dict[str, Any]]:
    """Parse arXiv Atom XML into normalized paper dicts, optionally filtering by recency window."""
    if not xml_text or not xml_text.strip():
        return []
    root = ET.fromstring(xml_text)
    ref_now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
    cutoff = (ref_now - dt.timedelta(hours=window_hours)) if window_hours is not None else None

    papers: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for entry in root.findall("atom:entry", ATOM_NS):
        raw_id = (entry.findtext("atom:id", default="", namespaces=ATOM_NS) or "").strip()
        paper_id = normalize_arxiv_id(raw_id)
        if not paper_id or paper_id in seen_ids:
            continue

        title = re.sub(r"\s+", " ", (entry.findtext("atom:title", default="", namespaces=ATOM_NS) or "").strip())
        abstract = re.sub(r"\s+", " ", (entry.findtext("atom:summary", default="", namespaces=ATOM_NS) or "").strip())
        published = (entry.findtext("atom:published", default="", namespaces=ATOM_NS) or "").strip()
        updated = (entry.findtext("atom:updated", default="", namespaces=ATOM_NS) or "").strip()

        if cutoff is not None:
            pub_dt = _parse_iso_utc(published) or _parse_iso_utc(updated)
            upd_dt = _parse_iso_utc(updated) or pub_dt
            latest_dt = max((d for d in (pub_dt, upd_dt) if d is not None), default=None)
            if latest_dt is None or latest_dt < cutoff:
                continue

        authors = [
            re.sub(r"\s+", " ", (a.findtext("atom:name", default="", namespaces=ATOM_NS) or "").strip())
            for a in entry.findall("atom:author", ATOM_NS)
        ]
        authors = [a for a in authors if a][:25]
        if not title or not abstract or not authors:
            continue

        prim_el = entry.find("arxiv:primary_category", ATOM_NS)
        primary_cat = (prim_el.attrib.get("term", "") if prim_el is not None else "").strip()
        cats = [
            c.attrib.get("term", "").strip()
            for c in entry.findall("atom:category", ATOM_NS)
            if c.attrib.get("term", "").strip()
        ]
        if not primary_cat and cats:
            primary_cat = cats[0]

        seen_ids.add(paper_id)
        papers.append(
            {
                "paper_id": paper_id,
                "arxiv_url": f"https://arxiv.org/abs/{paper_id}",
                "title": title,
                "abstract": abstract,
                "authors": authors,
                "published": published,
                "updated": updated,
                "primary_category": primary_cat,
                "categories": cats,
            }
        )
    return papers


def fetch_arxiv_papers(
    *,
    categories: tuple[str, ...] = TARGET_CATEGORIES,
    window_hours: int | None = 48,
    max_results: int = 100,
    now: dt.datetime | None = None,
    http_get: HttpGetFn | None = None,
) -> list[dict[str, Any]]:
    url = build_arxiv_query_url(categories=categories, max_results=max_results)
    getter = http_get or _default_http_get
    xml_text = getter(url, 25)
    return parse_arxiv_xml(xml_text, window_hours=window_hours, now=now)


def score_paper_signals(paper: dict[str, Any]) -> tuple[float, list[str]]:
    """Score a paper's abstract/title for bounded falsifiable lemma/invariant signals."""
    text = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
    matched_primary: list[str] = []
    matched_secondary: list[str] = []
    score = 0.0

    for kw, weight in PRIMARY_SIGNALS.items():
        if re.search(rf"\b{re.escape(kw)}s?\b", text):
            matched_primary.append(kw)
            score += weight

    if not matched_primary:
        return 0.0, []

    for kw, weight in SECONDARY_SIGNALS.items():
        if re.search(rf"\b{re.escape(kw)}s?\b", text):
            matched_secondary.append(kw)
            score += weight

    if NEGATIVE_SURVEY_RE.search(text):
        score *= 0.55

    # Small boost when concrete mathematical/quantitative bounds appear (e.g. O(...), <=, >=, n >=)
    if re.search(r"(?:o\([^)]{1,24}\)|<=|>=|\\le|\\ge|\b2\^|\bn\s*>=|\bpoly\(|\blog\s+n\b)", text):
        score += 0.08

    return round(min(score, 1.0), 4), matched_primary + matched_secondary


def filter_signal_papers(papers: list[dict[str, Any]], *, min_score: float = 0.16) -> list[dict[str, Any]]:
    """Keep papers matching at least one primary falsifiability signal, sorted by signal score."""
    out: list[dict[str, Any]] = []
    for p in papers:
        sc, sigs = score_paper_signals(p)
        if sc >= min_score and sigs:
            item = dict(p)
            item["signal_score"] = sc
            item["matched_signals"] = sigs
            out.append(item)
    out.sort(key=lambda x: (-x["signal_score"], x.get("published", ""), x["paper_id"]))
    return out


def _infer_domain_and_plugin(paper: dict[str, Any]) -> tuple[str, str]:
    cats = [paper.get("primary_category", ""), *(paper.get("categories") or [])]
    domain, plugin = "Formal Sciences", "math_lean"
    for c in cats:
        if c in CATEGORY_DEFAULTS:
            domain, plugin = CATEGORY_DEFAULTS[c]
            break
    blob = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
    if any(k in blob for k in ("climate", "atmosphere", "earth system", "ocean circulation", "ice sheet")):
        return "Physical Sciences", "climate_earth"
    if plugin == "cs_algorithms" and any(k in blob for k in ("lean 4", "formal proof", "logic", "satisfiability", "proof system")):
        return "Formal Sciences", "math_lean"
    if plugin == "math_lean" and any(k in blob for k in ("scheduling", "schedulability", "bus arbitration", "runtime", "approximation algorithm")):
        return "Formal Sciences", "cs_algorithms"
    return domain, plugin


def _pick_best_sentence(abstract: str) -> str:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", abstract.strip()) if len(s.strip()) >= 20]
    if not sentences:
        return abstract.strip()[:500]
    best = sentences[0]
    best_hits = -1
    all_kws = list(PRIMARY_SIGNALS) + list(SECONDARY_SIGNALS)
    for sent in sentences:
        low = sent.lower()
        hits = sum(2 if k in PRIMARY_SIGNALS else 1 for k in all_kws if re.search(rf"\b{re.escape(k)}s?\b", low))
        if hits > best_hits:
            best_hits = hits
            best = sent
    return best[:600]


def extract_candidate_offline(paper: dict[str, Any]) -> dict[str, Any]:
    """Deterministic offline extraction fallback (zero network, always schema-valid)."""
    domain, plugin = _infer_domain_and_plugin(paper)
    claim = _pick_best_sentence(paper["abstract"])
    if len(claim) < 20:
        claim = f"Paper claims a bounded result in {paper['title'][:220]}."
    sigs = paper.get("matched_signals") or []
    sig_str = ", ".join(sigs[:4]) if sigs else "bounded claim"

    if plugin == "cs_algorithms":
        invariant = (
            f"The stated {sig_str} guarantee holds across all admissible inputs, tie-breaking rules, "
            "and carry-in/boundary states without unstated regularity assumptions."
        )
        hint = (
            "Search small finite instances (n <= 8, non-uniform weights, non-synchronous release / carry-in jobs, "
            "or adversarial tie-breaking) with a Python/SMT counterexample script and formalize any violation in Lean 4."
        )
    elif plugin == "math_lean":
        invariant = (
            f"The claimed {sig_str} theorem holds universally over all boundary parameters without hidden "
            "non-degeneracy, parity, or small-n exceptions."
        )
        hint = (
            "Exhaustively test small boundary instances (n = 2..12, degenerate/disconnected graphs, extreme ratios) "
            "to hunt for edge-case counterexamples or missing hypotheses, then check in Lean 4."
        )
    elif plugin == "physics_quantum":
        invariant = (
            f"The claimed quantum {sig_str} bound holds across non-commuting error channels, finite-size codes, "
            "and boundary stabilizer weights."
        )
        hint = (
            "Test small qubit/code instances (n <= 16) under adversarial Pauli/correlated noise or degenerate "
            "Hamiltonians using exact statevector/GF(2) simulation."
        )
    elif plugin == "bio_cellgemma":
        invariant = (
            f"The quantitative {sig_str} model invariant generalizes across extreme parameter regimes, "
            "stiff kinetics, and out-of-distribution perturbations."
        )
        hint = (
            "Stress-test boundary concentration ratios, conservation-law edge cases, and non-convex regime transitions "
            "with reproducible numerical checks."
        )
    elif plugin == "chem_materials":
        invariant = (
            f"The material/chemical {sig_str} bound remains valid across strained lattices, defect stoichiometries, "
            "and boundary thermodynamic conditions."
        )
        hint = (
            "Probe extreme stoichiometries, low-symmetry polymorphs, or edge valence states with deterministic "
            "in-silico / RDKit / structure sanity checks."
        )
    else:
        invariant = f"The stated {sig_str} invariant holds at boundary parameter values without implicit assumptions."
        hint = "Construct small deterministic boundary test cases to check whether the stated bound can be violated."

    return {
        "paper_id": paper["paper_id"],
        "title": paper["title"][:400],
        "authors": list(paper["authors"])[:25],
        "domain": domain,
        "claim_or_lemma": claim[:1200],
        "implicit_invariant": invariant[:800],
        "suggested_verifier_plugin": plugin,
        "testable_edge_case_hint": hint[:1000],
        "arxiv_url": paper["arxiv_url"],
        "primary_category": paper.get("primary_category", ""),
        "published": paper.get("published", ""),
        "signal_score": float(paper.get("signal_score", 0.2)),
        "matched_signals": list(sigs),
        "extraction_mode": "offline_heuristic",
    }


def _strip_json_fences(raw: str) -> str:
    s = (raw or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", s, re.S)
    if m:
        return m.group(1).strip()
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        return s[start : end + 1]
    return s


def extract_candidate_with_hf(
    paper: dict[str, Any],
    *,
    hf_token: str | None = None,
    model: str = DEFAULT_HF_MODEL,
    http_post_json: HttpPostJsonFn | None = None,
) -> dict[str, Any]:
    """Extract structured candidate JSON using Hugging Face Inference API, with offline fallback."""
    token = (hf_token if hf_token is not None else os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_API_KEY") or "").strip()
    if not token:
        return extract_candidate_offline(paper)

    default_domain, default_plugin = _infer_domain_and_plugin(paper)
    system_prompt = (
        "You are an automated scientific counterexample scout. Given an arXiv paper's metadata and abstract, "
        "identify ONE concrete bounded lemma, worst-case bound, schedulability test, conjecture, or algorithm claim "
        "that could hide a subtle edge-case flaw (like an omitted carry-in job or degenerate boundary case). "
        "Return ONLY a single valid JSON object (no markdown, no prose) with exact keys: "
        '"paper_id", "title", "authors", "domain", "claim_or_lemma", "implicit_invariant", '
        '"suggested_verifier_plugin", "testable_edge_case_hint". '
        f'Allowed "domain": {list(VALID_DOMAINS)}. '
        f'Allowed "suggested_verifier_plugin": {sorted(VALID_PLUGINS)}.'
    )
    user_prompt = json.dumps(
        {
            "paper_id": paper["paper_id"],
            "title": paper["title"],
            "authors": paper["authors"][:10],
            "primary_category": paper.get("primary_category", ""),
            "abstract": paper["abstract"][:2600],
        },
        ensure_ascii=False,
    )

    poster = http_post_json or _default_http_post_json
    headers = {"Authorization": f"Bearer {token}"}
    endpoints = [
        ("https://router.huggingface.co/v1/chat/completions", model),
        (f"https://api-inference.huggingface.co/models/{model}/v1/chat/completions", model),
    ]
    if model != FALLBACK_HF_MODEL:
        endpoints.append(("https://router.huggingface.co/v1/chat/completions", FALLBACK_HF_MODEL))

    for url, mdl in endpoints:
        payload = {
            "model": mdl,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 550,
        }
        try:
            res = poster(url, payload, headers, 35)
            content = ""
            if isinstance(res, dict) and isinstance(res.get("choices"), list) and res["choices"]:
                msg = res["choices"][0].get("message") or {}
                content = str(msg.get("content") or "")
            elif isinstance(res, list) and res and isinstance(res[0], dict):
                content = str(res[0].get("generated_text") or "")
            if not content:
                continue
            parsed = json.loads(_strip_json_fences(content))
            if not isinstance(parsed, dict):
                continue

            domain = str(parsed.get("domain") or default_domain).strip()
            if domain not in VALID_DOMAINS:
                domain = default_domain
            plugin = str(parsed.get("suggested_verifier_plugin") or default_plugin).strip().lower()
            if plugin not in VALID_PLUGINS:
                plugin = default_plugin

            authors_raw = parsed.get("authors")
            authors = (
                [str(a).strip() for a in authors_raw if str(a).strip()][:25]
                if isinstance(authors_raw, list) and authors_raw
                else list(paper["authors"])[:25]
            )

            cand = {
                "paper_id": paper["paper_id"],
                "title": str(parsed.get("title") or paper["title"]).strip()[:400],
                "authors": authors or list(paper["authors"])[:25],
                "domain": domain,
                "claim_or_lemma": str(parsed.get("claim_or_lemma") or "").strip()[:1200],
                "implicit_invariant": str(parsed.get("implicit_invariant") or "").strip()[:800],
                "suggested_verifier_plugin": plugin,
                "testable_edge_case_hint": str(parsed.get("testable_edge_case_hint") or "").strip()[:1000],
                "arxiv_url": paper["arxiv_url"],
                "primary_category": paper.get("primary_category", ""),
                "published": paper.get("published", ""),
                "signal_score": float(paper.get("signal_score", 0.2)),
                "matched_signals": list(paper.get("matched_signals") or []),
                "extraction_mode": "hf_inference",
            }
            if not validate_candidate(cand):
                return cand
        except Exception:
            continue

    return extract_candidate_offline(paper)


def validate_candidate(cand: dict[str, Any]) -> list[str]:
    """Strict structural validation matching schemas/arxiv-candidates.schema.json."""
    errors: list[str] = []
    if not isinstance(cand, dict):
        return ["candidate must be a JSON object"]

    allowed_keys = {
        "paper_id",
        "title",
        "authors",
        "domain",
        "claim_or_lemma",
        "implicit_invariant",
        "suggested_verifier_plugin",
        "testable_edge_case_hint",
        "arxiv_url",
        "primary_category",
        "published",
        "signal_score",
        "matched_signals",
        "extraction_mode",
        "max_catalog_similarity",
    }
    extra = sorted(set(cand.keys()) - allowed_keys)
    if extra:
        errors.append(f"unexpected keys: {extra}")

    pid = str(cand.get("paper_id") or "")
    if not re.match(r"^([0-9]{4}\.[0-9]{4,5}(v[0-9]+)?|[a-z-]+/[0-9]{7}(v[0-9]+)?)$", pid):
        errors.append(f"invalid paper_id: {pid!r}")

    for field, min_len, max_len in (
        ("title", 5, 400),
        ("claim_or_lemma", 15, 1200),
        ("implicit_invariant", 10, 800),
        ("testable_edge_case_hint", 15, 1000),
    ):
        val = cand.get(field)
        if not isinstance(val, str) or not (min_len <= len(val.strip()) <= max_len):
            errors.append(f"{field} must be a string of length {min_len}..{max_len}")

    authors = cand.get("authors")
    if not isinstance(authors, list) or not (1 <= len(authors) <= 25) or not all(isinstance(a, str) and a.strip() for a in authors):
        errors.append("authors must be a non-empty list of strings (1..25)")

    if cand.get("domain") not in VALID_DOMAINS:
        errors.append(f"invalid domain: {cand.get('domain')!r}")

    if cand.get("suggested_verifier_plugin") not in VALID_PLUGINS:
        errors.append(f"invalid suggested_verifier_plugin: {cand.get('suggested_verifier_plugin')!r}")

    if "signal_score" in cand:
        sc = cand["signal_score"]
        if isinstance(sc, bool) or not isinstance(sc, (int, float)) or not (0.0 <= float(sc) <= 1.0):
            errors.append("signal_score must be a number in [0.0, 1.0]")

    if "max_catalog_similarity" in cand:
        sim = cand["max_catalog_similarity"]
        if isinstance(sim, bool) or not isinstance(sim, (int, float)) or not (0.0 <= float(sim) <= 1.0):
            errors.append("max_catalog_similarity must be a number in [0.0, 1.0]")

    return errors


def validate_staging_batch(batch: dict[str, Any]) -> list[str]:
    """Validate full staging payload against schema constraints (incl. hard top-10 cap)."""
    errors: list[str] = []
    if not isinstance(batch, dict):
        return ["batch must be a JSON object"]
    required_top = {
        "schema_version",
        "generated_at",
        "window_hours",
        "categories",
        "model",
        "max_candidates",
        "stats",
        "candidates",
    }
    missing = sorted(required_top - set(batch.keys()))
    if missing:
        errors.append(f"missing top-level keys: {missing}")
    if batch.get("schema_version") != "1.0":
        errors.append("schema_version must be '1.0'")
    cands = batch.get("candidates")
    if not isinstance(cands, list):
        errors.append("candidates must be a list")
    else:
        if len(cands) > MAX_CANDIDATES_HARD_CAP:
            errors.append(f"candidates length {len(cands)} exceeds hard cap {MAX_CANDIDATES_HARD_CAP}")
        for i, c in enumerate(cands):
            for err in validate_candidate(c):
                errors.append(f"candidates[{i}]: {err}")

    # Optional jsonschema check when installed in CI/local environment
    try:
        import jsonschema  # type: ignore[import-untyped]

        if SCHEMA_PATH.is_file():
            schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
            validator = jsonschema.Draft202012Validator(schema)
            for err in validator.iter_errors(batch):
                errors.append(f"jsonschema: {err.message}")
    except ImportError:
        pass
    return errors


def _extract_catalog_arxiv_ids(catalog: dict[str, dict[str, Any]]) -> set[str]:
    ids: set[str] = set()
    for prob in catalog.values():
        blob_parts = [str(prob.get("title") or ""), str(prob.get("statement") or "")]
        for src in prob.get("sources") or []:
            if isinstance(src, str):
                blob_parts.append(src)
            elif isinstance(src, dict):
                blob_parts.append(str(src.get("url") or ""))
                blob_parts.append(str(src.get("id") or ""))
        blob = " ".join(blob_parts)
        if "arxiv" in blob.lower():
            for m in ARXIV_ID_RE.finditer(blob):
                nid = normalize_arxiv_id(m.group(1))
                if nid:
                    ids.add(nid)
    return ids


def deduplicate_candidates(
    candidates: list[dict[str, Any]],
    *,
    catalog: dict[str, dict[str, Any]] | None = None,
    lexical_threshold: float = 0.72,
    embedding_threshold: float = 0.85,
    batch_threshold: float = 0.78,
    use_hf_embeddings: bool = False,
    hf_backend: HuggingFaceBackend | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Deduplicate extracted candidates against the existing catalog using triage/decision_gate.py."""
    cat = catalog if catalog is not None else sl.catalog()
    existing_arxiv_ids = _extract_catalog_arxiv_ids(cat)

    # Pre-build lightweight searchable text strings for catalog problems
    cat_texts: list[tuple[str, str]] = []
    for pid, prob in cat.items():
        title = str(prob.get("title") or "")
        stmt = str(prob.get("statement") or "")
        if stmt.startswith("Peer-reviewed open frontier ("):
            stmt = ""
        cat_texts.append((pid, f"{title} {stmt[:400]}".strip()))

    embedder = hf_backend or (HuggingFaceBackend() if use_hf_embeddings else None)
    emb_cache: dict[str, list[float] | None] = {}

    def _get_emb(key: str, text: str) -> list[float] | None:
        if embedder is None or not use_hf_embeddings:
            return None
        if key not in emb_cache:
            emb_cache[key] = embedder.embed(text)
        return emb_cache[key]

    kept: list[dict[str, Any]] = []
    kept_ids: set[str] = set()
    kept_texts: list[str] = []
    dropped = 0

    for cand in candidates:
        pid = cand["paper_id"]
        if pid in existing_arxiv_ids or pid in kept_ids:
            dropped += 1
            continue

        cand_text = f"{cand['title']} {cand['claim_or_lemma']}"

        # Check intra-batch near-duplicate first
        if any(_local_tfidf_cosine(cand_text, kt) >= batch_threshold for kt in kept_texts):
            dropped += 1
            continue

        # Fast lexical cosine scan via triage/decision_gate._local_tfidf_cosine
        top_matches: list[tuple[float, str, str]] = []
        max_sim = 0.0
        for cat_pid, ctext in cat_texts:
            sim = _local_tfidf_cosine(cand_text, ctext)
            if sim > max_sim:
                max_sim = sim
            if sim >= 0.35:
                top_matches.append((sim, cat_pid, ctext))

        if max_sim >= lexical_threshold:
            dropped += 1
            continue

        # Optional HF embedding verification on the closest lexical neighbors
        is_emb_dup = False
        if use_hf_embeddings and top_matches:
            top_matches.sort(key=lambda x: -x[0])
            c_vec = _get_emb(f"cand:{pid}", cand_text)
            if c_vec is not None:
                for _, cat_pid, ctext in top_matches[:3]:
                    p_vec = _get_emb(f"cat:{cat_pid}", ctext)
                    if p_vec is not None:
                        esim = _cosine_vec(c_vec, p_vec)
                        if esim > max_sim:
                            max_sim = esim
                        if esim >= embedding_threshold:
                            is_emb_dup = True
                            break
        if is_emb_dup:
            dropped += 1
            continue

        enriched = dict(cand)
        enriched["max_catalog_similarity"] = round(min(max(max_sim, 0.0), 1.0), 4)
        kept.append(enriched)
        kept_ids.add(pid)
        kept_texts.append(cand_text)

    return kept, dropped


def run_hunt(
    *,
    categories: tuple[str, ...] = TARGET_CATEGORIES,
    window_hours: int | None = 48,
    max_results: int = 100,
    max_candidates: int = MAX_CANDIDATES_HARD_CAP,
    model: str = DEFAULT_HF_MODEL,
    offline: bool = False,
    dry_run: bool = False,
    xml_text: str | None = None,
    now: dt.datetime | None = None,
    catalog: dict[str, dict[str, Any]] | None = None,
    http_get: HttpGetFn | None = None,
    http_post_json: HttpPostJsonFn | None = None,
    hf_backend: HuggingFaceBackend | None = None,
    out_path: pathlib.Path | None = DEFAULT_OUT_PATH,
) -> dict[str, Any]:
    """Execute the full Invariant Hunter pipeline and return the validated staging batch."""
    cap = max(1, min(int(max_candidates), MAX_CANDIDATES_HARD_CAP))
    ref_now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)

    if xml_text is not None:
        fetched = parse_arxiv_xml(xml_text, window_hours=window_hours, now=ref_now)
    else:
        fetched = fetch_arxiv_papers(
            categories=categories,
            window_hours=window_hours,
            max_results=max_results,
            now=ref_now,
            http_get=http_get,
        )

    signaled = filter_signal_papers(fetched)
    use_hf = (not offline) and (not dry_run) and bool(os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_API_KEY"))

    # Extract up to 25 highest-signal papers before deduplication so top-10 stays full
    extracted: list[dict[str, Any]] = []
    for paper in signaled[:25]:
        if use_hf:
            cand = extract_candidate_with_hf(paper, model=model, http_post_json=http_post_json)
        else:
            cand = extract_candidate_offline(paper)
        if not validate_candidate(cand):
            extracted.append(cand)

    deduped, dropped = deduplicate_candidates(
        extracted,
        catalog=catalog,
        use_hf_embeddings=use_hf,
        hf_backend=hf_backend,
    )

    deduped.sort(
        key=lambda c: (
            -float(c.get("signal_score", 0.0)),
            0 if c.get("extraction_mode") == "hf_inference" else 1,
            c.get("published", ""),
            c["paper_id"],
        )
    )
    staged = deduped[:cap]

    batch = {
        "schema_version": "1.0",
        "generated_at": ref_now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_hours": int(window_hours) if window_hours is not None else 48,
        "categories": list(categories),
        "model": model if use_hf else "offline-heuristic",
        "max_candidates": cap,
        "stats": {
            "fetched": len(fetched),
            "signal_matched": len(signaled),
            "extracted": len(extracted),
            "deduplicated": dropped,
            "staged": len(staged),
        },
        "candidates": staged,
    }

    errs = validate_staging_batch(batch)
    if errs:
        raise ValueError("Invalid staging batch produced: " + "; ".join(errs))

    if out_path is not None and not dry_run:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(batch, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    return batch


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(DEFAULT_OUT_PATH), help="Output JSON staging file path")
    ap.add_argument("--window-hours", type=int, default=48, help="Recency window in hours (default: 48)")
    ap.add_argument("--max-results", type=int, default=100, help="Max arXiv feed entries to inspect")
    ap.add_argument("--max-candidates", type=int, default=MAX_CANDIDATES_HARD_CAP, help="Max staged candidates (cap: 10)")
    ap.add_argument("--model", default=DEFAULT_HF_MODEL, help="Hugging Face model for structured extraction")
    ap.add_argument("--xml-fixture", default="", help="Optional local Atom XML file instead of live arXiv query")
    ap.add_argument("--offline", action="store_true", help="Disable HF API calls (deterministic local mode)")
    ap.add_argument("--dry-run", action="store_true", help="Run without writing output file or calling HF API")
    ap.add_argument("--json", action="store_true", help="Print full JSON batch to stdout")
    args = ap.parse_args(argv)

    xml_text = pathlib.Path(args.xml_fixture).read_text(encoding="utf-8") if args.xml_fixture else None
    batch = run_hunt(
        window_hours=args.window_hours,
        max_results=args.max_results,
        max_candidates=args.max_candidates,
        model=args.model,
        offline=args.offline,
        dry_run=args.dry_run,
        xml_text=xml_text,
        out_path=pathlib.Path(args.out),
    )
    if args.json:
        print(json.dumps(batch, indent=2, ensure_ascii=False))
    else:
        st = batch["stats"]
        print(
            f"Invariant Hunter ({batch['model']}): fetched={st['fetched']}, "
            f"signal_matched={st['signal_matched']}, extracted={st['extracted']}, "
            f"deduplicated={st['deduplicated']}, staged={st['staged']} (cap={batch['max_candidates']})."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
