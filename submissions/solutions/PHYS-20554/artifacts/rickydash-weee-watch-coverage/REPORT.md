# Wearable heart-rate agreement depends on which minutes have a report

In the WEEE treadmill, cycling and rest protocol, the Apple Watch Series 6 was within 5 bpm of the chest ECG-derived heart rate in 174 of its 198 reported minutes (87.9%). Fitbit Sense was within 5 bpm in 238 of 425 (56.0%). Across all 435 eligible minutes, Fitbit delivered a documented within-5-bpm value more often (54.7% versus 40.0%). This addresses an explicit use proposed by the dataset authors, comparison of commercial watch heart rates with the simultaneously worn Zephyr BioHarness. [Data descriptor, Methods and Usage Notes](https://doi.org/10.1038/s41597-022-01643-5) · [Versioned dataset](https://doi.org/10.5281/zenodo.6420886)

| Watch | Eligible minutes with a reading | Within 5 bpm, among reported minutes | Within 5 bpm, among all eligible minutes | Median absolute difference when reported |
| --- | ---: | ---: | ---: | ---: |
| Apple Watch Series 6 | 198/435 (45.5%) | 174/198 (87.9%) | 174/435 (40.0%) | 1.0 bpm |
| Fitbit Sense | 425/435 (97.7%) | 238/425 (56.0%) | 238/435 (54.7%) | 3.5 bpm |

## Method

The data descriptor identifies six nominal five-minute stages, individually timestamped in the study schedule. We planned five one-minute bins anchored to the start of each stage per person. Of 510 planned minutes in 17 people, 30 came from one session with duplicated or out-of-order starts. We excluded that session. Another 37 minutes intersected more than one nominal stage window and eight had fewer than 45 distinct seconds of positive Zephyr HR. This left 435 uniquely assigned, reference-qualified minutes in 16 people. We kept gaps between stages outside the analysis. Requiring strict schedule order also avoids using activity labels where the sequence contradicts the published protocol.

We used positive values from the 1 Hz Zephyr summary HR (ECG-derived), Apple HealthAutoExport `heart_rate/Avg`, and Fitbit `heart_rate-* / value.bpm` exports. Apple timestamps contain UTC offsets of zero. The schedule, Zephyr and Fitbit times are interpreted by their printed clock values. The authors describe checking date, time and zone across devices. The commercial exports are shared across sessions, so the schedule provides the participant linkage. No lag was estimated and no absent values were filled. Multiple values for the same source and second receive one median. We compared each watch's median across reporting seconds to the Zephyr median over the full eligible minute. This evaluates the exported minute's representation of the reference, including possible differences between the seconds sampled by the two instruments.

A documented match requires an exported reading and an absolute difference ≤5 bpm. The 5 bpm tolerance and one-minute bin are analysis choices. Missing minutes contribute to the coverage denominator. Their unobserved HR errors remain unknown.

## Common-minute and participant checks

Both watches reported in 195 minutes. On that identical subset, Apple had 171/195 matches (87.7%) and Fitbit had 118/195 (60.5%). Equal weighting by participant gave an average Apple-minus-Fitbit difference of +26.4 percentage points among reported minutes and −14.9 points across all eligible minutes. On the latter outcome, Fitbit was ahead in 11 of 16 people, four favored Apple, and one tied.

| Stage | Eligible minutes | Apple within 5 bpm / reported | Fitbit within 5 bpm / reported |
| --- | ---: | ---: | ---: |
| Sitting | 66 | 30/31 | 62/62 |
| Standing | 71 | 27/28 | 58/65 |
| Cycling, first intensity | 77 | 20/23 | 25/77 |
| Cycling, second intensity | 74 | 17/20 | 30/74 |
| Running, first intensity | 72 | 36/43 | 27/72 |
| Running, second intensity | 75 | 44/53 | 36/75 |

The ordering persisted after requiring all 60 reference seconds (174 versus 237 documented matches in 434 minutes), after requiring ≥45 seconds with Zephyr HR confidence ≥80 (155 versus 213 in 375 minutes), and after allowing unique minutes from the out-of-order session (176 versus 248 in 445 minutes). Requiring two distinct watch-report seconds per minute reduced Apple's evidence to 126 matches in 134 reported minutes. Fitbit still had 238 in 425. Moving watch time stamps by ±5 seconds preserved the ordering. A full-hour displacement in either direction substantially reduced coverage for both watches. The sensitivity calculations test the printed clock assumption only. They do not externally verify synchronization.

## Limits

The Zephyr comparator is a chest monitor's ECG-derived HR output. The study includes raw ECG, but this analysis does not independently annotate it. The paper describes clock checks, and the export timestamps do not establish display latency, device firmware behavior or exactly when an internal measurement was taken. Coverage reflects what these exports contain. Missing reports could reflect wear, device settings, processing or export decisions. Unequal collection times within a minute can affect apparent agreement during transitions. The same person supplies repeated minutes, so these are descriptive results for 16 laboratory participants. Extending them to individual clinical decisions, free-living coverage or other devices requires separate evidence. The source proposes this comparison and does not claim a published Apple–Fitbit ranking for WEEE.

## Reproduce

Run from this directory with Python 3.12. The main script uses the Python standard library. The second implementation uses NumPy for an independent median calculation. The analysis checks the 651,557,047-byte archive's SHA-256. The second script shares the source decoders and independently assigns all scheduled seconds to bins to verify each stage, the common minutes and the primary counts.

```sh
python -m pip install -r requirements.txt
curl -fL --retry 2 'https://zenodo.org/api/records/6420886/files/dataset.zip/content' -o /tmp/weee.zip
python audit.py /tmp/weee.zip > /tmp/weee-results.json
cmp result.json /tmp/weee-results.json
python crosscheck.py /tmp/weee.zip result.json
```

The released archive is anonymized by the authors. The result contains aggregate counts and no session dates, timestamps, participant identifiers or demographic records. This is a bounded contribution to the catalog's question about informative interpretation of wearable measurements. [Catalog source](https://doi.org/10.3389/felec.2021.668619)
