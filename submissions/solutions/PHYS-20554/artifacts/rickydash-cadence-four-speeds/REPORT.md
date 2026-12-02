# How often does a step counter stay below 5% error for the same person at four speeds?

The CADENCE-adults study reports 15 of 21 device configurations with mean absolute percentage error (MAPE) below 5% over normal walking speeds. The released bout data reproduce all 15 names. A second question concerns consistency for one person. Among the same 17 participants with four usable readings for the Samsung Gear Fit2 Pro and Garmin vivoactive 3, seven stayed below 5% with both devices, nine with Garmin alone, none with Samsung alone and one with neither. Their pooled MAPEs across all available normal-speed bouts were 3.91% for Samsung and 2.00% for Garmin. [Study and published digital catalog](https://doi.org/10.1186/s12966-022-01350-9) · [Final analytical dataset and dictionary](https://doi.org/10.6084/m9.figshare.21067825.v1)

## Method

We used the four normal treadmill settings in the study (2.5, 3, 3.5 and 4 mph, reported as 4.0–6.4 km/h). Each bout lasted five minutes. The reference was a technician's direct step tally, with video available to adjudicate uncertain counts. In Additional file 4, we matched the device and `Hand_Count` records by anonymized participant and treadmill speed, checked uniqueness and retained numeric zeros as device readings. All reference counts in paired bouts were positive. Rows marked `NA` represent unavailable counts. There were 258 people with 1,812 observed walking bouts overall. At the four settings there were 232, 223, 194 and 128 observed reference bouts, respectively.

For each available pair we computed 100 × |device − reference| / reference. We first averaged errors across all paired bouts per configuration and checked the identities of the configurations below 5% against those named in the abstract. Giving each of the four speeds equal weight also selected the same 15. For the individual endpoint we required four pairs from the same person and compared each absolute difference with 5% of its corresponding reference. One out-of-range bout is sufficient to miss the endpoint. The strict cutoff matches the published inequality. Allowing exact equality gives the same participant counts for all 15 qualifying configurations. The paper's digital catalog already provides speed-specific means. The four-bout outcome requires linking the same person's observations across speeds.

## Results

| Configuration with pooled MAPE <5% | Pooled MAPE | People with ≥1 pair | People below 5% at all four speeds / people with four pairs |
| --- | ---: | ---: | ---: |
| Actical (waist) | 4.13% | 226 | 119/125 |
| ActiGraph GT9X (waist) | 3.75% | 229 | 104/126 |
| activPAL (thigh) | 0.86% | 225 | 122/124 |
| Apple Watch Series 1 | 3.72% | 149 | 44/60 |
| Fitbit Ionic | 3.91% | 75 | 10/17 |
| Fitbit One | 0.50% | 157 | 108/110 |
| Fitbit Zip | 1.26% | 75 | 16/17 |
| Garmin vivoactive 3 | 2.00% | 75 | 16/17 |
| Garmin vivofit 3 | 1.62% | 75 | 40/43 |
| GENEActiv (waist) | 0.97% | 208 | 118/122 |
| NL-1000 | 1.63% | 232 | 115/126 |
| PiezoRx | 1.49% | 75 | 14/17 |
| Samsung Gear Fit2 | 2.33% | 78 | 38/47 |
| Samsung Gear Fit2 Pro | 3.91% | 75 | 7/17 |
| StepWatch (ankle) | 0.95% | 227 | 116/125 |

**How much is determined by observed bouts?** In the 75 people with at least one Samsung Gear Fit2 Pro pair, 37 had a measured error of at least 5% at some speed, seven met all four thresholds, and 31 had no observed failure but incomplete data. The four-bout pass count is therefore bounded by 7–38 of 75 under arbitrary outcomes for missing bouts. For Garmin vivoactive 3 the corresponding counts are seven with an observed failure, 16 confirmed passes and 52 unresolved, giving bounds of 16–68 of 75. Only 17 people in each device's observed cohort had four measured criterion bouts. The bounds describe information in the released measurements and require no assumption about why someone stopped.

## Interpretation and limits

The published average-accuracy classification replicates. It can coexist with substantial variation in a single person's ability to stay below the same cutoff across four speeds. The all-four criterion is deliberately stricter and is an added endpoint. The 17-person Samsung–Garmin illustration was selected after inspecting the configurations and has no confirmatory significance test. It compares different models worn on different wrists. The analysis cannot isolate a brand or placement effect.

The treadmill protocol stopped for several reasons, including a transition to running, heart rate, exertion and participant preference. The four-pair proportions condition on reaching the top normal speed and obtaining usable device data. The missing-bout bounds can include hypothetical speeds a person would not have completed safely. Device availability also varied by age cohort and enrollment period. Cross-device percentages with different denominators do not establish a population ranking. Each speed was measured once, so the result concerns consistency across workloads during one laboratory protocol. Day-to-day repeatability and free-living performance require other data. The direct tally itself can have counting error.

## Reproduction

Run from this directory with Python 3.12. The script checks the versioned input SHA-256. The output includes pooled and equal-speed MAPE, per-speed error and sample size, strict and inclusive completion counts, and missing-bout bounds for every configuration. A separate SQLite analysis re-joins the original worksheet and checks the results. The artifact contains aggregate outputs.

```sh
python -m pip install -r requirements.txt
curl -fL https://ndownloader.figshare.com/files/37382734 -o /tmp/cadence.xlsx
python audit.py /tmp/cadence.xlsx > /tmp/cadence-results.json
cmp result.json /tmp/cadence-results.json
python crosscheck.py /tmp/cadence.xlsx result.json
```

The parent catalog entry identifies informative interpretation of wearable measurements as a grand challenge. This contribution supplies one observed-reference benchmark for expert review. [Catalog source](https://doi.org/10.3389/felec.2021.668619)
