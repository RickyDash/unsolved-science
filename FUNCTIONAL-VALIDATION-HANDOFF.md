# Functional measurement research handoff

2 December 2026. Each row represents a separate result ready for scientific review. Cloud authenticated as RickyDash and pushed the fork branches. GitHub declined Cloud's upstream draft PR creation with HTTP 403. The authorized Mac can use the branch heads below. The submissions contain aggregate results and publicly downloadable source references.

| Ready fork branch | Checked result | Checks that passed |
| --- | --- | --- |
| [Actigraph and AHA](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-actigraph-aha) · [Pinned report](https://github.com/RickyDash/unsolved-science/blob/68d9565daafc5d1f6a98459cdcbc52e873279447/submissions/solutions/HLTH-20772/artifacts/rickydash-actigraph-aha/REPORT.md) | 50 participants with unilateral cerebral palsy. Adding bilateral wrist asymmetry to age and MACS lowered same-session held-out AHA RMSE from 9.57 to 7.00 units. The 95% participant-bootstrap interval for the 2.56-unit gain was 0.94–4.59. | Fresh download and byte-identical rerun, independent XML decoding and alternative fits including all bootstrap intervals, manifest checksum validation, submission schema and changed-file CI. The project’s online prior-art checker returned unchecked after partial API errors. |

The Actigraph result concerns a cross-sectional measurement in a structured assessment. The workbook has no therapy or follow-up measurements. The KU Leuven tactile and proprioceptive dataset is listed as restricted access in the DOI metadata. The closed audit #2482 and its copy in batch #3526 concern loopholes in a synthetic therapy model. The Actigraph branch contains a distinct patient-held-out test. No advisory lease was acquired. [Closed audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3526) · [Open workbook](https://doi.org/10.5281/zenodo.4061996) · [KU Leuven access metadata](https://api.datacite.org/dois/10.48804/BCKRKL)

## Authorized Mac submission

The website’s empirical workflow uses draft PRs for human review. The following commands run in an existing Unsolved Science checkout authenticated as RickyDash. Check for an existing PR for the branch immediately before submission.

```sh
gh pr list --repo Okidoki9903/unsolved-science --state all --head RickyDash:research/hlth-20772-actigraph-aha
git fetch https://github.com/RickyDash/unsolved-science.git refs/heads/research/hlth-20772-actigraph-aha
git show FETCH_HEAD:submissions/solutions/HLTH-20772/artifacts/rickydash-actigraph-aha/REPORT.md > /tmp/actigraph-aha-pr.md
gh pr create --repo Okidoki9903/unsolved-science --base main --head RickyDash:research/hlth-20772-actigraph-aha --draft --title '[HLTH-20772] Validate wrist asymmetry against held-out AHA scores' --body-file /tmp/actigraph-aha-pr.md
```
