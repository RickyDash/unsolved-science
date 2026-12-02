# External validation of a wrist-based resting tremor calibration

A wrist calibration derived from Keba et al.'s published Axivity measurements in Tartu predicted **1.01 points above the clinician on average** in 194 resting-tremor trials from a separately recruited Cologne Parkinson's disease cohort. On the 0–4 scale, its external RMSE was **1.182 points**, compared with **1.162** for the fixed Tartu training mean. The transported score correlated 0.852 with the clinical grade, yet matched only 45/194 rounded grades (23.2%) and none of 48 grade-zero observations. [Tartu primary study](https://doi.org/10.3390/jcm14062073) · [Cologne primary study](https://doi.org/10.3390/s23208621) · [Cologne data](https://doi.org/10.17605/OSF.IO/MP5HA)

## Recovering the calibration without individual Tartu accelerometer files

Keba et al. observed 18 people with Parkinson's disease at Tartu University Hospital. They rated the more affected arm in two states, giving 36 clinician grades, and averaged three selected 10-second wrist epochs per arm-state observation before taking the logarithm. Table 3 supplies the 36 clinical grades. Table 4 reports the forward relationship between mean linear acceleration and MDS-UPDRS item 3.17. Their wrist waveforms are available from the authors on request. All training quantities used here are published. [Tartu Methods §§2.4–2.6, Tables 3–4](https://pmc.ncbi.nlm.nih.gov/articles/PMC11942689/)

Write the grade as y and the logarithm of acceleration in cm/s² as z. The forward fit was z = αy + β, with α = 0.579, β = 0.289, r = 0.970 and R² = 0.940. For a regression with an intercept, α = Sᵧ𝓏/Sᵧᵧ and R² = Sᵧ𝓏²/(SᵧᵧS𝓏𝓏), where the S terms are centered sums of products. The score-on-signal OLS slope is therefore R²/α. Both lines pass through the sample means, with mean(z) = α × mean(y) + β. The resulting score prediction is

```
mean(y) + R² × ((z − β)/α − mean(y))
= −0.3741883 + 1.6234888 × log10(acceleration in cm/s²).
```

The Tartu mean grade was 1.58333 and its centered sum of squares was 60.75. The apparent score RMSE on those same 36 observations is √[(1 − R²) × 60.75 / 36] = **0.318 points**. It is a training statistic computed from the source's rounded R². The independent calculation also reproduces the published forward slope's 95% interval of 0.528–0.630 using 36 observations. No individual Tartu signal values were imputed. [Source table](https://pmc.ncbi.nlm.nih.gov/articles/PMC11942689/#jcm-14-02073-t004) · [Independent check](crosscheck.json)

**Log scale.** The methods write “log” and Figure 2c marks acceleration in powers of ten. The figure and regression also distinguish decimal and natural logs without using any target labels. At least one grade-4 observation exceeds 100 cm/s² in the figure. Allowing half a last printed digit for each regression summary, the forward residual sum of squares is at most 1.304 because it equals α²Sᵧᵧ(1/R² − 1). Under a natural log, that one observation alone would contribute at least 3.991. Equivalently, even the largest single grade-4 value could then reach only 42.5 cm/s². We therefore used the decimal scale before evaluating Cologne. [Figure 2c, original image](https://pmc-oa-opendata.s3.amazonaws.com/PMC11942689.1/jcm-14-02073-g002b.jpg) · [Numerical certificate](result.json)

## External test

We used only the Parkinson's disease wrist recordings in van der Linden et al.'s published validation set. There were 194 trials on 12 arms with 11 local subject codes. A clinician who was unaware of the accelerometry result graded the maximum resting tremor amplitude seen during each 20-second trial. The original sensor was the 100 Hz GENEActiv Original. Each downloaded file had 2,087–2,092 samples. All source coefficients, including the training mean, were fixed before scoring any Cologne observations. [Cologne protocol](https://pmc.ncbi.nlm.nih.gov/articles/PMC10611060/) · [Validation table, version 1](https://osf.io/download/u5r6s/?version=1)

We applied Tartu's 1–40 Hz bandpass to the three axes, took the Euclidean magnitude sample by sample and averaged in cm/s² (1 g = 980.665 cm/s²). The primary implementation used a fourth-order bandpass transfer function and zero-phase filtering over the full available trial. Tartu recorded at least one minute and visually selected three artifact-free epochs. The shorter Cologne recordings permit a whole-trial mean or a single fixed ten-second window. The filter and window comparisons were specified in the research workspace before scoring. [Tartu feature definition](https://pmc.ncbi.nlm.nih.gov/articles/PMC11942689/#sec2dot5-jcm-14-02073) · [Runnable analysis](transfer.py)

| Prediction on the same 194 trials | RMSE | Mean absolute error | Mean prediction minus grade | Exact after rounding | More than one grade apart |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tartu score-on-signal regression | 1.182 | 1.040 | +1.011 | 45 | 33 |
| Algebraic inverse of the published signal-on-score line | 1.231 | 1.095 | +1.070 | 40 | 38 |
| Fixed Tartu mean, 1.583 | 1.162 | 0.989 | +0.083 | 62 | 59 |

The table uses continuous predictions for error and rounds to the nearest valid clinical grade for counts. Twelve model predictions exceeded 4. A supplementary calculation capped continuous predictions at the scale boundaries after observing the out-of-range values. It gave RMSE 1.171 and mean error +0.980. The mean missed more trials by over one grade, and the model matched fewer scores exactly. [Aggregate output](result.json)

The model's mean predictions for observed grades 0–4 were 1.53, 2.14, 2.87, 3.40 and 4.36. Grade counts were 48, 48, 62, 25 and 11. Relative to the fixed source mean, the RMSE gain was −0.020 points. Its paired 95% percentile interval was **−0.291 to +0.226** from 9,999 resamples of the 11 validation codes. Giving each target code equal weight produced RMSE 1.193 for the model and 1.155 for the source mean. These intervals hold the Tartu fit fixed and assume that the local validation codes identify independent clusters. The data give limited precision about a difference this small. [Aggregate results](result.json)

Across the 16 specified combinations of fourth- or eighth-order bandpass, forward or zero-phase filtering, and the whole trial or its first, central or last ten seconds, the transported RMSE was 1.169–1.198. Varying the published coefficients over their rounding intervals gave a conservative primary RMSE enclosure of 1.179–1.185. This enclosure permits every compatible value of the printed R² and r and takes row-wise extrema. Sampling uncertainty in the source coefficients could be larger. [Processing and rounding sensitivities](result.json)

## Reproduce

From this directory use Python 3.12 and Poppler's `pdftotext`. Source downloads are checksum-verified. A fresh replay produced byte-identical aggregate files from both implementations.

```sh
python -m venv /tmp/tremor-transfer-env
/tmp/tremor-transfer-env/bin/python -m pip install -r requirements.txt
/tmp/tremor-transfer-env/bin/python transfer.py /tmp/tremor-transfer-source --fetch --out /tmp/transfer-result.json
/tmp/tremor-transfer-env/bin/python independent.py /tmp/tremor-transfer-source --result /tmp/transfer-result.json --out /tmp/transfer-crosscheck.json
diff -u result.json /tmp/transfer-result.json
diff -u crosscheck.json /tmp/transfer-crosscheck.json
```

The primary calculation reads Tartu's XML tables and uses second-order-section filters. The independent implementation extracts both tables from the published PDF, solves the reverse normal equations from source moments, checks the grade-4 marker against the labelled figure tick, and recomputes all 16 target variants using direct-form filters and a separate CSV parser. It verifies the rounding bounds, each grade-specific comparison and all bootstrap draws. The archive loader and waveform checksums reuse the earlier Cologne validation work. Every selected waveform is pinned to OSF file version 1. The source dataset's license file credits Christina van der Linden and Till Anselm Dembek under CC BY-NC-SA 4.0. [Input inventory](sources.json) · [Waveform hashes](waveforms.tsv) · [Dataset license](https://osf.io/download/z9t6d/?version=1)

## Interpretation and prior work

The Tartu paper evaluated association and repeatability in its own cohort. The score-on-signal regression and its cross-clinic test are derived here. A change in sensor, wrist placement, recording duration, epoch selection, disease severity, or clinical rating practice can affect absolute calibration. The available data cannot isolate these differences. These observations concern graded resting tremor during selected clinic procedures. Daily function, treatment response, and longer-term motor recovery remain unmeasured.

We checked the open BIO-10044 card, upstream PRs in all states, advisory claims, verified results, milestones, Graveyard, the two primary studies and their citing work. The internal Cologne branch fits van der Linden's 3–12 Hz power model and checks a participant's exclusion within that cohort. This branch transports a separate hospital's 1–40 Hz logarithmic calibration with all Tartu coefficients frozen. The official prior-art checks found zero strong matches. The offline index was empty, and three online services were unavailable or rate-limited. The advisory label request returned HTTP 403. Scientific review remains open. [Earlier internal check](https://github.com/RickyDash/unsolved-science/tree/research/bio-10044-rest-tremor-wrist) · [Tartu study](https://doi.org/10.3390/jcm14062073) · [Cologne archive](https://doi.org/10.17605/OSF.IO/MP5HA)
