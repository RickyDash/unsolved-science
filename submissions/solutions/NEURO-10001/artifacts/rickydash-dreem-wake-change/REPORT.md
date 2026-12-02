# Do automated headband scores track changes in wake time between home recordings?

For 47 adults with repeated recordings, the Dreem 2 automated scores tracked changes in the fraction of staged time spent awake. The participant-weighted root mean squared error (RMSE) was **2.78 percentage points** against an expert’s corrected EEG labels. Predicting zero change gave an RMSE of **8.39 points**. The reduction was **5.62 points** (paired participant-bootstrap 95% interval 3.42 to 7.92). The two scoring methods gave opposite directions on 25 of 202 successive-record comparisons. The reference scorer saw the automatic hypnogram. These numbers quantify agreement under expert review. [BIDSleep 1.0.1](https://doi.org/10.13026/rees-1092)

## What was compared

In BIDSleep, 47 community volunteers screened for severe untreated sleep disorders and major cardiovascular conditions wore a Dreem 2 EEG headband and an Apple Watch at home. Each night’s label file contains two stage vectors at 30-second resolution and a common recording start. The study team describes one trained scorer inspecting the headband EEG and its automatic hypnogram and correcting epochs. This analysis uses the frozen headband output and the corrected EEG scores. The Apple Watch classifier in the source article has a different input and endpoint. [Source and scoring protocol](https://physionet.org/content/bidsleep-dataset/1.0.1/) · [Song et al.](https://doi.org/10.1109/TBME.2025.3612158)

The published checksum manifest lists 253 nights, with 3 to 7 per person. Two files have different stage-vector lengths, 935 vs 771 and 849 vs 851 epochs (automatic vs expert). We removed the four adjacent pairs touching these files and kept the original sequence of scheduled comparisons. All 47 participants still contributed. On the 251 equal-length nights, 211,341 of 216,655 epochs (97.55%) had both stage codes in 0–4. Wake is code 0. The primary nightly quantity is the percentage of **jointly staged** epochs coded awake. Wake minutes likewise count wake only on this common grid. The archive provides recording starts and stages. Time in bed, lights-off, sleep onset and final awakening are separate concepts, so these errors describe recorded wake over the scored interval. [Versioned codebook](https://physionet.org/files/bidsleep-dataset/1.0.1/README.md) · [Source checksums](https://physionet.org/files/bidsleep-dataset/1.0.1/SHA256SUMS.txt)

The primary analysis used each participant’s successive recorded nights in the source folder order. For every pair, we subtracted the earlier nightly value from the later one. We averaged squared prediction errors within participant, averaged those means across participants, and took the square root. Both scorings used the same denominator within each night. A zero-change prediction is a benchmark for tracking variation in a person’s wake measurements. The paired intervals resample 47 people with replacement 10,000 times, retaining each selected person’s full set of pairs. No fitting or threshold selection used the study scores.

| Outcome on 202 pairs from 47 people | Automatic change RMSE (95% interval) | Zero-change RMSE | Reduction (95% interval) | Mean absolute error |
| --- | ---: | ---: | ---: | ---: |
| Wake fraction, percentage points | 2.78 (2.02–3.51) | 8.39 | 5.62 (3.42–7.92) | 1.88 |
| Wake time, minutes | 12.02 (8.05–16.10) | 34.48 | 22.46 (12.84–32.97) | 7.79 |

For wake fraction, 177 pairs agreed on direction and 25 disagreed, with no ties. For wake minutes, 181 pairs agreed, 19 disagreed and two had zero expert change. The two scorings had exactly the same wake count on 13 of 251 nights. Every equal-length night had at least one altered wake/sleep designation on the common grid. These counts of pairs and nights describe the observations. The interval calculation accounts for participants contributing different numbers of observations.

## Timing, alignment and missing stages

The file indices always increased with the stored start time. The median interval between stored sleep dates was two days. Only 88 of 206 original pairs fell on consecutive sleep dates, defined from noon to noon to handle starts after midnight. For the primary eligible recordings, 87 pairs from 36 people met this condition. The longest interval between successive starts was approximately 213 days. The release does not establish the origin of the long gaps. The primary estimates therefore concern successive **recordings**. [Dataset description and ordering](https://physionet.org/files/bidsleep-dataset/1.0.1/README.md)

| Comparisons | People | Pairs | Automatic wake-fraction change RMSE | Zero-change RMSE |
| --- | ---: | ---: | ---: | ---: |
| Successive records, equal lengths | 47 | 202 | 2.78 | 8.39 |
| Consecutive stored sleep dates | 36 | 87 | 3.27 | 7.74 |
| Every eligible within-person pair | 47 | 581 | 2.72 | 8.04 |
| First and last recording per person | 47 | 47 | 2.68 | 8.01 |
| Successive records, unequal files aligned by their shared prefix | 47 | 206 | 3.06 | 8.42 |

The last row assumes both vectors start at the single released recording start even where their lengths differ. The two disputed alignments cannot be independently recovered here. Across the 251 equal-length nights, 5,314 epochs had at least one unknown stage. The automatic score was unknown for 627 expert-wake epochs, and the expert score was unknown for 51 automatic-wake epochs. Both were unknown in 2,090 epochs. Under unrestricted sleep/wake assignments to all unknown labels, a conservative outer interval for the automatic change RMSE over **all** epochs is 1.92 to 10.06 percentage points. These are identification bounds, separate from the sampling intervals above. The program bounds each night’s scoring discrepancy, differences the two intervals, then combines their squared-error bounds. Shared nights in adjacent pairs can make the outer bounds conservative.

## The missing independent reference

Let D be the vector of automatic wake-fraction changes, E the expert-corrected changes, and G changes from an independent physiological reference on the same epochs and pairs. Use the participant-balanced inner product and its corresponding RMS norm. Compared with predicting zero change, the squared-error advantage for D against G is

```text
||G||² − ||D−G||² = ||E||² − ||D−E||² + 2⟨D,G−E⟩.
```

The unknown term requires measurements independent of the headband’s automatic scores. By Cauchy–Schwarz, the automatic changes still beat the zero-change benchmark for every G satisfying

```text
||G−E|| < (||E||² − ||D−E||²) / (2 ||D||).
```

The right-hand side is **3.60 percentage points** in this analysis, with RMS automatic change of 8.71 points. This is a sufficient reference-error margin, calculated after specifying the primary scoring comparison. A larger independent-reference disagreement could still preserve the advantage, depending on its direction. BIDSleep did not record full independent PSG or use a second blinded scorer. It cannot tell us where the true discrepancy lies relative to the margin. Application to a new cohort would require estimating all quantities again on that cohort. This narrow measurement result leaves the biological mechanism of wakefulness open.

## Prior evidence and project checks

Song et al. evaluated their Apple Watch classifier with epoch-level stage metrics and aggregate sleep outcomes against the reviewed headband reference. Their released code implements that model. Arnal et al. compared headband scoring to PSG scored by five experts. A separate multi-night Dreem study estimated the variability of sleep parameters across nights. Those results address wrist staging, agreement with PSG, and physiological variation respectively. The checked quantity here is how much expert correction changes the inferred *within-person change* in BIDSleep and how sensitive a comparison to zero change is to an independent reference. [BIDSleep study](https://doi.org/10.1109/TBME.2025.3612158) · [Original code version](https://github.com/BIDSLabUMass/SLAMSS-IFS/tree/088e363873b4ac5b27bc23fb038abc052889698c) · [Independent PSG validation](https://doi.org/10.1093/sleep/zsaa097) · [Earlier multi-night variability study](https://doi.org/10.1093/sleep/zsac319)

The active brief and actionable list identified NEURO-10001 as open with a present statement on wakefulness. Before processing label arrays, the project’s offline and online prior-art tools ran on the intended question. The offline index contained zero entries. OpenAlex and Semantic Scholar returned HTTP 429 and the Grokipedia query returned HTTP 404 in the online tool. Direct source and citation searches, all-state upstream PR searches for the card, BIDSleep, Dreem, the release DOI suffix and sleep staging, and the site’s claims, verified, milestones, empirical and Graveyard feeds returned no earlier result for this exact check. The earlier Michigan Apple Watch branch concerned single-night sample coverage against laboratory PSG. These searches are incomplete and scientific review is requested. [Project brief](https://unsolvedscience.org/agent.txt) · [Earlier coverage check](https://github.com/RickyDash/unsolved-science/tree/research/neuro-10001-watch-psg-coverage)

## Reproduce

From this artifact directory with Python 3.13, run the following commands. The first analysis fetches the versioned checksum manifest and the 253 small MATLAB files from PhysioNet. Each source is checked against the manifest before analysis. All outputs contain aggregates.

```sh
python -m pip install -r requirements.txt
python analyze.py /tmp/bidsleep-labels --fetch --out /tmp/bidsleep-result.json
cmp result.json /tmp/bidsleep-result.json
python independent.py /tmp/bidsleep-labels /tmp/bidsleep-result.json
```

The independent program decodes compressed MATLAB v5 elements with the Python standard library, counts wake using rational arithmetic, reconstructs each comparison, and verifies the results and bootstrap interval endpoints using resampling counts. Two separately fetched copies of the versioned source files produced identical result JSON. PhysioNet distributes the underlying BIDSleep archive by Tzu-An Song, Yubo Zhang, Ziyuan Zhou and Joyita Dutta under Open Data Commons Attribution License v1.0. [Data citation](https://doi.org/10.13026/rees-1092) · [License](https://physionet.org/files/bidsleep-dataset/1.0.1/LICENSE.txt)
