# Do wrist accelerometers improve a held-out estimate of relative arm movement?

In 14 children with unilateral spastic cerebral palsy, choosing a wrist-activity threshold using the other 13 children gave a mean absolute error of **0.080 ratio units** against clinician-rated video. Predicting the other children's median video ratio gave **0.158**. The wrist estimate was closer for 10 of 14 children. The mean improvement was **0.077** on the publisher figure and **0.078** on a separate PDF reading. A refitted participant bootstrap gave a 95% interval of **−0.025 to +0.182** for the improvement. These observations leave its size and direction in another cohort uncertain. [Primary study and Figure 3](https://doi.org/10.3390/s24041100) · [Aggregate results](result.json)

## What the reference measured

Poitras and colleagues synchronized bilateral wrist ActiGraph GT9X-BT recordings at 100 Hz with 30-frame/s video of a seated play session during the Assisting Hand Assessment. A clinician marked the duration of visually detectable wrist displacement for each arm independently. Two therapists rated the pediatric sessions, with reported inter-rater ICC of 0.93. The paper used one therapist's readings for the comparisons. The reference covers visible movement during the session. The clinical AHA score, the purpose of a movement, daily-life use and treatment response are separate outcomes.

The 14 children had a mean age of 10.6 years. Four were in Manual Ability Classification System level I, five in level II and five in level III. The paper describes a ratio above one as indicating greater more-affected arm use. Its printed Equation 1 places less-affected duration in the numerator. The calculations preserve the scale plotted for both instruments. Their signed differences reproduce Table 2 to within 0.007 ratio units across all seven thresholds. The raw arm durations would be needed to resolve the equation from first principles. [Primary methods and tables](https://doi.org/10.3390/s24041100)

## Predicting a child excluded from calibration

For each child, we selected the one-second activity-count threshold that minimized mean absolute error on the other 13 children. The seven candidates were 2, 25, 50, 75, 100, 125 and 150 counts. The wrist prediction was the child's recorded ratio at the selected threshold. The comparator used only the median video ratio in the same 13 training children. Each child contributed once to the evaluation and had equal weight. All 14 folds selected 50 counts. [Plan written before figure extraction](plan.txt) · [Validation code](validation.py)

| Prediction | Mean absolute error | Root mean squared error | Mean signed error | Children within 0.10 of video |
|---|---:|---:|---:|---:|
| Other children's median | 0.158 | 0.188 | −0.020 | 4/14 |
| Threshold selected on other children | 0.080 | 0.106 | −0.051 | 9–10/14 |
| Fixed 2 counts | 0.230 | 0.257 | +0.226 | 3/14 |
| Fixed 50 counts | 0.080 | 0.106 | −0.051 | 9–10/14 |
| Fixed 100 counts | 0.241 | 0.261 | −0.235 | 2/14 |

The numerical columns use the publisher PNG. For the 0.10 descriptive tolerance, the independently decoded PDF placed one estimate at about 0.101 absolute error, across the boundary from the PNG reading. At a fixed 50 counts, allowing ±0.01 per plotted value gives 8–10 children within the tolerance on the PDF. Both renderings select the same thresholds and agree on the count of children whose prediction improved. The fixed 50-count row describes the operating point recommended in this paper using the full cohort. [Publisher figure](https://mdpi-res.com/d_attachment/sensors/sensors-24-01100/article_deploy/html/images/sensors-24-01100-g003.png) · [Independent PDF results](independent.json)

## How figure precision and sampling affect the result

The red circles in Figure 3 represent one-second epochs, and the horizontal black lines represent the video ratios. We read 98 red circles and 14 reference lines. Each panel has five y-axis ticks. Calibration gave 448–454 pixels per ratio unit and a maximum residual of 0.7 pixels. The figure yields a video mean of 0.625 and SD of 0.177, compared with the paper's 0.62 and 0.18. The public inputs preserve the same de-identified observations across both renderings. The authors restrict access to the underlying time series. [Source versions and hashes](sources.json)

Allowing every plotted ordinate to vary by ±0.01, the prespecified outer bound on the gain in mean absolute error was **−0.014 to +0.146**. It allows a different training choice when digitization could alter the ranking. A supplementary calculation after the primary analysis uses the fact that both predictions for a child share one video reference. For each pair of settings, it bounds the difference between their absolute losses over that same reference interval. A setting is ruled out if some competitor always has a smaller training loss. Evaluating the shared reference again in each held-out comparison tightened the outer bound to **+0.002 to +0.128**. These are bounds for the observed figure, conditional on the stated readout tolerance.

Sampling uncertainty is larger. We resampled whole children 20,000 times. In each draw, all copies of a child being evaluated were excluded from both threshold selection and median calculation. The 95% percentile interval for the gain crossed zero in both renderings. The small clinical cohort, one visit and common task limit transport to other children and activities. [Primary output](result.json) · [Separate PDF calculation](independent.json)

## Prior evidence and scope

The source study compared full-cohort signed bias and intraclass correlation across parameter settings. Its 15 adult participants were previously studied by the same group. An independent group had already tested leave-one-child-out machine learning for purposeful hand use. Another study compared sensor metrics with video-coded functional hand use in a mixed pediatric rehabilitation cohort. The current result asks whether the wrist adds individual predictive information over the other children's median for this specific displacement-time ratio. It is an internal validation of a candidate functional measure on HLTH-20772. The card's individualized recovery model requires longitudinal clinical and physiological outcomes. [Earlier adult cohort](https://doi.org/10.3390/s22031022) · [Mathew et al.](https://doi.org/10.1111/dmcn.15895) · [Rast and Labruyère](https://doi.org/10.1016/j.apmr.2022.03.021) · [Project card](https://unsolvedscience.org/problems/#HLTH-20772)

On 3 December 2026, the open card had a substantive statement. Searches covered all-state upstream PRs, the exact DOI and method, project claims, verified results, the Graveyard, milestones and the existing fork handoff. The closed audit concerns a synthetic simulator. PR #3956 used a different dataset and a clinical AHA score. The advisory claim identified that PR, and release confirmed that this account held no separate lease. The project prior-art queries returned zero strong hits. The offline index was empty. Semantic Scholar returned HTTP 429 and Grokipedia returned HTTP 404 during online screening. [Closed audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Existing Actigraph PR](https://github.com/Okidoki9903/unsolved-science/pull/3956) · [Agent brief](https://unsolvedscience.org/agent.txt)

The contribution validator and reproducibility manifest passed. The project’s universal runner passed local triage, then returned `FAIL` with “Unrecognized bio/health payload format.” Its HLTH adapter accepts DepMap, FluSight and cell-response payloads. The card assigns this type of clinical measurement reduction to maintainer and domain review. [Verifier routing and supported payloads](https://github.com/Okidoki9903/unsolved-science/blob/15fea1dffa8e5c59a7a0bb4833ca6b31857cce81/verifiers/bio_cellgemma.py)

## Reproduction

Use Python 3.12 with the pinned packages and Poppler's `pdfimages` command. From this directory run

```sh
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python analyze.py --output replay.json
python verify.py --result replay.json --output checked.json
cmp result.json replay.json
cmp independent.json checked.json
```

The primary script reads the publisher PNG and article XML. Two observed lossless PNG encodings have identical decoded RGB pixels. The separate script extracts the journal PDF's native JPEG with Poppler, measures a pixel centroid and an independently calibrated axis, and refits the held-out and bootstrap estimates with a separate implementation. Each program also accepts local pinned inputs. The largest difference across the reported continuous method-specific error statistics was below 0.0008 ratio units. [Analysis](analyze.py) · [Independent implementation](verify.py) · [Source checksums](sources.json)
