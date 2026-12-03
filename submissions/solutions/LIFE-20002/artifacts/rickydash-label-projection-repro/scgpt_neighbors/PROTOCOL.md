# scGPT fallback neighbour count: locked follow-up protocol

Recorded 4 December 2026, Asia/Singapore. Contributor: RickyDash.

## Scope and evidence already seen

This is a focused LIFE-20002 specification/software audit of the existing Open Problems label-projection task, not a new method, scientific solution, or scGPT performance claim. Preserve catalog draft #3416 and the independently reviewable prior task patches.

Pinned task main: `f37b6048a071ee81280b05e4b5c582903fa6287b`; common submodule: `d2678f23bc1ac2ec0a87574b6622bbbc00828e6f`; Python core helpers: `1a25802f0a764a3edc7ec17947ac24c6d5c2a12d`. Current catalog upstream: `8d9dae2b209316a83b3815da95d7df77185dd7d0`. Previous evidence head: `58b87edd4f6fafbba665a73e8c50966a189660a8`.

Source review found `k = 10` overwritten by `for k in idx_list` in the default non-FAISS scGPT zero-shot classifier. A pre-protocol source-stage discovery executed the exact original AST helpers and voting block, without model imports or inference. For references 0..19 with labels A, nine B, ten A, twelve queries at 0.1 should all vote B (the ten unique nearest references contain 9 B and 1 A). The original categorical result is A,A,A followed by nine B; reversal changes six cell-ID-aligned predictions. Object labels raise IndexError at the zero-neighbour first query. These observations are disclosed discovery, not prospective results.

Fresh searches inspected all 42 task PRs/four issues, related task #2/#37/#38, upstream scGPT issues/PRs, and concurrent catalog contributions. No matching repair/report was found in those searches. The same loop is present in the upstream scGPT reference-mapping notebooks at `cebd6fae655b9c585a4807daa3ac31bb764f06b4` and official documentation. Upstream issue #135 concerns a different string-voting compatibility problem. Credit the Open Problems and scGPT authors; do not claim novel biology.

## Primary contract and planned repair

For fixed reference embeddings and training labels, each query must use the same intended ten-neighbour L2 vote. A cell's label must be invariant to query order and to evaluating other query cells separately or in chunks. Preserve existing distance sorting and pandas vote-tie conventions. Preserve all cells and label strings.

Extract the existing NumPy/pandas fallback into a small testable resource helper, keep the neighbour count separate from query position, and call it from the non-FAISS branch. Use positional label selection. Do not change embeddings, HVG selection, model parameters, preprocessing, scoring formulas, or the optional FAISS path. Empty-reference policy and broader numeric-input validation are outside this repair.

Regression fixtures will cover the disclosed tie-free example, permutations, singleton evaluation, query chunking, more than ten queries, different query clusters, categorical/object labels, unused categories/literal strings, fewer than ten references, and preservation of the existing tie convention. A recorded original-code challenge must fail on an incorrect prediction after successful setup, not on missing dependencies. Tests of extracted original AST nodes are source-stage execution, not a full original component run.

## Fixed official-resource replay

Use only the documented small prepared resource:
https://openproblems-data.s3.amazonaws.com/resources_test/common/cxg_immune_cell_atlas/dataset.h5ad
SHA-256: `ebd4d9fb921da72b505e219161f7c418fae9131123411cca635696b538106b5c`.

Use the original native processor with `seed=123`, `num_test_batches=1`, `obs_batch=batch`, `obs_label=cell_type`. Prior published work has already established 344 training cells from A31/A35, 256 query cells from A29, 30 observed training labels, 28 query labels, 27 shared, and one retained query cell with an unseen progenitor label. Those earlier facts and LR/KNN scores are not blinded. Verify identities, support, disjoint cell/batch partitions and supplied numeric fields again for this new replay.

Use the supplied 50-dimensional PCA fields strictly as fixed numeric fixtures for the post-embedding voting stage. They are NOT scGPT embeddings. Do not call resulting metrics scGPT benchmark scores or evidence about scGPT biological performance. The primary comparison is cell-ID-aligned prediction invariance and agreement with an independent fixed-ten-neighbour oracle.

Fix query orders before seeing new outcomes: canonical, reverse, rotate by 37 positions, and NumPy default_rng(20261204) permutation. Fix query chunk sizes: 1, 7, 64, and larger than the full query set. Compute original and candidate predictions for all orders/chunks and retain every outcome. Reorder outputs to canonical cell IDs only after prediction. Read held-out truth only for support analysis and scoring after all predictions have been saved; do not use it for fitting, neighbour selection, tuning, label mapping, or selecting a preferred order.

Report original task accuracy and macro/micro/weighted F1 for the fixed PCA replay, clearly separate from the prior LR/KNN baselines and full model inference. Retain ordered predictions, raw small score outputs, selected batches, input/source checksums, exact configurations, per-command exits and runtime/RSS. No class filtering, retuning, biological confidence interval or superiority claim.

## Execution and independent review

Use native Viash 0.9.7 where feasible for processor/scorers and the registered lightweight helper test. Pin Python 3.12 and the existing 31-package requirements. Do not download scGPT weights or install its full GPU stack for this bounded check. Standard full scGPT generic inference tests, Docker, Nextflow, FAISS and hosted CI remain unexecuted unless separately documented.

Run the complete bounded replay twice from fresh pinned sources/resource downloads in separate processes. Reuse the same pinned environment and identify this as software repetition, not independent-environment or biological replication. Independent review will inspect the actual source/patch, reproduce the original defect, reconstruct neighbour-vote expectations and all reported raw metrics, verify the source/data/argument boundaries and compare stable outputs. No timing result is a controlled performance comparison.

Save the patch, runnable code, pinned requirements, raw small outputs, reports and reviews under this directory. Keep large expression-bearing official inputs/splits outside Git. Validate current repro/submission schemas; passing them is packaging verification only. Category remains spec_audit with no milestone or scientific verifier claim. The existing LIFE-to-math_lean routing failure is not bypassed.

## Checkpoint and next action

At this checkpoint, source-stage discovery and duplicate/instruction audits are complete. No full scGPT model inference or official-resource voting replay has run. The next action is implementing the focused helper/regression, restoring the pinned lightweight environment, then executing and independently reviewing the fixed protocol. Existing completed experiments are not restarted.
