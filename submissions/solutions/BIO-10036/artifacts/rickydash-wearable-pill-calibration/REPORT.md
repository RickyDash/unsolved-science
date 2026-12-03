# Does one paired temperature reading improve later wearable agreement?

In 12 seated volunteers, a chest wearable calibrated to the same person’s pre-drink gastrointestinal capsule reading had a mean absolute error of **0.206 °C** two hours later. Using the other 11 participants’ baseline offsets gave **0.252 °C**. The personal correction reduced mean absolute error by **0.046 °C**. The peer correction placed one more person inside the original study’s ±0.25 °C agreement band, 8 of 12 versus 7 of 12. Both calibrations left the same **+0.189 °C** mean signed error. [Numerical results](result.json) · [Source workbook](https://doi.org/10.6084/m9.figshare.22299121.v1)

## The held-out comparison

The original study compared greenTEG CORE with an ingested gastrointestinal temperature capsule during a seated cold-water challenge and a subsequent running trial. The participants drank 4 °C water during the first five minutes of a two-hour sitting period. The public workbook contains paired readings from all 12 people at minute 0 and every 20 minutes through minute 120. We fixed the calibration and evaluation rules before calculating paired errors. The published group results and a single capsule-only column were visible during screening. [Original study](https://doi.org/10.1016/j.jtherbio.2023.103622) · [Retrospective analysis plan](plan.txt)

For each person we subtracted a baseline offset from their minute-120 wearable reading and evaluated it against their capsule at that visit. The personal offset was their own initial wearable-minus-capsule difference. The peer offset was the mean initial difference in the other 11 people. The raw reading used a zero offset. The external correction subtracted the published +0.11 °C active-period mean difference between Calera Research and an e-Celsius capsule in a separate nine-person free-living study. That study’s methods define the difference as wearable minus capsule. It reported the mean from quality-accepted records more than six hours after capsule ingestion. Applying that mean as a correction here is part of this analysis. [Independent study, methods and Table 1](https://doi.org/10.1016/j.sbsr.2026.101054) · [Source versions and constants](sources.json)

| Correction applied to the wearable | Mean signed error, °C | Mean absolute error, °C | Root mean squared error, °C | Within ±0.25 °C |
| --- | ---: | ---: | ---: | ---: |
| Raw reading | −0.304 | 0.332 | 0.386 | 4/12 |
| Other participants’ baseline offsets | +0.189 | 0.252 | 0.318 | 8/12 |
| Own baseline offset | +0.189 | 0.206 | 0.232 | 7/12 |
| Independent free-living active-period offset | −0.414 | 0.417 | 0.477 | 3/12 |

Signed error is corrected wearable temperature minus the simultaneous capsule reading. All corrections used the same 12 held-out measurements. Across all 72 post-baseline seated pairs, giving each participant equal weight, mean absolute error was 0.315 °C raw, 0.284 °C with peers, 0.227 °C with personal calibration and 0.406 °C with the external correction.

## Uncertainty and transfer

The prespecified 95% percentile interval for the 0.046 °C personal-over-peer reduction was **0.006 to 0.115 °C**. We resampled whole participants 20,000 times and refit the peer offset every time, excluding every copy of the evaluated person. Deleting one participant at a time gave reductions from 0.037 to 0.057 °C. As a sensitivity check added after seeing the percentile interval, reflecting its endpoints around the point estimate gives a basic bootstrap interval of **−0.023 to +0.087 °C**. With 12 people, the inference about a positive population benefit depends on the interval construction.

The independent active-period correction **increased** mean absolute error by **0.085 °C** relative to raw readings. The participant-bootstrap 95% interval for the increase was **0.042 to 0.110 °C**, conditional on the published external mean. Using either endpoint of the rounding interval for +0.11 °C gave increases of 0.081 and 0.089 °C. The external paper used a different study population, recording setting and device configuration. Its published offset summarizes repeated minutes. Source-study uncertainty is outside this interval.

## Relevance to mean body temperature

The mean wearable-minus-capsule offset moved from −0.493 °C before water ingestion to −0.304 °C at two hours. Consequently, the cohort’s mean temperature change measured by the wearable exceeded the capsule-measured change by 0.189 °C. The mean of all leave-one-person-out baseline offsets equals the mean of the individual baseline offsets when everyone contributes one complete pair. This accounts for the identical signed errors after personal and peer calibration, even though their individual absolute errors differed.

BIO-10036 asks about the decline in average human temperature across historical cohorts. Interpreting a difference between cohort means depends in part on the stability of the measurement offset. These paired modern measurements quantify that condition over one seated session. Generalization to historical instruments, ordinary unchallenged resting temperatures, population trends or their causes requires different evidence. Gastrointestinal temperature can be influenced by fluid ingestion, sensor location and transit. The observed discrepancy combines both measurement methods and the protocol. [Open card](https://unsolvedscience.org/problems/#BIO-10036) · [Historical cohort study](https://doi.org/10.7554/eLife.49555) · [Capsule measurement calibration](https://pmc.ncbi.nlm.nih.gov/articles/PMC5406512/)

## Prior work

The source paper reports group bias, the peak cooling response and exercise measurements. A related 2026 paper examines a separate hyperhydration condition in the investigators’ running-trial program. Its full text reports that the underlying data are available on request. The Japanese free-living work reports sleep and activity agreement. The addition here is a paired comparison of personal versus peer baseline offsets at the later seated visit, the fraction meeting the original error band and an external-offset transfer calculated on the same participants. [Original comparison](https://doi.org/10.1016/j.jtherbio.2023.103622) · [Related hyperhydration study](https://doi.org/10.3390/s26165042) · [Free-living comparison](https://doi.org/10.1016/j.sbsr.2026.101054)

The open card has a real statement and appears in the project’s actionable list. The upstream scope audit and matched repeat-examination analysis address different questions. The earlier fork result compares fast and three-minute oral modes. We checked upstream PRs in all states, the site’s claims, verified results, empirical track, milestones, Graveyard, and the primary studies and dataset. Both the initial and final project searches returned zero strong hits offline and online. The offline index had zero entries. Semantic Scholar returned HTTP 429 and Grokipedia returned HTTP 404 in the online searches. The advisory claim pointed to the existing scope audit and release confirmed no lease owned by RickyDash. [Scope audit](https://github.com/Okidoki9903/unsolved-science/pull/3673) · [Repeat examinations](https://github.com/Okidoki9903/unsolved-science/pull/3874) · [Earlier oral-mode check](https://github.com/RickyDash/unsolved-science/tree/research/bio-10036-oral-mode-transfer)

## Reproduce

Run these commands in this artifact directory with Python 3.12.14. The two scripts independently download the same versioned workbook through Figshare’s file endpoints. Both also accept `--workbook PATH` for offline replay.

```sh
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python analysis.py --output replay.json
python verify.py --result replay.json --output checked.json
cmp result.json replay.json
cmp independent.json checked.json
```

The 35,217-byte downloads matched the repository’s MD5 and the pinned SHA-256. Fresh acquisition reproduced the aggregate JSON byte for byte. The independent implementation reads the spreadsheet XML directly, subtracts the original decimal cells, fits each participant’s peer average explicitly and checks all 55 aggregate values to absolute tolerance 10⁻¹⁰. It uses the same specified random generator and seed and repeats both contrasts over all 20,000 participant draws. The public result contains aggregate statistics. [Primary analysis](analysis.py) · [Independent calculation](verify.py) · [Verification output](independent.json) · [Reproducibility manifest](repro.json)
