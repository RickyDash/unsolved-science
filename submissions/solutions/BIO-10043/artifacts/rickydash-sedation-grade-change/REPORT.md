# Can frontal EEG track a one-grade change in bedside responsiveness?

In 57 held-out patients undergoing propofol sedation for endoscopy, adding the direction of change in a frontal EEG measure to the previous clinical grade reduced the mean three-class Brier score from **0.41294 to 0.40088**. The reduction was **0.01206** (95% participant-bootstrap interval **0.00105 to 0.01903**, 2.9% of baseline loss). The most probable direction was correct on 1,244 of 1,727 assessments using the previous grade alone and 1,239 using the added EEG signal. The added measurement modestly improved the probabilities assigned to the three possible outcomes. [DOSE-I source data](https://doi.org/10.5281/zenodo.18483292)

## What the previous studies established

Garbe et al. reported an AUC of 0.82 for discriminating response to hand-squeeze commands using the 8–30 Hz weighted spectral median frequency (WSMF). This was a binary response endpoint. Klimpel's earlier thesis used an optimized WSMF and found increasing patient-average frequencies across most adjacent sedation grades in an earlier 172-record series. Section 4.4 used the available seconds in each grade. The DOSE-I release carries each grade forward until the next assessment. A patient with high average frequency during lighter sedation can still have an EEG change in the wrong direction at the next bedside test. [Primary study, Table 1](https://doi.org/10.1177/2050640620959153) · [Klimpel thesis, section 4.4](https://websrv.physik.uni-halle.de/Fachgruppen/kantel/Bachelorarbeit_Klimpel.pdf) · [Release documentation, sections 3.2 and 5.4](https://doi.org/10.48550/arXiv.2607.02570)

The 2026 authors' classifier uses binary state labels. Their separate forecasting challenge predicts a future clinical grade about 60 seconds after a dose or a matched reference time. The present study pairs successive actual bedside assessments and asks whether EEG adds information about the direction of the second grade as it is recorded, given the first. The grade-change endpoint, split, signal offset, comparator and missing-reading rule were fixed before reading the participant values. [Authors' classifier](https://github.com/safe-ai-research/DOSE-I-Code/tree/a0834d693f9507c5a99a6a0664bde1f14f8c14d6) · [Forecasting challenge](https://safe-ai-research.github.io/DOSE-I-Challenge/)

## Reference, signal and held-out comparison

The release contains 171 recordings with two-channel frontotemporal EEG from a Philips IntelliVue monitor. The reference consisted of 7,328 bedside Modified Observer's Assessment of Alertness/Sedation (MOAA/S) markers. The recorded scale runs from 1 to 5, with the two extremes combined as described by the source. Clinical staff generally assessed patients at 30-second intervals, with timing changes allowed during the procedure. Consecutive raw grade markers 15–90 seconds apart qualified. Repeated equal grades were retained. The grade counts (3,791, 732, 967, 826 and 1,012) agreed in every recording with the authors' metadata. At 7,003 markers, a nonmissing filled grade was available on the first processed row within 1.1 seconds after the marker. It agreed with the raw marker at 6,758. All outcomes below use the original discrete events. [Technical report](https://doi.org/10.48550/arXiv.2607.02570)

For each marker, the primary analysis uses the latest released `WSMF30` timestamp at or before 10 seconds before the marker, with a maximum lookup gap of 1.1 seconds. The feature uses a nominally centered 1,024-sample window at 125 Hz. The time offset keeps the window before the recorded marker. The source does not give the start time of the verbal or physical assessment. Researchers had previously selected WSMF30 as the best of several binary-state features in these patients. Only the present change model was fitted on separate patients. [Original WSMF method](https://doi.org/10.1097/01.anes.0000278904.63884.4c) · [Released calculation](https://github.com/safe-ai-research/DOSE-I-Code/blob/a0834d693f9507c5a99a6a0664bde1f14f8c14d6/pEEG_estimation/pEEG_calculation.c)

Sorting pseudonymous recording IDs by a fixed SHA-256 rule assigned 114 to calibration and 57 to testing. The respective sets had 3,484 and 1,727 eligible pairs. Each training pair contributed to counts for a lower, equal or higher second grade. The baseline conditions on the previous clinical grade. The augmented model also conditions on whether WSMF30 fell, tied or rose across the two assessments. Both apply one pseudocount per possible clinical direction. When either EEG reading was missing, or a calibration cell was empty, the augmented model used the baseline. These models use each patient's earlier observed grade at prediction time. The held-out patients contributed no training counts.

The Brier score sums the squared errors of the three class probabilities, ranges from 0 to 2 and favors lower values. Each test patient received equal weight. Resampling patients independently within the calibration and test sets 5,000 times refitted all calibration cells and preserved the repeated observations within each record. Modal accuracy is the descriptive fraction of all test pairs, with a fixed tie preference for stability. The 1,727 pairs included 268 decreases, 1,196 unchanged grades and 263 increases. A valid EEG difference was available for 1,362 pairs (78.9%).

## Agreement at measured changes

Of 361 held-out one-grade changes, the EEG moved in the clinically expected direction on **180**, in the opposite direction on **91**, tied on **6**, and lacked a paired signal on **84**. Among the 54 patients with a readable change, mean per-patient agreement was **68.8%** (95% interval **61.3% to 76.2%**, half credit for ties). There were 56 patients with any one-grade change. Assigning every missing pair zero or full credit gives per-patient agreement bounds of **52.2% to 78.5%** in these 56 patients. The bounds require no assumption about why the signal was missing.

| Actual grade boundary, either direction | Correct | Reversed | Tied | Signal missing | Mean per-patient agreement with a reading |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 and 2 | 62 | 44 | 1 | 23 | 64.0% |
| 2 and 3 | 29 | 18 | 2 | 10 | 60.6% |
| 3 and 4 | 54 | 16 | 2 | 17 | 79.2% |
| 4 and 5 | 35 | 13 | 1 | 34 | 69.3% |

Across all readable observed assessments in each held-out patient, mean WSMF30 was higher at the higher grade for 42/53, 37/53, 42/54 and 37/52 patients at the four successive boundaries. These are grade averages within a patient. At 2 versus 3, only 29 of 49 readable consecutive changes had the expected direction. With the thesis variant `WSMF_Klimpel`, the primary calculation gave a Brier gain of 0.01223 and single-step per-patient agreement of 67.0%. Taking WSMF30 at the marker or 20 seconds before it gave gains of 0.01387 and 0.01148 respectively. The centered window at the marker can include samples collected afterward.

## Check from the raw EEG channels

An additional sensitivity calculation rebuilt the frequency measure from raw microvolt samples after the primary result was known. For each assessment, it used the whole-second center 10 seconds before the marker, starting four seconds earlier. Each usable channel supplied 1,024 consecutive observations at nominal 125 Hz. This calculation allowed up to 12 ms between successive samples and rejected duplicate samples within a window, clipped values above ±187.49 µV, and spans longer than 8.25 seconds. It applied the authors’ weighted Fourier-bin crossing rule and averaged readable channels. This specifies a new extraction from the released clock. The original intermediate device export is unavailable. [Authors’ C implementation](https://github.com/safe-ai-research/DOSE-I-Code/blob/a0834d693f9507c5a99a6a0664bde1f14f8c14d6/pEEG_estimation/pEEG_calculation.c)

The archive had 65,537 adjacent rows with an identical timestamp across three recordings. Each raw grade timestamp within a recording was unique. Across all 171 patients, both methods returned a reading for 6,172 assessments. Median absolute frequency difference was 0.061 Hz and mean absolute difference was 0.087 Hz. Of these, 5,236 (84.8%) were within one Fourier bin, allowing 0.001 Hz for rounding. Raw processing supplied 422 additional readings and missed 17 readings present in the released column. This difference reflects window placement and quality rules as well as the release grid.

With the raw calculation, 1,480 held-out pairs had a usable signal. Brier loss fell from 0.41294 to 0.39852, a gain of **0.01442** (refitted 95% interval **0.00463 to 0.02152**). Among the 361 one-grade changes, there were 194 correct directions, 103 reversals, 13 ties and 51 missing pairs. The mean per-patient concordance among those with readings was 69.2%. The small gain in probability scoring persisted across the two signal extractions.

## What the probabilities measure

Let `Y` be the three-component indicator of the clinical direction, `G` the preceding grade and `S` the sign of the EEG change. Under squared loss the best possible baseline is `p = E[Y | G]` and the best augmented predictor is `q = E[Y | G,S]`. Expanding `(Y-p) = (Y-q) + (q-p)` makes the expected cross term zero conditional on `G,S`. The population decrease in Brier loss is therefore `E[sum((q-p)^2)]`. Estimating the two sets of probabilities in training and measuring their losses in new people turns the question of information beyond the preceding grade into a testable comparison. The finite-sample gain can be negative. This is a restricted functional measurement result for BIO-10043, whose full question asks how general anesthetics work.

## Scope and reproducibility

One German endoscopy cohort contributed both calibration and test patients. Behavioral responsiveness was measured at selected moments with no second rater or independent cohort in this release. Procedural stimulation, movement, signal loss, locking a timestamp to the recording grid and the timing of the observer's keypress can all affect the association. Clinical decision benefit, subjective experience, receptor mechanism and performance during surgical general anesthesia remain unmeasured. Scientific review is requested.

From this artifact directory, use Python 3.12 and the pinned dependencies. `grades.py` downloads the three release ZIPs to a local cache and checks the published digests. `verify.py` independently parses master keyboard events, performs a separate time join and recomputes the score by summing squared class errors. `check_waveform.py` separately brackets the original waveform rows, reads the keyboard event strings, and checks both raw-clock duplicates and held-out waveform results. The JSON files contain aggregates only. The fixed release is available under CC BY 4.0 with the authors' data-use agreement. [Zenodo release and agreement](https://zenodo.org/records/18483292)

```sh
python -m pip install -r requirements.txt
python grades.py /tmp/dose-ordinal --fetch --out /tmp/dose-grade-result.json
cmp result.json /tmp/dose-grade-result.json
python verify.py /tmp/dose-ordinal /tmp/dose-grade-result.json
python waveform.py /tmp/dose-ordinal --out /tmp/dose-waveform-result.json
cmp waveform-result.json /tmp/dose-waveform-result.json
python check_waveform.py /tmp/dose-ordinal /tmp/dose-waveform-result.json
```

## Prior work and project checks

The live brief and actionable list identified an open BIO-10043 with a present statement. Upstream base `040bf415dca60f258c82dc7f68e5bd798e65b51a` contains no submission for this card. The all-state GitHub search covered the card, DOI, DOSE-I, MOAA/S, WSMF, the full feature name and sedation depth. The one DOSE-I keyword hit was an unrelated axonal injury prediction. No matching entry appeared in the site's claims, verified results, milestones, empirical queue or Graveyard. Both project prior-art checks ran. The offline index had zero entries. The online check returned no strong hit and reported HTTP 429 from OpenAlex and Semantic Scholar and HTTP 404 from Grokipedia. The card’s cited list of open problems, the primary paper, thesis, version 0.7 technical report, public code and challenge were checked directly. The advisory claim failed at upstream label creation with HTTP 403. The project has no registered scientific verifier for this card. [Project brief](https://unsolvedscience.org/agent.txt) · [Project card](https://unsolvedscience.org/problems/#BIO-10043)
