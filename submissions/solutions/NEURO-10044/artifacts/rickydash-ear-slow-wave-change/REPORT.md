# Ear EEG and overnight frontal slow-wave power change within N2

The held-out study yielded 3 evaluable nights from 3 of 10 people. An ear-EEG calibration trained in a separate study had root mean squared error (RMSE) 0.515 log₂-ratio units for the measured overnight frontal change. Assigning everyone the training mean gave RMSE 0.456. The observed ear-model error was higher. The signed reduction was **-0.058** with a two-study, refitted participant bootstrap 95% interval of **-0.454 to +0.276**. The direct ear change had RMSE 0.328 on those same nights. Each participant’s evaluable nights shared one unit of weight. [Numerical results](result.json)

| Prespecified comparison | Calibration people / nights | Held-out people / nights | Mean-benchmark RMSE | Calibrated ear RMSE | Reduction (95% interval) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Primary F3−M2 | 8 / 10 | 3 / 3 | 0.456 | 0.515 | -0.058 (-0.454 to +0.276) |
| Alternating ranks, F3−M2 | 6 / 6 | 3 / 3 | 1.328 | 1.369 | -0.041 (-2.947 to +0.398) |
| F4−M1 on joint frontal support | 7 / 8 | 2 / 2 | 0.782 | 0.413 | +0.369 (-0.075 to +0.774) |


The fitted EESM19 slope was -0.124 with intercept -0.657. The fixed mean frontal change was -0.578. Without calibration, the ear-to-frontal RMSE was 0.328 and mean signed error (ear minus scalp) was +0.107. Participants' median late/early power ratios were 0.425 for the ear and 0.465 for F3−M2, after taking the geometric mean of each person's night ratios. The sign of the raw ear change agreed with the frontal reference on 100.0% of participant-weighted nights. Predicting a decline on every night gave 100.0% agreement.

On the same three-derivation support, the raw right- versus left-frontal RMSE was 0.261 across 2 held-out nights from 2 people.

The primary interval includes both lower and higher errors for the wearable model. The small number of held-out people and the loss of low-quality nights limit the comparison.

## Coverage

| Night or window count | EESM19 calibration | EESM23 evaluation |
| --- | ---: | ---: |
| PSG nights screened | 40 | 20 |
| Clock alignment exclusion | 0 | 5 |
| Too few agreed N2 samples | 0 | 0 |
| Incomplete public waveform | 1 | 1 |
| No stable ear lead on one or both sides | 5 | 0 |
| Too few simultaneous, usable ear and F3−M2 windows | 24 | 11 |
| Usable primary nights | 10 | 3 |
| People with an evaluable primary night | 8 | 3 |
| People with two evaluable primary nights | 2 | 0 |
| N2 windows on nights passing clock checks | 640 | 240 |
| Planned windows intersecting documented ear failures | 0 | 11 |
| Planned windows on readable recordings | 624 | 224 |
| Paired windows contributing to accepted nights, early / late | 54 / 60 | 18 / 21 |


One calibration FDT object contains 909,459,242 bytes for a header requiring 1,451,505,000. One evaluation PSG object ends at 72,836,892 bytes within a matrix whose data extend through byte 439,671,696 (exclusive). In each case the file ends before every selected late window. No replacement night was used. Counts of paired windows above use only accepted nights.

In the evaluation study, one night had unmatched or insufficient ordered triggers and four exceeded the five-second discrepancy rule. A supplementary check withheld each interior trigger and interpolated between its neighbors. Across 38 landmarks on 19 matched nights, the median night-specific maximum absolute error was 0.32 seconds. The largest was 22.68 seconds, and 3 nights exceeded the nine-second edge margin. Among the 15 nights accepted by the original clock gate, the corresponding median was 0.31 seconds and the largest of 30 errors was 1.81 seconds. Selection used the full marker sequence. Timing between observed triggers remains unmeasured. [Timing calculation](timing.py) · [Supplementary plan](timing-plan.txt)

## What was measured

