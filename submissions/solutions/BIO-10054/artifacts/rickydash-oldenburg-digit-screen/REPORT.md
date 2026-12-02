# A German digit-triplet hearing screen against ear-specific audiometry

In 563 listeners tested with the standard 65 dB SPL masker, the published German broadband digit-triplet cutoff flagged **37 of 66 (56.1%)** with a four-frequency pure-tone average above 25 dB HL in one ear only and **323 of 338 (95.6%)** with an average above 25 in both ears. The difference was **39.5 percentage points** (95% interval 27.9 to 51.6). Of the 44 listeners with an elevated average who passed the speech screen, 29 had an elevation in one ear only. This result concerns supervised free-field playback in the Oldenburg Hearing Health Record (OHHR). [Archive v1.5.0.0](https://doi.org/10.5281/zenodo.21030397) · [Cohort publication](https://doi.org/10.1038/s41597-025-05884-y)

## Question and prior evidence

BIO-10054 asks, in part, how sensory reports relate to physical events and how the senses integrate information. This check asks whether a listener's recognition of digits from a loudspeaker can stand in for an elevation in either ear's separately measured audiogram. It reduces that restricted validation question to three participant-level comparisons at a fixed cutoff. Buschermöhle and colleagues published good/intermediate and intermediate/poor boundaries of −7.1 and −5.1 dB SNR for the German broadband test. Their validation reported 71% sensitivity and 98% specificity at the first boundary against an audiogram reference. The present analysis specifies a four-frequency reference separately for each ear. Differences in reference definition, presentation and case mix preclude a direct comparison of overall accuracy with those figures. [German threshold study](https://z-audiol.de/index.php/aus-der-zeitschrift/uebersichtsartikel/z-audiol-2015-54-1-6-13-buschermoehle-wagener-berg-meis-kollmeier)

Earlier headphone studies show that sensitivity to asymmetric loss depends on how digits and masking noise are delivered to the two ears. The OHHR paper describes its digit and sentence tests and compares audiological measures across self-reported hearing categories. The additional result here is the measured yield of the **fixed German boundary** for one-ear and two-ear audiometric elevations under free-field playback, including a comparison at the same worse-ear severity mix. No parameters were fitted on these listeners. [Prior headphone triage study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9010337/) · [OHHR study](https://doi.org/10.1038/s41597-025-05884-y)

## Protocol and measured reference

The archive includes 581 adults aged 18–86 years tested at one center in Germany in 2013–2015. It contains one digit-triplet record and one audiogram per participant. The release documents unaided listening, binaural free-field presentation in a sound-attenuated booth and a score in dB signal-to-noise ratio at 50% recognition. Higher scores indicate poorer recognition. The masker was set to 65 dB SPL for 570 participants and to 80 dB SPL for 11 with more severe impairment. Audiometry measured left and right air-conduction thresholds in dB HL. [Study and methods](https://doi.org/10.1038/s41597-025-05884-y) · [Archive, including MethodsDescription.pdf](https://doi.org/10.5281/zenodo.21030397)

We averaged 500, 1,000, 2,000 and 4,000 Hz separately in each ear. We required four distinct normal-status threshold readings per ear, including masked readings where present. Seven listeners lacked a complete bilateral reference. Of the 574 remaining, 563 were tested at 65 dB SPL. A screen referred at or above −7.1 dB SNR. No primary scores equaled the cutoff. The audiometric target used a strict greater-than-25 dB HL criterion. Both the screening boundary and the analytic choices in the local plan preceded the score-to-audiogram comparison. [Analysis plan](plan.txt) · [Source checksums and dictionaries](sources.json)

| Audiometric reference at 65 dB SPL | Flagged by screen | Passed screen | Accuracy for this group, with 95% interval |
| --- | ---: | ---: | --- |
| Neither ear above 25 dB HL | 26 | 133 | Specificity 83.6% (77.1–88.6) |
| One ear above 25 dB HL | 37 | 29 | Sensitivity 56.1% (44.1–67.4) |
| Both ears above 25 dB HL | 323 | 15 | Sensitivity 95.6% (92.8–97.3) |

Using either ear above criterion as the target gives 360/404 sensitivity (89.1%, 85.7–91.8). Using the better ear above criterion targets bilateral elevation and counts the one-ear group among the negatives. Under that definition specificity is 162/225 (72.0%, 65.8–77.5). A single pooled sensitivity therefore gives little indication of how many one-ear cases passed. Each participant contributes once. Group intervals use Wilson scores and the bilateral-minus-one-ear difference uses the unpaired Newcombe score interval. [Aggregate results](result.json)

## How much does severity explain?

| Worse-ear average (dB HL) | One-ear group flagged | Both-ear group flagged |
| --- | ---: | ---: |
| Over 25 through 40 | 30/50 | 98/111 |
| Over 40 through 55 | 2/7 | 141/142 |
| Over 55 | 5/9 | 84/85 |

Applying the one-ear group's severity distribution to both groups gave sensitivities of **56.1% and 90.9%**, respectively. The difference was **34.8 percentage points** (stratified bootstrap 95% interval 22.3–47.3). All 66 one-ear and 338 both-ear cases contributed. Independent enumeration of the conditional bootstrap distribution gave 22.3–47.5 points. The interval conditions on the three observed stratum sizes and weights. The one-ear group has only seven and nine listeners in the two higher strata. Residual differences in severity within strata, age and other characteristics can contribute to the contrast. [Aggregate results](result.json) · [Independent check](verify.py)

## Sensitivity to the protocol

| Change from the primary comparison | One-ear sensitivity | Both-ear sensitivity | Difference in percentage points (95% interval) |
| --- | ---: | ---: | ---: |
| Require the same recorded date for both measurements | 35/59 (59.3%) | 217/232 (93.5%) | 34.2 (22.0–47.2) |
| Define elevated average as above 20 dB HL | 19/53 (35.8%) | 359/390 (92.1%) | 56.2 (42.4–68.0) |
| Refer only at the published intermediate/poor boundary of −5.1 dB SNR | 4/66 (6.1%) | 231/338 (68.3%) | 62.3 (52.3–68.3) |
| Include the 11 sessions at 80 dB SPL | 37/66 (56.1%) | 334/349 (95.7%) | 39.6 (28.0–51.7) |

Dates matched for 428/563 in the primary sample. For 440/563 the dates were within 30 days, and the maximum separation was 573 days. Excluding the 80 dB SPL sessions holds the nominal standard masker level fixed. Their clinical selection limits interpretation of a between-level comparison. Using a strict greater-than rule at the speech boundary gives identical primary counts. [Aggregate results](result.json)

## Limits and review status

This archive tests recognition with both ears open in a supervised room. The reference is the four-frequency air-conduction average in each ear. An ear below the cutoff can still have elevated individual frequencies. The analysis cannot establish hearing-loss etiology, identify which ear the listener used to recognize a digit, or validate a headphone app, home test or clinical referral pathway. The observed sensitivity difference describes this selected cohort. The German cutoff study and OHHR share an Oldenburg center, and public identifiers do not establish whether participants overlap across studies. This is a fixed-rule transport check with an independent computation. External centers and prospective referrals remain to be assessed.

The project’s offline index contained zero entries. Its online search returned no strong hit and reported failures for OpenAlex, Semantic Scholar and Grokipedia. Direct checks covered the open card and its source, the current claims, verified results, milestones, empirical track, Graveyard, all-state upstream PR searches using the card, DOI, test name and author, and primary publications and citations. Upstream PRs #3149 and #3496 address a card specification audit. The two earlier fork studies tested portable pure-tone thresholds and hearing-aid benefit across listening scenes. No exact OHHR laterality and severity comparison surfaced in these checks. The advisory claim returned HTTP 403 during label creation. The release command confirmed that RickyDash held no lease. The project’s empirical criteria include scientific review. [Card](https://unsolvedscience.org/problems/#BIO-10054) · [Closed audit](https://github.com/Okidoki9903/unsolved-science/pull/3149) · [Related PR](https://github.com/Okidoki9903/unsolved-science/pull/3496)

## Reproduction

From this directory with Python 3.12.14, the following commands download the versioned archive twice for independent parsing. The first script traverses the four source tables in Python. The second uses SQLite JSON functions and relational joins, recalculates the score intervals with SciPy, and enumerates the conditional distribution of the severity-standardized difference. With a local archive, add `--archive /path/to/data.zip` to both Python commands.

```sh
python -m pip install -r requirements.txt
python analysis.py --output replay.json
python verify.py --result replay.json
cmp result.json replay.json
```

Both scripts verify the ZIP's SHA-256. The primary script also verifies each of the four selected members. Only aggregate results are stored here. The participant-level archive is distributed by its original authors under CC BY 4.0. [Versioned dataset](https://doi.org/10.5281/zenodo.21030397)
