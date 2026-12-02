# Scosche Rhythm24 vigorous-zone duration and timing

Neudorfer et al. reported that Scosche Rhythm24 recorded 2.6% less vigorous-zone time than the medical-grade ECG (Figure 5C). From their public aligned heart-rate release, we reproduce the displayed 12.8 ECG minutes, 12.5 Scosche minutes, and −2.6% pooled volume error at the published precision. The two streams disagree on 4,200 paired seconds, with pooled vigorous-zone sensitivity 89.91% and precision 92.31%. [Paper, sections 2.4.3.3, 2.5–2.8, and Figure 5C](https://doi.org/10.1111/sms.14756) · [Public data](https://doi.org/10.5281/zenodo.13767292)

## Method

Use the 31 recording files containing day-one treadmill data in the public Scosche archive. Use the maximum available treadmill ECG heart rate in each file for that session's reference peak (mean 155.77 bpm, SD 20.05, matching the rounded ECG peak for the Scosche subset in Table 2). Apply the same inclusive 77–95% of reference peak bounds to both devices. Round each boundary to the nearest whole bpm, ties upward, for the Figure 5C reconstruction. Of 144,069 rows in these files, 144,041 have both heart rates. We retain the authors’ alignment and treat each eligible row as one paired second. We use the file key for within-session grouping and do not read the local-time field for the analysis or report any participant-level records.

Both devices classify 21,483 seconds as vigorous. Scosche alone classifies 1,790 as vigorous and ECG alone classifies 2,410. Another 118,358 seconds are outside the zone in both streams. Dividing 23,893 ECG seconds and 23,273 Scosche seconds by 31 participants and 60 seconds/minute gives 12.8457 and 12.5124 minutes per participant. Pooled net volume error is (1,790 − 2,410) / 23,893. Disagreement normalized to ECG-positive time is (1,790 + 2,410) / 23,893 = 17.58%. Positive Jaccard overlap, the fraction of seconds labeled vigorous by both among those labeled vigorous by either, is 83.65%.

Equal-participant weighting gives a mean signed volume error of −1.53% and a mean absolute volume error of 5.69%. The mean Jaccard overlap is 84.67% (exploratory participant bootstrap percentile interval 82.08–87.14%, 10,000 resamples). All 31 sessions have ECG-positive seconds for the primary comparison.

| Scope and cutoff | Paired seconds | Pooled net volume error | Pooled positive overlap |
| --- | ---: | ---: | ---: |
| Full day-one files, rounded 77–95% | 144,041 | −2.59% | 83.65% |
| Full day-one files, exact 77–95% | 144,041 | −2.68% | 83.07% |
| Tagged day-one activities, rounded 77–95% | 86,107 | −1.16% | 87.20% |
| Tagged day-one activities, exact 77–95% | 86,107 | −1.49% | 86.71% |
| Tagged day-one activities, at least 77% | 86,107 | −1.79% | 91.27% |

## Limits

The published 10% criterion applies to aggregate time. That result is reproduced at reported precision; the timing analysis measures how false positives and false negatives offset in total duration. The reconstruction uses observable maxima and an inferred rounding rule. Agreement at printed precision does not establish the original SPSS commands. The analysis is conditional on the released paired data and on retrospective ECG-to-device alignment over the original recording. It cannot determine native synchronization or live display latency, performance during discarded or unrecorded periods, or classification against an independent metabolic reference. The full day-one files include rows labeled `no_activity`, which can include times before the protocol or between tasks. This is one device, cohort, and protocol. It is a bounded validation result under the wearable-electronics catalog entry, with scientific review requested.

## Reproduction

Run from this artifact directory with Python 3.12 and the pinned requirements.

```sh
python -m venv /tmp/scosche-zone-venv
/tmp/scosche-zone-venv/bin/pip install -r requirements.txt
curl -fL https://zenodo.org/api/records/13767292/files/Scosche.sav/content -o /tmp/Scosche.sav
/tmp/scosche-zone-venv/bin/python audit.py /tmp/Scosche.sav > /tmp/scosche-zones.json
cmp result.json /tmp/scosche-zones.json
/tmp/scosche-zone-venv/bin/python crosscheck.py /tmp/Scosche.sav result.json
```

The main script checks the archive SHA-256. The second implementation independently counts the primary comparison with row loops and integer cutoff arithmetic. The JSON records the activity breakdown and sensitivity analyses.

The current catalog entry was checked against upstream PRs, live claims, verified results and the Graveyard before analysis. [PR #1352](https://github.com/Okidoki9903/unsolved-science/pull/1352) concerns energy use at equivalent sensing service under the same entry. [Vora's reanalysis](https://askvora.com/research/heart-rate-study) reused the cohort for rate-error and activity comparisons. Its reported endpoints differ from Figure 5C reconstruction and vigorous-zone timestamp concordance.