Two Aarhus home sleep studies recorded electrical activity in both ears and over the scalp. The reference was the overnight change in frontal EEG slow-wave power during the same technician-scored N2 sleep stage. Scalp slow-wave activity is used in research on sleep homeostasis. The original data descriptor evaluated automatic sleep-stage classification using Cohen’s kappa. This analysis asks whether the ear measurement distinguishes the size and direction of the frontal power change on different nights. [Data descriptor](https://doi.org/10.1038/s41597-025-04579-8) · [Sleep homeostasis](https://doi.org/10.1177/074873099129000894)

EESM19 used individualized dry earpieces and a shared amplifier for the ear and scalp electrodes. EESM23 used generic dry earpieces and separate recorders. The calibration used EESM19 and was frozen for the EESM23 evaluation. Both releases contain technician-scored partial polysomnography (PSG). Participants were healthy adults recruited mainly among university students. We used the first two scheduled PSG sessions in both cohorts. [EESM19 original study](https://doi.org/10.1038/s41598-019-53115-3) · [EESM23 original study](https://doi.org/10.3389/fnins.2023.987578) · [EESM19 data v1.0.2](https://doi.org/10.18112/openneuro.ds005185.v1.0.2) · [EESM23 data v1.0.0](https://doi.org/10.18112/openneuro.ds005178.v1.0.0)

## Timing and signal processing

The first and last PSG epochs scored as sleep set the boundaries of each night. Within the first and final clock thirds, the central 12 seconds of each 30-second N2 epoch were eligible if the whole window fell inside the third. In EESM19 both technicians had to score those 12 seconds as N2. EESM23 has one scoring. For each third, the analysis took the chronological midpoints of eight equal-rank bins before reading waveforms. A failed sample kept its place. This is a retrospective plan written after metadata inspection and before examining the selected signals. [Measurement plan](plan.txt)

The separate EESM23 clock records had to have at least three matching, ordered trigger events. Their shared scoring-start marker had to be within one second of PSG scoring onset on both clocks. A relative discrepancy exceeding five seconds at any paired trigger excluded the night. Sample windows had to lie between the first and last markers. We mapped window midpoints by linear interpolation between markers and removed windows intersecting a recorded ear failure. A trigger discrepancy can include human button timing and recorder effects. It does not estimate clock drift alone. [Dataset documentation](https://github.com/OpenNeuroDatasets/ds005178/blob/a57deb78cf1294497db88d73aaed06813850f236/README)

For each night, we took the mean of usable B/T ear electrodes on each side and subtracted the right-side voltage from the left. Each selected electrode needed finite, non-flat data in at least six of eight samples in both thirds. Its inclusion was fixed across the night. Frontal references were F3−M2 and, secondarily, F4−M1. We used the authors’ released EEGLAB signals. In EESM19 those signals mask the electrodes the authors identified as having shielding failures. All four relevant scalp electrode names and all candidate ear electrode names were checked against both BIDS and the signal header. [EEGLAB range reader](waveio.py) · [EESM19 source notes](https://github.com/OpenNeuroDatasets/ds005185/blob/0857858f7a2ba1582930f23eca3ec56f90a96da9/README)

Each bipolar trace needed finite voltage and a linearly detrended peak-to-peak amplitude of 0.2–250 µV. In each 12-second trace we averaged five four-second, linearly detrended Hann-windowed power spectra with 50% overlap. We summed the one-sided densities from 0.5 through 4 Hz inclusive and multiplied by the 0.25 Hz frequency spacing. Each third required at least five paired samples to estimate the median power. The night-level measurement was log₂(late median / early median). A value of −1 means power halved and +1 means it doubled. [Scoring and power calculation](epochs.py)

Each person had total weight one, divided equally among that person’s evaluable nights. The primary comparator assigned the EESM19 mean frontal change to every EESM23 night. The ear model used the EESM19 intercept and slope. The signed reduction is the comparator RMSE minus the ear-model RMSE. Intervals use 10,000 draws of whole people independently in each cohort, refitting both models on each training draw before evaluating the held-out draw. Direction agreement uses the same weights. The sensitivity analysis used alternating selected ranks with at least three pairs per third. The second frontal comparison required joint support for all three derivations. [Analysis](analysis.py)

The EESM19 training coefficients and feature digest were saved and independently checked before computing the held-out accuracy statistic. The training-only command in the analysis script reproduces those coefficients using the calibration cohort alone. [Frozen training fits](calibration.json)

## Interpretation and limits

Scalp reference is available at the same physical times as the wearable measurement. Coverage describes this particular amplitude rule, fixed-lead requirement, clock check and sampling schedule. Excluded recordings may support other endpoints or preprocessing pipelines. Motion, muscle activity, contact changes and reference placement can affect both signals. The B/T ear leads capture a different electrical field from a frontal scalp derivation. Sparse samples may miss spindle, slow-wave and artifact bursts within N2. The alternate-rank calculation measures sensitivity to that choice in the same screened cohort.

The endpoint requires PSG to identify N2 and the first and last scored sleep epochs. The estimates apply to selected windows of ordinary nights in these two studies. Additional recordings at another site, sleep deprivation or recovery protocols, and comparison with dense artifact-reviewed all-night spectra would address different validation questions. This measurement does not establish the biological function of sleep, a treatment effect, or performance in clinical sleep disorders.

## Earlier work and card status

The open card asks about the biological function of sleep and calls for reproducible screening followed by laboratory confirmation or expert review. This submission addresses one measurement used in that research. The earlier card audit concerns the benchmark specification. A published single-case study compared sleep features from ear and scalp EEG. The original EESM studies and the 2025 descriptor evaluated staging, and a 2026 study assessed staging and wakefulness with another device. The distinct test here holds out EESM23 and compares individual N2 log-power changes with a frozen training-mean benchmark. [Card](https://unsolvedscience.org/problems/#NEURO-10044) · [Earlier card audit](https://github.com/Okidoki9903/unsolved-science/pull/133) · [Single-case study](https://doi.org/10.1016/j.slsci.2016.05.006) · [2026 study](https://doi.org/10.1186/s42234-026-00207-x)

Before analysis we reviewed the upstream all-state PR searches, the site’s claims, verified results, empirical track, milestones and Graveyard, the two released datasets, primary studies and citing work. Existing fork results on wrist sleep-stage coverage and headband wake-time change use different measures. The pre-analysis offline and online reports each returned zero strong hits. The offline index contained zero entries. The final online query returned 0 strong hits and recorded service errors for arxiv, semantic scholar, grokipedia. Absence of a hit gives limited evidence about novelty. The advisory lease request returned HTTP 403 during label creation. The release command confirmed that RickyDash owned no open lease.

## Reproduce

In this artifact directory, install the versions in `requirements.txt` under Python 3.12 and run these commands. Use an empty cache directory for a fresh download.

```sh
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python analysis.py --cache /tmp/ear-n2 --output replay.json
python verify.py --cache /tmp/ear-n2 --result replay.json --output checked.json
cmp result.json replay.json
cmp independent.json checked.json
```

The public replay verifies the SHA-256 digests of 187 metadata files and 1,262 selected signal/header ranges totaling 422,134,208 bytes across 109 recording objects. Whole-object identifiers come from the tagged OpenNeuro releases. The public replay requests the listed ranges. During recovery from HTTP 503 responses, some nearby windows were downloaded together. Only the prespecified slices entered the analysis. The complete checksum-pinned replay reproduced the same aggregate JSON byte for byte. A separate HTTPS acquisition also matched all 203 catalogued metadata files and 147 of the 1,262 required recording ranges (43,678,720 bytes across 54 objects) at the time of packaging. Intermittent HTTP 503 responses limited this second transfer. The independent implementation shares the range reader, checks one header of each recording layout with SciPy, reconstructs N2 windows and clocks, uses an explicit detrended FFT, and fits weighted least squares directly to resampled observations. It matched the six-decimal per-night feature digest and checked 30,000 regression bootstrap replicates across 3 estimable comparisons to absolute tolerance 10⁻⁸. [Independent check](independent.json) · [Source inventory](catalog.json) · [Version and digest manifest](repro.json)
