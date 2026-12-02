# Do individual digit scores improve prediction of audiogram shape?

In 70 adults, keeping ten individual digit-in-noise thresholds reduced held-out repeat-screen error from **16.20 to 15.89 dB** for the difference between high- and low-frequency hearing thresholds. The gain over the same ten digits' mean was **0.31 dB** (participant-bootstrap 95% interval **−1.10 to 1.15 dB**). The mean-only and digit-pattern approaches each correctly classified **109 of 140 procedure results** as sloping or flat. Each listener contributed one tested ear and two procedures. [Versioned data](https://doi.org/10.25403/UPresearchdata.33071012.v1) · [Primary study](https://hdl.handle.net/2263/111346)

## What was missing from the original comparison?

Le Roux's Pretoria study evaluated two monaural headphone procedures that estimate a separate speech reception threshold (SRT) for each of ten South African English digits. The original exploratory partial least squares models reported R² of 0.35 and 0.54 for high-frequency pure-tone average and 0.15 and 0.17 for low-frequency average. The study used leave-one-out cross-validation to select components. It also reported that the flat and sloping groups differed in average hearing loss. Predicting either frequency band's threshold can therefore draw on overall severity. Here the target is the **high-minus-low difference**, and the comparison asks what an individual listener’s pattern across digits contributes beyond the overall speech score on a repeat administration. [Thesis, methods and configuration analysis](https://hdl.handle.net/2263/111346)

BIO-10054 asks how sensory reports relate to physical events. We reduce one restricted validation question to prediction against independently measured pure-tone thresholds at five frequencies. Related studies enhanced high-frequency sensitivity by changing the masking noise or the speech material. The Pretoria procedures instead presented digits in broadband noise. [Problem card](https://unsolvedscience.org/problems/#BIO-10054) · [Filtered-noise study](https://doi.org/10.1097/AUD.0000000000000956) · [High-frequency speech screening study](https://doi.org/10.1097/AUD.0000000000000073)

## Reference and comparison

The released Phase 2 worksheet contains 70 unique adults, one ear per person (33 left and 37 right), with complete initial and repeat digit scores and five pure-tone measurements. We subtracted the mean at 0.5 and 1 kHz from the mean at 2, 4 and 8 kHz. Positive differences indicate higher thresholds at higher frequencies. Applying the study's 15 dB criterion reproduced its 35 sloping and 35 flat ears. There were no reverse-sloping ears. All 70 four-frequency averages recalculated from the thresholds matched the deposited values. The study describes 24 normal-hearing participants and 46 with sensorineural hearing loss. [Dataset and credit](sources.json) · [Primary study](https://hdl.handle.net/2263/111346)

For each procedure, we compared a linear regression using the mean of its ten digit SRTs with one that also used nine independent digit contrasts. Both used the same screening measurements. The second model used ridge regression to limit overfitting. Its penalty, including the option of dropping the contrasts, was selected inside each outer training set using only other listeners’ initial runs. Each outer fold then predicted the held-out person's audiometric difference using their repeat speech test. The screening measurements were the only predictors, and all ten digits were specified in advance. [Local analysis plan](plan.txt) · [Runnable analysis](analysis.py)

We preserved the workbook's procedure codes T1 and T2. The thesis describes fixed-convergence and variance-weighted algorithms, and the workbook provides no explicit key linking its codes to those names. Pooling gives equal weight to each listener and each procedure. Each prediction uses a single procedure. [Source workbook](https://doi.org/10.25403/UPresearchdata.33071012.v1)

| Initial training, held-out repeat scoring | RMSE using mean (dB) | RMSE using mean and digit pattern (dB) | Error reduction (dB), 95% interval | Correct sloping/flat decisions, mean and pattern |
| --- | ---: | ---: | ---: | ---: |
| Both procedures, equal weight | 16.20 | 15.89 | 0.31 (−1.10 to 1.15) | 109/140 and 109/140 |
| T1 | 16.78 | 16.78 | 0.00 (−2.14 to 0.43) | 53/70 and 53/70 |
| T2 | 15.61 | 14.95 | 0.66 (−0.77 to 2.45) | 56/70 and 56/70 |

Pooled mean absolute error was 12.40 dB for the mean and 12.32 dB for the augmented model. T1 selected the mean-only option in all 70 original outer folds. T2 retained shrunken digit contrasts in all 70. The bootstrap resampled whole listeners 2,000 times, keeping each person's four digit blocks together and refitting both levels of validation. Repeated copies of a held-out listener were removed from training together. Resampled training sets can select different penalties, including in T1. [Full aggregate results](result.json)

## Repeatability and sensitivity checks

The stored test–retest rank correlations were 0.867 and 0.874, reproducing the two rounded values of 0.87 in the thesis's detailed results. The two initial stored scores had rank correlations of 0.632 and 0.613 with the released four-frequency average. The thesis reports 0.68 and 0.63 for that latter comparison. Only one of the two published coefficients is recovered to two decimal places from the stored initial scores. A stable overall speech score can coexist with limited incremental performance for the frequency difference. [Source results](https://hdl.handle.net/2263/111346) · [Computed checks](result.json)

The stored overall score differed from the arithmetic mean of the ten released digit values by more than 0.05 dB SNR in 49/70 initial and 57/70 repeat T1 records, and 3/70 initial and 4/70 repeat T2 records. The largest discrepancy was 2.703 dB SNR. We kept the original values and checked the effect of using the deposited overall score in both models. That changed the pooled repeat-screen gain to **0.36 dB**. The reason for these differences is undocumented. [Local plan and source-audit addition](plan.txt) · [Full aggregate results](result.json)

| Additional comparison | Pooled mean-only RMSE (dB) | Pooled digit-pattern RMSE (dB) | Gain (dB) |
| --- | ---: | ---: | ---: |
| Train and score on initial runs, hold out listeners | 15.52 | 15.56 | −0.05 |
| Train on repeats, score held-out initial runs | 15.53 | 15.75 | −0.23 |
| Use the deposited overall score, initial to repeat | 16.13 | 15.77 | 0.36 |

For context, prediction from the conventional triplet SRT alone gave 14.44 dB RMSE under the same initial-to-repeat listener holdout. This was a descriptive comparison with a different speech procedure. [Aggregate results](result.json)

## Limits and review status

This is an internal check at one South African center, using the same language, stimuli, recruitment and clinical reference. All six speech tests were conducted in one session. The protocol permits a prior audiogram up to six months old. The workbook supplies no individual audiometry dates. Ear selection depended on audiometric eligibility. The sample contained 35 sloping ears, 35 flat ears and zero reverse-sloping ears. Overall loss, configuration and recruitment are associated in this cohort. A different model, speech material or population could give a different gain. The uncertainty interval spans modest improvement and worsening. Establishing equivalence would require a prespecified margin. Clinical thresholds and performance across visits require independent validation. [Study and protocol](https://hdl.handle.net/2263/111346)

The official offline and online prior-art checks returned no strong hit. The local index had zero entries. OpenAlex and Semantic Scholar returned rate-limit errors, and Grokipedia returned HTTP 404. The final query on the completed submission also returned HTTP 400 from arXiv. Exact searches included the archive version, thesis, named algorithms, held-out configuration outcome, upstream PRs in all states, claims, verified results, milestones, empirical track, Graveyard and the earlier fork branches. The two upstream PRs returned by the card query address a specification audit. The earlier Oldenburg branch applied a fixed German screen to one-ear and bilateral elevations using a different dataset. The advisory claim returned HTTP 403 during label creation. Release confirmed that RickyDash held no lease. Scientific review is pending. [Card audit](https://github.com/Okidoki9903/unsolved-science/pull/3149) · [Related upstream PR](https://github.com/Okidoki9903/unsolved-science/pull/3496) · [Earlier Oldenburg branch](https://github.com/RickyDash/unsolved-science/tree/research/bio-10054-oldenburg-digit-screen)

## Reproduction

From this directory in Python 3.12.14, install the pinned dependencies and run both implementations. Each fetches the versioned public XLSX and verifies its SHA-256. For a local copy, pass `--source /path/to/data.xlsx` to both scripts.

```sh
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python analysis.py --output replay.json
OPENBLAS_NUM_THREADS=1 python verify.py --result replay.json
cmp result.json replay.json
```

The main analysis uses orthonormal digit contrasts and analytic deletion of held-out participants. The independent check reads the sheet XML directly, codes all ten deviations from their mean, fits outer training sets separately and checks nested models against literal double leave-out fits. It verifies the nominal prediction digest, the sensitivity analyses and all 2,000 refitted bootstrap effects at micro-dB precision. Public outputs contain aggregates. [Independent calculation](verify.py) · [Dataset license and checksums](sources.json)
