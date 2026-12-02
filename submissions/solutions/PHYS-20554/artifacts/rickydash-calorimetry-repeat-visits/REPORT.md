# Do wrist calorie estimates agree as closely as two repeated calorimetry visits?

For three of four watches, the absolute error in session energy exceeded the same person's measured change between visits in 21 of 22 participants. For the Samsung Gear S this happened in 14 of 19 evaluable participants. The 2016 study documented average underestimation. The repeated human measurements provide a second way to interpret the size of an individual's error on this particular protocol. [Study, methods and Table 1](https://doi.org/10.1371/journal.pone.0154420) · [S1 study data](https://doi.org/10.1371/journal.pone.0154420.s001)

## Method

Twenty-two healthy volunteers completed the same 58-minute laboratory protocol twice, 48 hours to seven days apart, with portable MetaMax 3B indirect calorimetry. Each person wore two of four watches per visit, one on each arm, in a randomized and counterbalanced design. Each watch was worn once by each participant. We read only the `Energy_Expenditure` worksheet. For each participant we used the trial-number columns to match the two copies of the MetaMax session total for each visit. All 44 within-visit pairs agreed exactly. Three Samsung watch totals were missing. All 44 reference totals remained available.

For each available watch total, compute the absolute error against the reference from the visit on which the watch was worn. Independently of which watch was worn, compute the absolute difference between the two MetaMax totals for that person. Count an exceedance only when the first value is strictly larger. The paired excess is the first value minus the second, in kcal. Each person contributes at most once per device. The intervals below are descriptive 95% Wilson intervals for each device's exceedance proportion.

## Results

| Watch | People with watch data | Median absolute watch error (kcal) | Median paired excess (kcal) | Watch error larger than between-visit difference | 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Apple Watch | 22 | 112.5 | 99 | 21/22 (95.5%) | 78.2–99.2% |
| Fitbit Charge HR | 22 | 77.5 | 59.5 | 21/22 (95.5%) | 78.2–99.2% |
| Samsung Gear S | 19 | 31 | 15 | 14/19 (73.7%) | 51.2–88.2% |
| Mio Alpha | 22 | 72.5 | 64.5 | 21/22 (95.5%) | 78.2–99.2% |

The median absolute change in the criterion was 14.5 kcal across all 22 participants and 11 kcal among the 19 with complete watch data. On those same 19 people the Apple, Fitbit and Mio each had 18 exceedances. One Mio error tied the between-visit difference. If the three missing Samsung totals had been measured, the full-cohort count could range from 14/22 to 17/22.

As checks against Table 1, the device means and sample sizes reproduce to the displayed precision for all four models. The Apple and Samsung mean signed errors reproduce at −123.1 and −26.1 kcal. The Fitbit criterion mean in the released integer-kcal data is 299.0455 kcal, which rounds to 299.0 at one decimal. Table 1 prints 299.1. The released data do not establish the origin of this 0.1-kcal display difference. Fitbit and Mio have regression-based limits in the paper. The unadjusted signed-error summaries in the output are arithmetic descriptions.

## Interpretation and limits

The within-person comparison supports the paper's concern about session calorie accuracy even after allowing a reference change as large as the one observed between that person's visits. The denominator is a sample of young, healthy volunteers completing prescribed activities in the laboratory. The visit difference includes changes in physiology, exercise execution and calorimeter measurement. With only two visits, it is a noisy benchmark for an individual. The watch error and the visit difference share one reference reading. Neither instrument-only precision nor watch test–retest reliability can be estimated from this design. The kcal comparison follows the study's recorded totals and does not establish how individual proprietary algorithms account for resting energy. Extending this result to free living, current watch models, energy intake or weight change would require new evidence.

This is a bounded check of sensor-data interpretation under PHYS-20554. The paper, data and catalog editorial state the scientific context. The site lists expert review or laboratory confirmation for the broader problem. [Catalog source](https://doi.org/10.3389/felec.2021.668619)

## Reproduction

Run from this directory with Python 3.12. The script checks the input SHA-256 before reading data. The independent standard-library implementation opens the original XLSX as ZIP/XML and checks the visit contrast, sample sizes, ties, exceedance counts and median excesses. Only aggregate results are distributed.

```sh
python -m pip install -r requirements.txt
curl -fL 'https://journals.plos.org/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0154420.s001' -o /tmp/wallen-s1.xlsx
python audit.py /tmp/wallen-s1.xlsx > /tmp/wallen-results.json
cmp result.json /tmp/wallen-results.json
python crosscheck.py /tmp/wallen-s1.xlsx result.json
```
