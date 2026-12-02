# Functional measurement research handoff

2 December 2026. Each row links a separate checked result. RickyDash opened [upstream PR #3956](https://github.com/Okidoki9903/unsolved-science/pull/3956) for the Actigraph branch through GitHub’s website after the earlier Cloud connector request returned HTTP 403. The other branches are available for review on the fork. The public artifacts contain aggregate comparisons and reproducible source references.

| Ready fork branch | Checked result | Checks that passed |
| --- | --- | --- |
| [Actigraph and AHA](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-actigraph-aha) · [Pinned report](https://github.com/RickyDash/unsolved-science/blob/68d9565daafc5d1f6a98459cdcbc52e873279447/submissions/solutions/HLTH-20772/artifacts/rickydash-actigraph-aha/REPORT.md) | 50 participants with unilateral cerebral palsy. Adding bilateral wrist asymmetry to age and MACS lowered same-session held-out AHA RMSE from 9.57 to 7.00 units. The 95% participant-bootstrap interval for the 2.56-unit gain was 0.94–4.59. | Fresh download and byte-identical rerun, independent XML decoding and alternative fits including all bootstrap intervals, manifest checksum validation, submission schema and changed-file CI. The project’s online prior-art checker returned unchecked after partial API errors. |
| [HABIT and timed hand function](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-habit-dexterity) · [Pinned report](https://github.com/RickyDash/unsolved-science/blob/699981e7053c79d5809cfc9ab433a04093738b1e/submissions/solutions/HLTH-20772/artifacts/rickydash-habit-dexterity/REPORT.md) | After 30 hours of HABIT, 8 of 21 complete, uniquely identified children changed in opposite directions on the affected-hand Jebsen and Nine-Hole Peg timed assessments (38.1%, exact 95% interval 18.1–61.6%). The same eight were discordant when either candidate duplicate row was retained (8/22). | Pinned public workbook freshly retrieved, byte-identical rerun, independent workbook XML and scoring check, manifest checksum validation, submission schema and changed-file CI. Online prior-art coverage was partial. |
| [Longitudinal wrist movement and AHA](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-wrist-change) · [Pinned report](https://github.com/RickyDash/unsolved-science/blob/f9172225ac467a74e812af0362800da716834a04/submissions/solutions/HLTH-20772/artifacts/rickydash-wrist-change/REPORT.md) | For 13 returning children over 3.82 years, change in daily-life wrist movement correlated 0.396 with change in clinical AHA units (95% bootstrap interval −0.240 to 0.831). Wrist and AHA changes agreed in direction in 2/5 children meeting the AHA measurement-error threshold. Adding the wrist change increased held-out RMSE from 5.10 to 5.34 AHA units. | Fresh public DOCX and byte-identical replay, independent XML reader, reconstruction from side-specific counts, replication of all 9,999 bootstrap draws and held-out regressions, manifest and submission checks, changed-file CI. Online prior-art coverage was partial. |
| [Finger-sequence learning benchmark](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-sequence-ranks) · [Pinned report](https://github.com/RickyDash/unsolved-science/blob/e039de617392f784ac9f9c23e31f0d5eb30be166/submissions/solutions/HLTH-20772/artifacts/rickydash-sequence-ranks/REPORT.md) | The source reported p=0.049 for bilateral vs contralateral CST groups. The three-versus-three comparison had complete separation, giving exact two-sided p=2/20=0.10. The card’s distinct bilateral-versus-pooled-unilateral contrast gave 17.5/18 pairwise wins and p=4/84 using the printed ranks. | Fresh pinned UCL manuscript and byte-identical replay, independent reconstruction of rank order from bar geometry, two exact enumerations and every printed-tie ordering; manifest, submission schema and changed-file CI. Online prior-art coverage was partial. |
| [Blinded hand-assessment response in the Friel trial](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-therapy-response) · [Pinned report](https://github.com/RickyDash/unsolved-science/blob/eb1661dbcd7141fefb2805ca7f39986dbb2203de/submissions/solutions/HLTH-20772/artifacts/rickydash-therapy-response/REPORT.md) | Among 79 children after CIMT or HABIT, including published CST class changed held-out Brier error for a five-unit AHA gain from 0.163403 to 0.163347. The exact conditional p-value was 0.146. Figure 2 confirms the 40 CIMT and 39 HABIT denominators in Table 1; the prose reverses them. | Fresh public PDF and XML, independent figure and table counts, byte-identical output, all held-out scores, all 588 admissible responder tables, manifest, schema and local changed-file CI. The online prior-art scan was partial. |
| [MS disability milestone denominators](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20771-pira-edss-denominators) · [Pinned report](https://github.com/RickyDash/unsolved-science/blob/7e489bd4e2c6b36c6f3b342ef9663f33398cf641/submissions/solutions/HLTH-20771/artifacts/rickydash-pira-edss-denominators/REPORT.md) | The published caption gives 4,401 of 29,410 people reaching EDSS 6 (14.96%). None of the 18 PIRA performance rows can reproduce all five rounded metrics with those patient counts. The authors’ recommended rule requires an outcome frequency of 24.92%–25.02% under standard unweighted metrics. The analytic populations or weighting remain unknown. | Fresh source XML, byte-identical output, separately parsed primary HTML, independent integer counts and continuous bounds, manifest, current submission schema and changed-file CI. Offline and online prior-art checks ran with an empty index and partial online coverage. The advisory claim returned HTTP 403 and release confirmed no open lease. |
| [Plasma levodopa and patient-held-out tapping](https://github.com/RickyDash/unsolved-science/tree/research/bio-10044-plasma-tapping) · [Pinned report](https://github.com/RickyDash/unsolved-science/blob/05fa004c0912fe2ac15011d04c735f9e4b661f95/submissions/solutions/BIO-10044/artifacts/rickydash-plasma-tapping/REPORT.md) | Across 26 people with Parkinson’s and 230 paired observations, adding plasma concentration to time and pre-dose tapping changed held-out RMSE from 26.95 to 27.10 taps/min. The reduction was −0.15 (95% refitted bootstrap interval −0.81 to +0.28). A 30-minute lag also gave a small increase in error. | Pinned source archive with byte-identical replay, original ModelDB download, independent MATLAB decoding, direct singular-value least-squares fits and both refitted intervals, manifest, current submission schema and changed-file CI. The advisory lease attempt returned 403 and release confirmed no lease. Offline and online prior-art coverage was partial. |

The Actigraph result concerns a cross-sectional measurement in a structured assessment. The workbook has no therapy or follow-up measurements. The KU Leuven tactile and proprioceptive dataset is listed as restricted access in the DOI metadata. The closed audit #2482 and its copy in batch #3526 concern loopholes in a synthetic therapy model. The Actigraph branch contains a distinct patient-held-out test. No advisory lease was acquired. [Closed audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3526) · [Open workbook](https://doi.org/10.5281/zenodo.4061996) · [KU Leuven access metadata](https://api.datacite.org/dois/10.48804/BCKRKL)

The HABIT comparison concerns test completion times immediately before and after treatment. Its small single cohort and lack of repeatability thresholds limit interpretation of any one child’s change. [Source article and data](https://doi.org/10.1371/journal.pone.0313018)

For the MS registry check, each baseline and confirmation family has a different compatible range. Definition-specific cell counts would distinguish selection from other explanations. [Primary clinical paper and Table 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC12477792/) · [Earlier synthetic-model audit](https://github.com/Okidoki9903/unsolved-science/pull/2481)

## Authorized Mac submission

GitHub shows the Actigraph PR open, with the requested commit `68d9565daafc5d1f6a98459cdcbc52e873279447` against `Okidoki9903:main`. Use that existing PR for this result. [PR #3956](https://github.com/Okidoki9903/unsolved-science/pull/3956)

Upstream’s [submission and catalog validator](https://github.com/Okidoki9903/unsolved-science/actions/runs/46875003858/job/143438759138), prior-art check and reproducibility job passed. Its separate scientific-domain triage returned “Unrecognized bio/health payload format (expected depmap, flusight, or cell_response_prediction).” The submitted artifact is a measured functional assessment and has a reproducibility manifest. The triage job has no matching adapter for this type of result. The clinical interpretation awaits scientific review. [Triage run](https://github.com/Okidoki9903/unsolved-science/actions/runs/46875003911/job/143438759227)

The remaining commands describe the Mac submission path for the other fork branches. Check the live upstream PR list before using a command.

For the HABIT branch, use the all-state check and the pinned report as the PR body.

```sh
gh pr list --repo Okidoki9903/unsolved-science --state all --head RickyDash:research/hlth-20772-habit-dexterity
git fetch https://github.com/RickyDash/unsolved-science.git refs/heads/research/hlth-20772-habit-dexterity
git show FETCH_HEAD:submissions/solutions/HLTH-20772/artifacts/rickydash-habit-dexterity/REPORT.md > /tmp/habit-dexterity-pr.md
gh pr create --repo Okidoki9903/unsolved-science --base main --head RickyDash:research/hlth-20772-habit-dexterity --draft --title '[HLTH-20772] Check individual agreement of timed dexterity outcomes after HABIT' --body-file /tmp/habit-dexterity-pr.md
```

For the longitudinal wrist study use the following branch.

```sh
gh pr list --repo Okidoki9903/unsolved-science --state all --head RickyDash:research/hlth-20772-wrist-change
git fetch https://github.com/RickyDash/unsolved-science.git refs/heads/research/hlth-20772-wrist-change
git show FETCH_HEAD:submissions/solutions/HLTH-20772/artifacts/rickydash-wrist-change/REPORT.md > /tmp/wrist-change-pr.md
gh pr create --repo Okidoki9903/unsolved-science --base main --head RickyDash:research/hlth-20772-wrist-change --draft --title '[HLTH-20772] Test longitudinal wrist movement against clinical AHA change' --body-file /tmp/wrist-change-pr.md
```

For the measured motor-learning reference use this branch.

```sh
gh pr list --repo Okidoki9903/unsolved-science --state all --head RickyDash:research/hlth-20772-sequence-ranks
git fetch https://github.com/RickyDash/unsolved-science.git refs/heads/research/hlth-20772-sequence-ranks
git show FETCH_HEAD:submissions/solutions/HLTH-20772/artifacts/rickydash-sequence-ranks/REPORT.md > /tmp/sequence-ranks-pr.md
gh pr create --repo Okidoki9903/unsolved-science --base main --head RickyDash:research/hlth-20772-sequence-ranks --draft --title '[HLTH-20772] Check exact evidence for the finger-sequence learning benchmark' --body-file /tmp/sequence-ranks-pr.md
```

For the Friel trial use the following branch.

```sh
gh pr list --repo Okidoki9903/unsolved-science --state all --head RickyDash:research/hlth-20772-therapy-response
git fetch https://github.com/RickyDash/unsolved-science.git refs/heads/research/hlth-20772-therapy-response
git show FETCH_HEAD:submissions/solutions/HLTH-20772/artifacts/rickydash-therapy-response/REPORT.md > /tmp/therapy-response-pr.md
gh pr create --repo Okidoki9903/unsolved-science --base main --head RickyDash:research/hlth-20772-therapy-response --draft --title '[HLTH-20772] Test held-out prediction of measured hand response after intensive therapy' --body-file /tmp/therapy-response-pr.md
```

For the MS registry result, compare the verified fork branch with upstream main. The submission, report, runnable proof and source checksums are in the comparison. [Open comparison](https://github.com/Okidoki9903/unsolved-science/compare/main...RickyDash:unsolved-science:research/hlth-20771-pira-edss-denominators)

The Parkinson’s branch tests a common relationship across patients for one selected 26-person cohort. It uses the observed touchscreen test as the reference and has a separate Mac submission comparison. [Open comparison](https://github.com/Okidoki9903/unsolved-science/compare/main...RickyDash:unsolved-science:research/bio-10044-plasma-tapping) · [Source study](https://doi.org/10.1371/journal.pone.0229729)
