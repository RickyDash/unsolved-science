# Can change in wrist movement estimate change in assisting-hand performance?

In 13 children with unilateral cerebral palsy followed from preschool to school age, the correlation between changes in daily-life wrist magnitude ratio and clinician-scored Assisting Hand Assessment (AHA) was **0.396**. Its 95% participant-bootstrap interval ranged from **−0.240 to 0.831**. Five children had an AHA change large enough to reach the paper’s five-unit threshold. The wrist ratio moved in the same direction in two of those five. Adding the wrist change to a model trained on the other children increased the error in estimating AHA change by 0.25 AHA units. [Source paper](https://doi.org/10.1080/17518423.2026.2756586) · [Version 1 data](https://doi.org/10.6084/m9.figshare.34943926.v1)

## Why this pair of measures

Hwang and Kwon previously related wrist magnitude-ratio variables to standardized hand assessments across 63 observations of 21 children at short intervals. They suggested the ratio could help monitor changes in hand function. Hwang, You and Kwon subsequently followed 13 returning participants across baseline visits of two rehabilitation trials, on average 3.82 years apart. They reported similar group-level stability of magnitude ratio and AHA and explicitly left the correlation of individual changes untested. The analyses answer different questions. This check uses the later time interval and the two different measurement methods. The linked trials and earlier research share a clinical setting, and the design does not establish an external validation cohort for the earlier study. [Earlier study](https://doi.org/10.1186/s12887-024-04724-z) · [Longitudinal study](https://doi.org/10.1080/17518423.2026.2756586)

At each visit, both wrists wore ActiGraph wGT3X-BT accelerometers during habitual activity from Friday through Sunday. The reported magnitude ratio is the natural log of affected-side average activity counts divided by less-affected-side average counts. A higher value means more relative affected-side movement. The AHA uses observation of effective assisting-hand performance during a standardized bimanual task, on a 0–100 scale. Additional Files 3 and 4 in the published supplement provide the two measurements, identified by child and visit. We recovered the primary paper’s means (wrist ratio −0.454 to −0.494, AHA 63.0 to 63.8) and its four detectable AHA increases and one decrease. All 26 published log ratios matched a calculation from the printed side-specific counts within 0.0005. [Supplement and codebook](https://doi.org/10.6084/m9.figshare.34943926.v1)

## Individual comparisons

| Comparison | Estimate |
| --- | ---: |
| Spearman correlation across children at preschool visit | 0.544 |
| Spearman correlation across children at school-age visit | 0.426 |
| Spearman correlation of within-child changes | 0.396 |
| Range of change correlations when one child is removed | 0.229 to 0.536 |
| Wrist and AHA change in the same direction among children with an absolute AHA change ≥5 units | 2/5 (40%, exact 95% interval 5.3%–85.3%) |

We calculated follow-up minus baseline for each measure. The primary correlation uses average ranks and the printed precision of both variables. Its percentile interval resamples the entire paired record for each child and recalculates ranks on every draw (9,999 draws, seed 20772). The other eight children fell below the published AHA measurement-error threshold. Among the five who reached it, three wrist changes had the opposite sign and none were zero. The threshold concerns detectable change on AHA. Changes in the wrist ratio were classified by sign, with no established wrist repeatability threshold in this cohort. [AHA measurement reliability](https://doi.org/10.2340/16501977-0448) · [Threshold used by the source paper](https://doi.org/10.1080/17518423.2026.2756586)

## Held-out estimation

| Rule for estimating a child’s AHA change | RMSE, AHA units | Mean absolute error, AHA units |
| --- | ---: | ---: |
| Carry baseline AHA forward (zero change) | 4.78 | 3.92 |
| Use the mean AHA change of the other 12 children | 5.10 | 4.46 |
| Estimate from wrist-ratio change using a line fitted to the other 12 children | 5.34 | 4.52 |

Each child contributed exactly one held-out error per rule. Removing one child and repeating the entire comparison gave a range from −0.56 to +0.15 units for the RMSE gain from adding the wrist change to the training mean. The held-out wrist model uses movement from both visits, so it estimates concurrent AHA change. The source’s similar group averages and the positive rank correlations at each visit leave considerable uncertainty about how closely individual changes track. [Study and sampling frame](https://doi.org/10.1080/17518423.2026.2756586)

## Scope and reproduction

The fixed pair and analysis plan were recorded locally after reading the paper and before extracting the outcome tables. This was a retrospective analysis. Thirteen children returned with complete measures at both visits. Clinical maturation, daily context, intervention exposure and measurement noise can all affect these changes. The data lack a comparison group for treatment effects, individual CST mapping and repeated wrist assessments under stable conditions. The cross-validated numbers apply to this selected cohort. The wide intervals support both weak tracking and a substantial positive association. HLTH-20772 requires an independently measured motor-change endpoint. This result tests substitution of free-living wrist asymmetry for a clinical change score in a longitudinal interval and leaves the parent therapy-response model open. [Parent card](https://unsolvedscience.org/problems/#HLTH-20772) · [Closed synthetic-model audit](https://github.com/Okidoki9903/unsolved-science/pull/2482)

The project’s offline and online prior-art runs returned zero strong hits. Several online services returned HTTP 403 or 429, and the offline index included no local entries. The upstream PR searches, claims, verified results, milestones, empirical track, Graveyard and primary literature were checked separately. PRs #2482 and #3526 audit a synthetic therapy model. The fork’s Beani AHA study concerns one structured-session measurement, and its HABIT dexterity study compares two timed clinical tests in a different archive. [Audit batch](https://github.com/Okidoki9903/unsolved-science/pull/3526) · [Beani study check](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-actigraph-aha) · [HABIT study check](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-habit-dexterity)

With Python 3.12 and curl, run these commands from this directory.

```sh
python -m pip install -r requirements.txt
python audit.py /tmp/wrist-aha-supplement.docx --fetch --out /tmp/wrist-aha-result.json
python crosscheck.py /tmp/wrist-aha-supplement.docx /tmp/wrist-aha-result.json
cmp result.json /tmp/wrist-aha-result.json
```

The SHA-256 digest is pinned in the program and manifest. The independent verifier uses another Word XML reader, reconstructs the ratios from the printed wrist counts, and checks all aggregate statistics and bootstrap endpoints using separate rank, regression and binomial calculations.
