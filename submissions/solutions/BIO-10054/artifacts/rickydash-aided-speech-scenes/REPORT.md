# Can two standard speech tests bracket one listener’s hearing-aid benefit?

All four virtual listening scenes had a mean hearing-aid benefit between the two standard-test means, as Gerken and colleagues reported. When the comparison was made **within each of 31 hearing-aid users**, the range between their own two standard-test benefits contained all four scene benefits for **6 listeners (19.4%, exact 95% interval 7.5%–37.5%)**. Six listeners had no scene inside their range. The conventional measures still helped predict an individual’s measured benefit. For a held-out listener, their two-test average reduced root mean squared error from **3.27 to 2.13 dB**, a **1.14 dB reduction** (refitted participant-bootstrap 95% interval **0.33–2.13 dB**). [Clinical study](https://doi.org/10.1080/14992027.2026.2615093) · [Versioned data](https://doi.org/10.5281/zenodo.17091997)

## What was measured

The Oldenburg sentence test adaptively estimates the signal-to-noise ratio at which a listener correctly identifies 50% of presented speech. Each condition contributes a measured threshold in dB SNR. Benefit equals the unaided threshold minus the aided threshold, so positive values mean that speech could be understood at a lower signal-to-noise ratio with the hearing aids. Of 76 listeners, 20 had normal hearing, 25 had hearing impairment and did not use hearing aids, and 31 used their own bilateral commercial aids. All 31 users had all twelve target thresholds. The remaining 45 had six unaided thresholds each. Training runs were excluded. [Dataset description](https://doi.org/10.1080/14992027.2025.2601653) · [Archive and condition dictionary](https://doi.org/10.5281/zenodo.17091997)

The two standard configurations place the speech source in front of the listener and the noise either in front (S0N0) or to the side (S0N90). The separately acquired reference measurements used two virtual living-room layouts, a pub and an underground station. The primary analysis uses the published SQL table. Its six mean benefits reproduced the study’s group ordering. Its 15 pairwise benefit correlations matched the upper triangle of Table 2 at the printed precision, including correlations of 0.71–0.81 between S0N0 and the four scenes. [Revised source manuscript, Figure 6 and Table 2](https://doi.org/10.5281/zenodo.17748199)

## Coverage within listeners

For each listener, the lower and higher of their two standard benefits defined a closed interval. In six listeners S0N90 gave the smaller benefit. The endpoints were distinct in all 31. At the group level, the two standard means were 2.59 and 5.28 dB.

| Listening scene | Mean benefit (dB) | Below personal range | Inside personal range | Above personal range | Held-out RMSE with scene mean (dB) | Held-out RMSE with personal midpoint and offset (dB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Asymmetric living room | 4.29 | 8 | 14 | 9 | 3.72 | 2.37 |
| Symmetric living room | 3.55 | 7 | 17 | 7 | 3.27 | 2.27 |
| Pub | 3.59 | 6 | 19 | 6 | 2.92 | 1.69 |
| Underground station | 3.20 | 8 | 18 | 5 | 3.11 | 2.13 |

Overall, **68 of 124** listener–scene measurements fell in range (54.8%, participant-bootstrap 95% interval 43.5%–66.1%). The numbers of people with zero, one, two, three or four scenes inside were 6, 1, 11, 7 and 6. Counting the four scenes together when resampling preserves their dependence within a listener. The interval for the all-four proportion uses the exact binomial method across listeners.

For each person we also measured the furthest any scene lay outside their standard interval, assigning zero to an in-range scene. The median worst distance was 1.0 dB and the 90th percentile was 3.9 dB. Expanding each range by 2 dB at both ends covered 111 of 124 measurements and all four scenes for 21 of 31 listeners. The paper cites 2 dB as a benchmark for the magnitude of hearing-aid benefit. Its use here is a sensitivity analysis. Clinical acceptability of a 2 dB prediction error would require separate validation. [Study discussion](https://doi.org/10.1080/14992027.2026.2615093)

## Prediction for a held-out listener

Each listener was withheld in turn. For each scene, the baseline predicted the other listeners’ average observed benefit. The personal prediction used the held-out listener’s mean benefit in the two standard tests plus the other listeners’ average difference between that scene and their standard-test mean. This fixes the calibration slope at one. Fitting a separate slope for each scene using only the training listeners gave an RMSE of 2.13 dB and a reduction of 1.13 dB (95% interval 0.29–2.00). Root mean squared error weights the four scenes and the listeners equally. Each of the 9,999 participant bootstrap samples refits the models and removes every copy of the held-out listener. These estimates describe the four specified scenes for listeners from this cohort.

## Agreement between released files

The SQL table and summary spreadsheet agreed on all 642 nontraining thresholds. Each of the 642 original MATLAB session files had 20 scored trials at the 50% target. The saved session threshold agreed with its matching parameter-file threshold in all 642 cases at the archive’s 0.1 dB precision. **Thirty-six** saved thresholds differed from the spreadsheet, with a maximum absolute difference of 3.1 dB across all participants. Within the 31 hearing-aid users, **10 of 372 thresholds** differed, by at most 0.4 dB, affecting 10 of the 186 calculated benefits. The release describes the spreadsheet as extracted thresholds and gives no row-specific reconciliation.

Repeating the analysis from the saved session thresholds gave identical coverage decisions for **all 124** comparisons, including the sensitivity analysis. The scene-mean and personal-prediction errors were 3.266 and 2.126 dB, with a reduction of 1.139 dB (95% interval 0.347–2.128 dB). The independent code recomputes calibration by explicitly removing each listener before fitting every fold. It also checks the published correlation table against the workbook. The [aggregate source check](source-check.json) and [primary results](result.json) contain both sets of estimates.

## Interpretation and scope

The group ordering and correlations are reproducible. The participant-level results quantify how often the standard tests bracket a person's measured benefit and how much the tests improve prediction on an unseen person. The observed ranges have no nominal coverage probability. All six conditions were measured in one laboratory cohort, using the listeners’ own devices and settings. Unaided testing at appointment two preceded aided testing at appointment three. Practice, visit effects and threshold measurement error can contribute to the observed differences. Transfer to another cohort, new scenes, repeat visits and everyday hearing remain untested. This is a restricted functional-perception result for BIO-10054. The experiment measures correct word recognition under controlled acoustics and does not identify a neural integration mechanism.

The pre-computation search checked the primary article, its revised manuscript and data dictionary, related citing work, all-state upstream PRs, site claims, verified results, milestones and Graveyard. The two located same-card PRs cover cue fusion and trial-wise cue selection. A related FADE study models speech thresholds using listener-specific auditory measurements. The searches located no prior analysis of coverage by each listener’s two conventional hearing-aid benefits plus held-out absolute prediction error for these four scenes. The project’s offline index was empty. Its online run reported zero strong matches, with OpenAlex and Semantic Scholar returning HTTP 429 and Grokipedia returning HTTP 404. Novelty is scoped to that search. [Same-card audit](https://github.com/Okidoki9903/unsolved-science/pull/3149) · [Related upstream PR](https://github.com/Okidoki9903/unsolved-science/pull/3496) · [FADE model](https://doi.org/10.1016/j.heares.2026.109882)

## Reproduce

Run from this directory with Python 3.12 and Poppler’s `pdftotext` on the path. Both scripts verify the SHA-256 hashes of the versioned data and manuscript. The commands write aggregate results to a temporary directory.

```sh
python -m venv /tmp/aided-scenes-env
/tmp/aided-scenes-env/bin/python -m pip install -r requirements.txt
/tmp/aided-scenes-env/bin/python scenes.py /tmp/aided-scenes-source --fetch --out /tmp/aided-scenes.json
/tmp/aided-scenes-env/bin/python crosscheck.py /tmp/aided-scenes-source /tmp/aided-scenes.json --out /tmp/aided-scenes-check.json
cmp result.json /tmp/aided-scenes.json
cmp source-check.json /tmp/aided-scenes-check.json
```
