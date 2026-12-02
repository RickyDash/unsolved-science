# Repeatable portable hearing thresholds and agreement with manual audiometry

In the Odense R-App study, **99 of 101 ears (98.0%)** kept the same classification across two smartphone tests. Among 29 ears above the study's 25 dB HL cutoff on a manual audiogram, **8 (27.6%)** read at or below the cutoff on both smartphone tests. The participant-bootstrap 95% interval was **11.4%–46.2%**. In a separate fine-slider study, **72 of 74 ears (97.3%)** kept the same classification and **5 of 54 manually positive ears (9.3%)** fell at or below the cutoff twice (95% interval **0.0%–21.2%**). Both studies were conducted in Odense. [R-App study and manual reference](https://doi.org/10.1371/journal.pone.0291412) · [Slider study](https://doi.org/10.1080/14992027.2024.2396523) · [Slider workbook](https://doi.org/10.5281/zenodo.10421978)

## A fixed threshold on paired ears

We applied the R-App paper's criterion of a pure-tone average **strictly above 25 dB HL**. The released workbook calculates the arithmetic mean of each ear's air-conduction thresholds at 500, 1,000, 2,000 and 4,000 Hz. We applied the same four frequencies and cutoff to the clinical reference, both portable tests and the second study's final fine-slider readings. The cutoff is specific to this comparison. Results below require a manual audiogram and both device tests with all four frequencies measured in the same ear. [R-App S1 workbook](https://doi.org/10.1371/journal.pone.0291412.s001) · [Slider data and variable dictionary](https://doi.org/10.5281/zenodo.10421978)

| Device | Complete ears (people) | Same category on both tests | First-test sensitivity | Manual-positive ears at or below 25 twice | Participant-bootstrap 95% interval for these misses |
| --- | ---: | ---: | ---: | ---: | ---: |
| R-App smartphone | 101 (53) | 99/101 | 20/29 (69.0%) | **8/29 (27.6%)** | 11.4%–46.2% |
| AMTAS, same study | 106 (53) | 101/106 | 22/29 (75.9%) | **6/29 (20.7%)** | 7.7%–34.8% |
| Fine-slider smartphone | 74 (37) | 72/74 | 49/54 (90.7%) | **5/54 (9.3%)** | 0.0%–21.2% |

Repeating the measurement identified one of the nine manual-positive ears missed by the first R-App test and one of the seven missed by the first AMTAS test. The slider's five first-test misses persisted. Among the 20 manually negative ears in the slider study, all were negative on its first test and two were positive at retest. The two studies recruited different case mixes and used different interfaces. Their estimates are reported separately. Participant overlap across studies cannot be established from the public records.

The difference was concentrated near the cutoff but also occurred farther away. For manual averages above 25 through 30 dB HL, the repeated misses were 6/12 with R-App, 5/10 with AMTAS and 2/3 with the slider. For manual averages above 30, the corresponding counts were 2/17, 1/19 and 3/51. Among people with a manual-positive ear in the complete paired analysis, at least one ear was missed twice in 7/17 R-App participants (exact 95% interval 18.4%–67.1%), 6/17 AMTAS participants (14.2%–61.7%) and 3/27 slider participants (2.4%–29.2%).

## Two published tables checked against their source workbooks

**R-App Table 2.** All 12 published severity-category counts reproduce in 106 ears with all three first measurements. The eight-ear net excess of R-App readings in the normal category came from **nine** manual-positive ears classified as normal and **one** manual-normal ear classified as positive. AMTAS had seven and three, respectively. The 106-ear comparison in the paper and the 101-ear R-App repeat analysis have different inclusion criteria. [Original Table 2](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0291412#pone-0291412-t002) · [Archived data](https://doi.org/10.1371/journal.pone.0291412.s001)

**Slider Table 3.** Its caption says the fine-slider threshold was subtracted from the manual threshold. The printed means use **slider minus manual**, as the Results text describes. The workbook reproduces the six signed means in frequency order as **−7.2, −7.8, −5.7, −5.9, −0.3 and 0.0 dB** from 250 to 8,000 Hz. It also reproduces the six sample sizes, standard deviations and absolute-difference summaries. The caption's subtraction would reverse the five nonzero entries. The article's interpretation of lower slider thresholds at low frequencies agrees with the data. [Published article and Table 3](https://doi.org/10.1080/14992027.2024.2396523) · [University copy](https://findresearcher.sdu.dk/ws/portalfiles/portal/270087397/Development_and_evaluation_of_a_novel_user-operated_slider-based_audiometry_method.pdf)

## Missing readings, uncertainty and interpretation

The first study supplied 116 manually measured ears from 58 people, including 33 ears above the cutoff. Missing component thresholds, quality exclusions, equipment limitations and absent visits reduce the paired samples. No blank or error cell was scored as a hearing level of zero. Across **all 33** manual-positive ears, assigning unknown device classifications either way permits **8–11** repeated misses for R-App and **6–7** for AMTAS, using the available complete test averages. The slider study supplies complete four-frequency data for all 74 ears. None of the component readings entered the five-decibel exclusion zone near the slider's calibrated output maximum. Its published high-frequency exclusions at 6,000 and 8,000 Hz do not enter this average.

The intervals resample whole participants with all their complete ears, 9,999 times. Independently enumerating the full participant-bootstrap distribution gives intervals of 11.1%–46.2%, 7.7%–34.6% and 0.0%–20.8% in table order. The discrete slider interval includes zero because a resample can omit all three people who account for its five misses. The per-person binomial intervals above describe a separate outcome.

The manual reference is a measured behavioral threshold with its own uncertainty. In the R-App study, people with known hearing loss could have been manually tested up to six months before enrollment. The two automated tests were separated by a short break. The slider study also offered a short break between tests. The source releases supply one manual audiogram per participant. These observations establish repeatability and cutoff agreement in the tested samples. They cannot determine true hearing change, diagnostic accuracy for an underlying condition, or performance in an unselected population. [R-App methods](https://doi.org/10.1371/journal.pone.0291412) · [Slider methods](https://doi.org/10.1080/14992027.2024.2396523)

## Reproduce

Use Python 3.12 in a fresh environment. The independent check also uses Poppler's `pdftotext`.

```sh
python -m pip install -r requirements.txt
python audiometry.py /tmp/odense-pta-source --fetch --out /tmp/odense-pta.json
cmp result.json /tmp/odense-pta.json
python crosscheck.py /tmp/odense-pta-source /tmp/odense-pta.json --fetch-paper
```

The two workbooks and PLOS XML have pinned checksums. The publisher's Figshare copy of the R-App workbook has the same SHA-256 as the PLOS download. The University of Southern Denmark adds a creation timestamp to each downloaded PDF. The independent check reads the caption, Results wording and 30 numeric Table 3 cells from the published article. It decodes the two workbooks' XML directly, checks stored four-frequency averages and all eight paired classification cells per device, and verifies bootstrap quantiles using integer counts of all possible participant resamples. [PLOS data mirror](https://figshare.com/articles/dataset/Evaluation_study_data_set_/24140829) · [Versioned slider data](https://zenodo.org/records/10421978)

Both project prior-art checks returned zero strong hits. The local index was empty and the online run reported three service errors. The two source reports, DOI metadata, citing works, upstream PRs, site claims, verified results, milestones, empirical track and Graveyard contained no matching double-miss calculation on these archives. The earlier same-card PRs test an abstract sensory cue-fusion model. [Open perception card](https://unsolvedscience.org/problems/#BIO-10054) · [Same-card audit](https://github.com/Okidoki9903/unsolved-science/pull/3496)
