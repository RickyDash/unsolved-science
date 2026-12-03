# Applying a wrist-asymmetry cutoff across infant age groups

The 28% wrist-activity cutoff selected at 3–5 months detected **7 of 10** assessments with asymmetric hand function at 7.5–12 months. The operating point selected within that older group detected **9 of 10** and flagged **2 of 19** assessments with symmetrical hand function. Combining the published scatterplot and empirical receiver operating characteristic (ROC) curve bounds false positives at the earlier cutoff at **0–1 of 19**. Applying the earlier cutoff cost two detections and avoided one or two false positives in these 29 assessments. The authors reported within-age areas under the ROC curve of 0.96, 0.93 and 0.88. Those ranking results alone do not give the performance of a fixed cutoff in another age group. [Verhage et al., Tables 2–3 and Figure 3](https://doi.org/10.1080/01942638.2023.2218478) · [Authors’ ROC supplement, version 1](https://doi.org/10.6084/m9.figshare.23522947.v1)

## Measurements and scope

Fifty infants with perinatal brain injury contributed 82 assessments. During about ten minutes of structured play, Actical accelerometers recorded activity at both wrists. The wrist index was 100 times the difference between ipsilesional and contralesional mean activity counts divided by their sum. A trained occupational therapist scored the video using the Hand Assessment for Infants (HAI). The study applied age-dependent thresholds to the HAI asymmetry index to define the reference groups. Both instruments measured the same session. Neither the raw signals nor infant-to-visit links appear in the two public sources used here. [Article and university copy](https://dspace.library.uu.nl/bitstreams/1d704971-4fd3-4d31-b0c5-02822c7fdf4e/download) · [HAI reference thresholds](https://doi.org/10.1111/dmcn.14739)

We applied each of the three printed wrist cutoffs without refitting. Older assessments were outside the age window used to select the 28% cutoff. Each infant contributed at most one visit per window. At least 15 infants appeared in both the youngest and oldest descriptive groups, since 36 + 29 − 50 = 15. If the youngest ROC fit used the 35 assessments in Table 3, at least 14 of those infants also contributed to the oldest group. This design tests transfer across corrected ages within one cohort. Validation in new infants, prediction of later cerebral palsy, longitudinal recovery and rehabilitation response require further data.

## Aggregate counts from Figure 3

Each cell lists the true-positive count among HAI-asymmetrical assessments, followed by the false-positive count among HAI-symmetrical assessments. The table uses ±1 percentage point of wrist-index digitization uncertainty. It includes the outer limits from two image readings. Overlapping solid circles produce wide bounds. Every hollow square was resolved by both methods.

| Corrected age | HAI positive / negative | 15% cutoff, TP / FP | 28% cutoff, TP / FP | 35% cutoff, TP / FP |
| --- | ---: | ---: | ---: | ---: |
| 3–5 months | 8 / 28 | 8 / 4–21 | 7–8 / 1–18 | 6 / 1–17 |
| 5–7.5 months | 5 / 12 | 4 / 2–9 | 4 / 0–8 | 4 / 0–7 |
| 7.5–12 months | 10 / 19 | 9 / 2–17 | 7 / 0–16 | 6–7 / 0–15 |

With ±2 points, the oldest group's literal printed 15% cutoff detected 8–9 of 10 and the 28% cutoff still detected 7. The direct scatterplot comparison therefore gives 1–2 lost detections under the wider allowance. At 5–7.5 months, 4 of 5 HAI-positive assessments exceeded both the 28% and 35% cutoffs under either allowance. The JSON outputs provide all nine comparisons at both tolerances, plus paired changes between cutoffs for the primary reading. These bounds describe image resolution and missing marker separation. Population sampling uncertainty is additional.

## What the separate ROC figure resolves

For the oldest window, both tables give 29 assessments. Using its 10 HAI-positive and 19 HAI-negative counts, the oldest ROC stays at 7 true positives from 0 to 1 false positive, at 8 from 1 to 2, and at 9 from 2 to 19. This gives an area of 168/190 = 0.8842 and reproduces the paper's rank statistic of 168. The unique maximum of sensitivity plus specificity minus one occurs at 9 true positives and 2 false positives.

Assuming the same 29 assessments and class labels underlie both figures, 7 true positives at the transferred 28% cutoff admit only 0 or 1 false positive. Sensitivity fell from 90% to 70%. Specificity rose from 89.5% to 94.7–100%. Balanced accuracy fell from 89.7% to 82.4–85.0%, a loss of **4.74–7.37 percentage points**. These comparisons use the ROC-selected operating point. The paper rounds its associated cutoff to 15%. The published curve does not label each step with its numerical cutoff, and the scatterplot alone leaves a wider false-positive interval at exactly 15%. The local operating point was optimized on these same older assessments.

The first two Table 3 denominators are 35 and 15. Table 2 reports 36 and 17. Using Table 2 counts, the supplementary curves reproduce all three reported rank statistics, 216, 56 and 168, and all three rounded areas. The youngest curve is also compatible with either 7 positive / 28 negative or 8 positive / 27 negative at total 35. The middle curve's internal corner is at approximately 0.334 false-positive rate and 0.801 sensitivity. Four false positives out of 12 and four true positives out of 5 fit within two pixels. No subset of Table 2's classes totaling 15 can yield that corner for an unweighted empirical ROC within the same allowance. The released material does not identify the cause. We use the scatterplot bounds for those two windows.

## Reproduction

From this directory, use Python 3.12, the pinned packages and the Poppler commands `pdfimages` and `pdftotext` (tested with 25.03.0). The two source downloads total less than 3 MB. Run these commands from the artifact directory.

```sh
python -m pip install -r requirements.txt
python analyze.py --output replay.json
python verify.py --result replay.json --output checked.json
cmp result.json replay.json
cmp independent.json checked.json
```

Both programs accept `--source-dir` for a directory with the hash-checked article and supplement. The primary program extracts the original scatterplot image with pypdf, calibrates each vertical axis against four ticks, finds hollow interiors, and retains separated dark disks outside the crowded origin. Each tally allows an unseen or threshold-adjacent marker on either side. It traces horizontal runs in the supplementary ROC. The independent program extracts the figure with Poppler, matches the printed legend symbols, calibrates against two axis endpoints, scans vertical ROC columns, and reads table totals, cutoffs and rank statistics from the article text. Both methods find all 23 HAI-positive symbols and agree on their threshold bounds at both tolerances. The checks use the same public measurements. [Analysis decisions](plan.txt) · [Source versions and hashes](sources.json) · [Primary counts](result.json) · [Independent counts](independent.json)

## Prior work and review

HLTH-20772 asks about motor-function recovery after perinatal injury. This contribution addresses the validity of a measured functional endpoint. The closed audit examined a simulator. The prior Actigraph result used AHA scores in an older cohort. Here the study, sensor, reference instrument and fixed-cutoff comparison all differ. An all-state upstream PR search, the site's claims, verified results, empirical results, milestones and Graveyard, the primary articles, supplement and citing records yielded no earlier check of these same cutoff transfers. The project's offline index was empty. Both official checks returned zero strong matches. Semantic Scholar returned HTTP 429 and Grokipedia returned HTTP 404 during the online check. The card already had an advisory entry for the distinct Actigraph PR. The project’s schema and reproducibility-manifest checks passed. Its generic bio/health verifier accepts other benchmark formats and returned FAIL for this payload after triage passed. The result awaits scientific review. [Problem catalog](https://unsolvedscience.org/problems/) · [Closed audit #2482](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Actigraph and AHA PR #3956](https://github.com/Okidoki9903/unsolved-science/pull/3956)
