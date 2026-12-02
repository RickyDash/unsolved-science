# Donor isolation in label-projection holdouts

The LIFE-20002 label-projection processor selects query cells by membership
in the configured batch column. Its common input contract requires a batch
field and leaves biological donor identity unspecified. This audit tests whether
the default grouping actually isolates annotated donors in both fixtures used
by the existing PCA-scope contribution.

| Prepared fixture | Held-out group sizes | Shared donors | Shared source datasets |
| --- | --- | --- | --- |
| Human immune | 256, 181, 163 | 0 in all three folds | 1 per fold |
| Mouse pancreatic islet | 266, 123, 211 | 0 in all three folds | 1 per fold |

Every observed batch corresponds to exactly one annotated donor in these
fixtures and vice versa. Across all six default folds, each reference/query
pair comes from the same source dataset. The two fixtures therefore reproduce
the donor-isolation result in separate studies, with each individual fold
evaluating within-study transfer. The human folds also contain 5, 14, and 16
query cells from tissues absent in their respective references. The mouse
fixture contains one tissue.

As a positive control, use the same membership rule with `tissue` as the
grouping column. The human fixture gives 15 valid one-tissue folds. They
separate tissue values and cell IDs, yet every one of the 600 query cells has
its annotated donor represented in the corresponding reference. The mouse
fixture has no valid one-tissue fold. The control uses real annotations and an
alternative grouping allowed by the processor's configurable column. It is a
counterfactual, with no classifier training or score comparisons.

## Check to add

For exhaustive one-group holdout, donor isolation holds exactly when every
validated biological donor key belongs to a single observed group. If a key
belongs to two or more groups, holding out any one of those groups places that
donor on both sides. If each key belongs to one group, its cells all enter the
same side. This also suffices for holding out several groups at once. Group
disjointness and donor disjointness are different checks.

Record the actual grouping column and the provenance of the biological donor
key. For a run reported as donor-held-out, check donor intersections in every
published split and reject missing or overlapping donor keys. For a run
reported as source-dataset-held-out, check source dataset intersections
separately. Report the experimental unit alongside any uncertainty estimates.
The local audit namespaces donor IDs by dataset within these fixtures. A
cross-study audit needs a verified mapping for donors or specimens reused
across datasets.

## Reproduce

Use Python 3.12 and install the pinned requirements with
`python -m pip install -r requirements.txt`. Download the two Open Problems
test resources in `repro.json` in manifest order. The original inputs are
served from the benchmark's archived test resources. No expression matrices
are included in this contribution.

```sh
python audit.py immune.h5ad mouse.h5ad > rerun.json
cmp results.json rerun.json
python verify.py immune.h5ad mouse.h5ad
```

The audit checks input SHA-256 before reading row metadata and enumerates
every observed group. The second implementation checks the reported
overlap counts from group-by-donor contingency tables. Both use the archived
annotations as supplied. The observations cover three annotated donor keys
per fixture and do not quantify the effects of overlap on scores or verify
physical specimen identities.

## Sources and prior work

- Open Problems supplies the prepared fixtures. The manifest freezes their
  exact SHA-256 values. The underlying annotations are credited to CELLxGENE
  and the original studies under CC BY 4.0. The server reported last-modified
  dates of 2024-10-02 (human) and 2024-03-06 (mouse).
  [Human study](https://doi.org/10.1126/science.abl5197),
  [mouse study](https://doi.org/10.1038/s42255-023-00876-x),
  [CELLxGENE reuse](https://github.com/chanzuckerberg/cellxgene-census#reuse).
- The audited membership rule and input requirements are pinned to
  `f37b6048a071ee81280b05e4b5c582903fa6287b`.
  [Processor](https://github.com/openproblems-bio/task_label_projection/blob/f37b6048a071ee81280b05e4b5c582903fa6287b/src/data_processors/process_dataset/script.py),
  [input contract](https://github.com/openproblems-bio/task_label_projection/blob/f37b6048a071ee81280b05e4b5c582903fa6287b/src/api/file_common_dataset.yaml).
- The catalog audit covers batch integration and perturbation prediction.
  The label-projection submissions cover split determinism and validity,
  label encodings, and PCA fitting scope, including macro-F1 and numerical
  follow-ups. This audit reuses the PCA fixtures and checks the annotated
  biological unit behind each split.
  [#484](https://github.com/Okidoki9903/unsolved-science/pull/484),
  [#3416](https://github.com/Okidoki9903/unsolved-science/pull/3416),
  [#3823](https://github.com/Okidoki9903/unsolved-science/pull/3823),
  [#3825](https://github.com/Okidoki9903/unsolved-science/pull/3825).
