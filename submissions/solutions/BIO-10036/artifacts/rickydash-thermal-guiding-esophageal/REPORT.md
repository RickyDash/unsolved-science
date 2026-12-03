# Forearm temperature agreement with an esophageal probe during two operations

A skin-mounted thermal-guiding sensor estimated core temperature within ±0.1 °C of a simultaneous esophageal probe for 2,288 of 6,191 available seconds (37.0%) in the shorter recording and 1,095 of 11,044 (9.9%) in the longer one. Those denominators retain roughly three quarters of each recording after allowing for warm-up, active heating and recovery. Even with the freedom to discard any readings at the same coverage, the highest achievable agreement was 46.2% and 14.7%, respectively. [Du et al., Figure 7](https://doi.org/10.1038/s41467-026-77154-3) · [Source workbook, v3.0](https://doi.org/10.5281/zenodo.21705927)

## Measured comparison

Du et al. placed a forearm sensor and an esophageal probe on each of two surgical patients. They reported that the error could be controlled within ±0.1 °C after thermal equilibrium and described heater-induced spikes that typically decay within about 270 seconds. Their published Bland–Altman limits use a different experiment against a second wearable. The surgery worksheets provide the forearm core estimate (`Tcore_esti`), esophageal measurement (`Tesophagus`) and two component temperatures. We compared the two core-temperature columns as released, at the same timestamp, with no fitted offset or lag. [Article and Figure 7b, d, e](https://doi.org/10.1038/s41467-026-77154-3) · [Authors’ peer-review responses](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-026-77154-3/MediaObjects/41467_2026_77154_MOESM5_ESM.pdf)

Each worksheet has one complete pair per recorded second. The primary window begins after 532 seconds from the start of the paired recording. The authors measured this time to a plateau on a separate volunteer’s wrist. Each active-heating spike was located from the published figure, then centered at the local maximum of the lower sensor channel (`Tbottom`) within 120 seconds of the visual location. We excluded the 120 seconds before each peak and the following 270 seconds, counting the peak itself in the latter interval. The lead time allows for the heating rise. Neither worksheet provides the heater switch state, time since attachment or an independent equilibrium flag. [Supplementary Figure 9](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41467-026-77154-3/MediaObjects/41467_2026_77154_MOESM1_ESM.pdf) · [Analysis plan](plan.txt)

| Primary measurement | Shorter operation, Figure 7d | Longer operation, Figure 7e |
| --- | ---: | ---: |
| Complete paired seconds | 8,283 | 15,048 |
| Detected heating pulses | 4 | 9 |
| Seconds after the initial allowance | 7,751 | 14,516 |
| Heating and recovery seconds excluded after that allowance | 1,560 | 3,472 |
| Retained seconds (% of entire trace) | 6,191 (74.7%) | 11,044 (73.4%) |
| Absolute difference ≤0.1 °C | 2,288 (37.0%) | 1,095 (9.9%) |
| Mean forearm minus esophageal reading | −0.166 °C | −0.501 °C |
| Mean absolute difference | 0.194 °C | 0.510 °C |
| Absolute difference ≤0.05 °C / ≤0.15 °C | 19.0% / 51.6% | 0.9% / 14.9% |

### Sensitivity to timing and temperature stability

The effect of uncertain heating times can be bounded without locating a single spike. Before excluding heating, 2,861 and 1,626 post-warm-up seconds fell inside ±0.1 °C. Even an observer who knows the esophageal value can keep at most that many matching seconds. Dividing by the prespecified retained time gives the upper bounds below. Reassigning the exclusions therefore cannot recover broadly sustained agreement at the same coverage. The later-start and last-hour comparisons use the original heating windows. Percentages use the retained seconds in each row. [All outputs](result.json)

| Timing rule | Retained seconds, 7d / 7e | Within ±0.1 °C, 7d / 7e | Highest possible at that coverage, 7d / 7e |
| --- | ---: | ---: | ---: |
| After 532 s | 6,191 / 11,044 | 37.0% / 9.9% | 46.2% / 14.7% |
| After 30 min | 5,313 / 10,128 | 43.1% / 10.8% | 53.5% / 16.0% |
| After 60 min | 3,903 / 8,718 | 57.3% / 12.6% | 67.3% / 18.3% |
| Last 60 min | 2,820 / 2,820 | 48.8% / 35.9% | 62.6% / 43.2% |
| After 532 s, with both heating margins doubled | 4,631 / 7,654 | 35.1% / 4.7% | 61.8% / 21.2% |

We also tested the supplement’s qualitative idea of a plateau after seeing the primary results. For each endpoint second, we required five consecutive minutes of available readings with a forearm-estimate range ≤0.10 °C. The shorter recording had zero qualifying endpoints. In the longer one, 265 of 6,108 stable endpoints (4.3%) were within ±0.1 °C of the probe. With a stricter device range of 0.05 °C, the shorter operation again had no qualifying endpoints, and 5 of 1,547 qualified endpoints matched in the longer one. With a wider 0.20 °C range they were 598/1,991 and 381/8,129. A flat device signal can coincide with a persistent difference from the reference. The true patient-specific equilibrium state remains unknown. [Independent calculations](independent.json)

### A threshold comparison

NICE uses 36.0 °C in its perioperative temperature guidance. In the shorter operation, the forearm reading alone fell below 36.0 °C for 3,458 retained seconds (57.6 minutes), the esophageal reading alone for 198 (3.3 minutes), both for 380 and neither for 2,155. In the longer recording the forearm estimate alone fell below 36.0 °C for 3,240 retained seconds (54.0 minutes). The released esophageal values in that entire recording ranged from 36.7 to 37.4 °C. These are accumulated seconds, possibly in discontinuous intervals. Clinical alarms, warming decisions, diagnostic status and patient outcomes were outside the released data. [NICE CG65](https://www.nice.org.uk/guidance/cg65/chapter/Recommendations) · [Threshold counts](result.json)

## Scope and prior work

BIO-10036 asks about a reported secular decline in human body temperature. A contemporary dataset could extend that work only if its measurement method were comparable with the methods in the older cohorts. This check measures the transfer error for one modern forearm device. The historical cohorts did not use it. These two operations cannot estimate a secular trend, provide a correction for historical readings or identify a biological cause. Within-record seconds are serially dependent. The independent patient count is two, and the source does not establish the underlying probe sampling or interpolation beyond the published 1 s grid. The estimates describe the two published records. [Historical study](https://doi.org/10.7554/eLife.49555) · [Open card audit](https://github.com/Okidoki9903/unsolved-science/pull/3673)

Before computing the agreement results on 3 December 2026, we checked the project brief, open-card status, current claims, verified results, milestones, empirical track, Graveyard and all-state upstream PRs. The card’s other PR analyzes matched repeat clinical examinations. The existing fork thermometry checks concern a fast versus three-minute oral reading and a chest wearable versus a swallowed pill. Du et al. and their reviewers already identified the active-heating interference and the separate warm-up experiment. The new check quantifies usable time against the invasive reference, gives the best possible agreement at fixed coverage, and counts threshold disagreements. The separate COMSOL deposit concerns a pre-exercise perfusion inversion. The project's offline index was empty. Its online run reported zero strong hits, with some sources unavailable. These searches cannot establish exhaustive novelty. [Matched-examination PR](https://github.com/Okidoki9903/unsolved-science/pull/3874) · [Oral thermometry](https://github.com/RickyDash/unsolved-science/tree/research/bio-10036-oral-mode-transfer) · [Chest wearable and pill](https://github.com/RickyDash/unsolved-science/tree/research/bio-10036-wearable-pill-calibration) · [Authors’ code record](https://doi.org/10.5281/zenodo.21712414)

## Reproduce the comparison

Run these commands in this directory with Python 3.12. The scripts fetch and checksum the versioned 2.98 MB workbook. To use a downloaded copy, add `--source /path/to/workbook.xlsx` to each Python command. Only aggregate measurements are redistributed. Dataset attribution, source versions and checksums appear in the source record. [Source record](sources.json)

```sh
python -m pip install -r requirements.txt
python analyze.py --output replay.json
python verify.py --result replay.json --output checked.json
cmp result.json replay.json
cmp independent.json checked.json
```

The primary calculation reads the workbook with openpyxl. The second reads the XML directly and uses decimal arithmetic. It detects heating from a rise of more than 0.2 °C over 10 seconds on the lower sensor, independently recovering all 13 peak times without using the figure or the esophageal values. The two implementations agree on the elapsed seconds, excluded time, accuracy counts, signed and absolute errors, threshold classifications, stability subsets and fixed-coverage bounds. [Primary script](analyze.py) · [Independent script](verify.py)
