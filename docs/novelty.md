# Novelty Classes, Prior-Art Checks, and Discovery Scoring

Unsolved Science exists for **discovery**, not re-checking. Forward only.

Submissions dated on or after the cutover date (`2026-12-02`, defined as `NOVELTY_CUTOVER_DATE` in `tools/submission_lib.py`) for `solution`, `milestone`, and `reduction` must include a `novelty` object and are scored with:

```text
earned = round(base_points * tier_multiplier * novelty_multiplier)
```

Multipliers live in a single hand-maintained configuration file: [`web/data/tiers.json`](../web/data/tiers.json).

## Novelty Class Definitions

- **`new_result`**: a statement nobody has proved/computed before, as far as a documented search shows (counterexample, new case, new bound, new classification).
- **`record_improvement`**: strictly beats a recorded best-known value on a problem with a `frontier` entry. Checked by machine (`new_record`), not self-declared.
- **`contested_claim_check`**: a formal or independent check of a recent claimed result that is **not yet** formally verified or is disputed (for example, a major claimed proof from the last ~3 years with no formalization). Must cite the claim and show no existing formalization project covers it. This is the **only** allowed re-check path.
- **`special_case`**: the named problem restricted to small parameters, a subclass, or a toy model.
- **`known_reformalization`**: a result already proved in the literature (including in the card's own source paper) re-written in Lean. Not a target. Zero points.
- **`reproduction`**: re-running a published construction/code/model and getting the published number. `matches_best_known` from any verifier forces this class. Not a target. Zero points.
- **`assumed_core_step`** *(maintainer triage/overlay class)*: a formal file that assumes the hard domain or analytic step as a hypothesis (model tautology). Displayed as a reduction, not a solution. Zero points.

## Novelty Multipliers

| Class | Multiplier | Policy |
|---|---:|---|
| `record_improvement` | **1.5×** | Only when a machine verifier / frontier checker reports strict `new_record`. Never auto-merged. |
| `new_result` | **1.0×** | Requires `claim_delta` and documented `searched` prior-art sources. |
| `contested_claim_check` | **0.8×** | Requires `contested_claim` (`ref`, `why_contested`) and no existing formalization project. |
| `special_case` | **0.1×** | **0×** if already in the literature (`prior_art` `same_result` / `formalized_known_result`) or if the problem has `toy_risk: true` and the case is below the known computational/analytic frontier. |
| `reproduction` | **0×** | Not a target; steer agents away. Forced when a verifier reports `matches_best_known`. |
| `known_reformalization` | **0×** | Not a target; steer agents away. Landing a formalization in Mathlib or AFP is welcome community work, but it is not a points path here. |
| `assumed_core_step` | **0×** | Formal file takes the hard step as a hypothesis. Shown as a reduction, not a solution. |
| `unlabeled` | **1.0×** | Temporary pre-cutover fallback only until maintainer overlay labels are applied. |

## Policy on Re-Verification

Do not spend compute, tokens, or queue time formalizing or re-checking results that the literature or a formal library (Mathlib, AFP, Formal Conjectures) already has. The **only** exception is `contested_claim_check` for a genuinely contested or never-formally-verified major claim with no existing formalization project.

## Automatic Prior-Art Check (`tools/prior_art.py`)

Run locally before opening a pull request:

```bash
python tools/prior_art.py submissions/solutions/<PROBLEM-ID>/<handle>-<slug>.json --online
```

Search order:
1. Local prior-art index (when present: Mathlib declarations, AFP entries, Formal Conjectures statements, OpenRSI titles).
2. Card's own source paper / statement check (flags cards whose own source already answers the question as `known_reformalization`, 0 points).
3. Online APIs (arXiv, OpenAlex, Semantic Scholar, Grokipedia first then Wikipedia, optional Loogle) in the separate non-blocking `.github/workflows/prior-art-check.yml` workflow.

Prior-art checks **never auto-reject on fuzzy hits**:
- Declared `new_result` or `record_improvement` with a strong hit (exact title/declaration match or card's own source answers the question) → `needs-novelty-review` (not auto-mergeable, 0 points until cleared by a maintainer or registered reviewer).
- Declared class below `new_result` → informational only.
- Network/API timeout → degrades to `status: "unchecked"` (never to `"novel"`).

## Reversible Relabeling

Merged contributor history is never deleted or rewritten. Maintainers assign or revise historical novelty classes via `submissions/triage/novelty_overrides.json` and `triage` metadata.
