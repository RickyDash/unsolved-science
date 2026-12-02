# Can a high beat-detection score certify five-minute heart-rate variability?

Bläsing and colleagues measured 13 healthy adults with a Polar RS800 Multi chest strap and four simultaneous ECG systems. They reported that Polar had its best beat detectability during uphill walking. This audit asks whether near-perfect beat detection in an individual task is enough to recover RMSSD, the root mean square of successive differences between beat intervals. The paper reported classification of beats and intervals and cautioned about HRV. The endpoint here is the numerical error of its native, unedited interval export in each participant and task. [Study and Table 4](https://doi.org/10.1371/journal.pone.0274994) · [Public data, v1.0.2](https://doi.org/10.13026/wce5-fj54)

## Findings

Across 52 five-minute participant–tasks (13 people × 4 tasks), each Polar mean rate was within 0.61 bpm of the ECG mean. Median absolute RMSSD error was 0.59 ms. Five windows in four people differed by over 10 ms, including two windows in two people with beat-detection F1 of at least 0.99. Median absolute error among the 44 high-F1 windows was 0.46 ms. Here are the two high-F1 cases over 10 ms.

| Public record and task | F1 | Reference RMSSD, ms | Polar native RMSSD, ms |
| --- | ---: | ---: | ---: |
| x005, level walking | 0.99279 | 18.36 | 42.31 |
| x010, uphill walking | 0.99864 | 15.28 | 3.57 |

| Five-minute task | Reference beats | Table 4 Polar FP / FN | Release recount FP / FN | Windows over 10 ms RMSSD error |
| --- | ---: | ---: | ---: | ---: |
| Standing | 5,623 | 14 / 17 | 17 / 20 | 0 / 13 |
| Level walking | 6,235 | 40 / 34 | 53 / 47 | 2 / 13 |
| Standing 2-back | 6,106 | 201 / 203 | 221 / 223 | 2 / 13 |
| Uphill walking | 9,222 | 1 / 1 | 6 / 6 | 1 / 13 |

All four reference-beat denominators reproduce exactly. The released indicator and stated 50 ms tolerance give different Polar false-positive and false-negative counts from the paper. Uphill walking still has the fewest errors. The published counts and the new RMSSD endpoint are reported separately. The discrepancy's cause is unresolved. A reviewer with the exact prepublication Polar event series and matching code could establish its source. [Study](https://doi.org/10.1371/journal.pone.0274994)

## Measurement and checks

Use the four author-designated onset markers in processed data at 256 Hz. The corrected level and uphill markers are `Manual/Walking` and `Manual/Running`. The latter refers to 1.2 m/s uphill treadmill walking at 15% grade in the protocol. Select beats in [start, start + 300 s), then take intervals with both endpoints in the window. Only the shared five-minute clock determines the ECG and strap windows. Classify the released aligned Polar indicator against the manual ECG annotations using maximum one-to-one matching within 50 ms. F1 equals twice the matched beat count divided by the sum of reference and device beat counts.

Locate the corresponding contiguous native Polar `.hrm` intervals by comparing the **two Polar representations**. For each candidate position, average absolute differences from the aligned intervals, clipping each difference at 50 ms. This search only locates the native excerpt. Every original interval in it, including outliers, enters the HRV calculation at its native resolution. The independent implementation uses ordinary squared deviations without clipping and selects the same 104 excerpts. Among the 52 primary windows the maximum mean clipped mapping discrepancy was 1.45 ms (rounded up). Native and synchronized Polar RMSSD differed by at most 1.05 ms. ECG RMSSD uses the expert-reviewed R-peak locations on the authors' 256 Hz grid. Mean HR is 60,000 divided by mean interval in milliseconds. The authors reviewed aligned ECG traces twice. Polar only exported RR intervals. [Data and preprocessing](https://physionet.org/content/simultaneous-measurements/1.0.2/) · [Beat annotation methods](https://doi.org/10.1371/journal.pone.0274994)

At descriptive absolute-error cutoffs of 5, 10 and 20 ms, 9, 5 and 3 of the 52 windows exceeded the cutoff. The corresponding counts among high-F1 windows were 3, 2 and 1. Repeating the analysis on the central four minutes left one high-F1 window over 10 ms, x005 level walking (28.20 ms). The x010 uphill example was sensitive to trimming. Rounding the 50 ms tolerance to the nearest sample (13 samples) also yields 44 five-minute windows with F1 of at least 0.99. The result file includes both matching conventions and each window's measurements.

## Limits

These 52 windows are repeated observations in 13 healthy volunteers. The comparison uses one older chest strap, fixed-order tasks, a manufacturer interval export and a reviewed multi-ECG reference on a shared, corrected clock. Reference sampling, ECG lead placement and the single ectopic beat reported by the authors can affect RMSSD, especially when physiological variability is small. All reference peaks were marked N in the release. No ectopy correction or interpolation was applied to either interval sequence. The 5, 10 and 20 ms thresholds illustrate magnitudes. They have no asserted clinical significance. This audit establishes counterexamples within these recordings. Clinical HRV, unsupervised daily-life performance and prevalence of such errors in new users require separate evidence.

## Reproduce

Use Python 3.12 with curl. From this directory run:

```sh
python -m pip install -r requirements.txt
python audit.py ./physio-inputs --fetch --out /tmp/polar-rmssd.json
python crosscheck.py ./physio-inputs /tmp/polar-rmssd.json
cmp result.json /tmp/polar-rmssd.json
```

The downloader verifies the pinned version's SHA-256 list and all 65 selected inputs (about 605 MB). An existing input directory can be used without the fetch option. The second implementation independently decodes the binary Polar column, locates native intervals by squared-error correlation, counts matches by sparse bipartite matching, and calculates HR and RMSSD with scalar arithmetic. Both use WFDB to read the reference and task annotations. The repository contains no raw participant recordings. Data credit goes to Vollmer, Bläsing, Reiser, Nisser and Buder under CC BY 4.0. [Version and license](https://doi.org/10.13026/wce5-fj54)
