# Can one optical pulse count as two ECG beats in PPG-DaLiA?

The published PPG-beats scorer credits each ECG beat that has an optical detection within 150 ms. Its numerator can count a detection more than once. On the released PPG-DaLiA annotations, one-to-one matching gives exactly the same count for every possible detector in 108 of 117 activity recordings. In the remaining nine, the exact maximum over all possible detection times is 39 extra hits in total. A simple detector run on the real wrist signal produced eight extra hits with zero offset and seven at a fixed 250 ms offset. [Benchmark paper, section 2.5 and Figure 3](https://doi.org/10.1088/1361-6579/ac826d) · [Published v1.0.0 scorer, lines 704–720](https://github.com/peterhcharlton/ppg-beats/blob/547efe7b35259b41a7320d1563e55874d5902768/source/assess_beat_detectors.m#L704-L720)

## Data and matching rule

We used all eight activity files in version 1.0 of the benchmark authors' MATLAB-format release of PPG-DaLiA. These contain wrist PPG at 64 Hz and chest ECG with R-peak annotations at 700 Hz. The original study describes ECG-based reference labeling. The benchmark uses supplied R peaks when available and applies `unique` before scoring. We retained all remaining annotations, including closely spaced ones, within each subject/activity recording. Two exact duplicates were removed. The 117 recordings come from a cohort of 15 people. The number of available activities differs by person. [Original dataset](https://doi.org/10.24432/C53890) · [Original study](https://doi.org/10.3390/s19143079) · [Benchmark authors' versioned inputs](https://doi.org/10.5281/zenodo.12793711)

Let H be the number of ECG reference beats with at least one wrist detection strictly inside their ±150 ms windows. The published implementation uses H for the numerator of both sensitivity and positive predictive value. Let M be the maximum number of distinct ECG–PPG pairs within the same tolerance. For fixed eligible streams and alignment, the two F1 scores differ by 200 × (H − M) / (number of ECG beats + number of PPG detections) percentage points whenever the scores are defined.

## Sharp bound from the measured ECG

Sort the centers of the N ECG windows. Start a group at the earliest remaining center. Include successive centers while their separation from the first is strictly less than 300 ms, then repeat. Write K for the number of groups.

The first windows of the K groups are disjoint. Every covered first window therefore has a distinct matching detection. This gives H − M ≤ N − K, since only N − K reference beats lie outside those first positions. Equality is attainable in continuous time. Place one detection halfway between the first and last center of each group. It lies inside every window in its group, so H = N. There are just K detections, and the disjoint first windows each receive one, giving M = K. This construction proves the bound. Its detections are mathematical witnesses.

A constant ECG–PPG offset preserves all distances between ECG annotations. Dropping reference windows cannot increase this absolute bound, since deleting one window can reduce the maximum number of disjoint windows by at most one. A stricter detection grid, refractory period or subset of wearable detections can further limit attainable overcount. The proof uses the strict inequality in the v1.0.0 source. The code also checks inclusive endpoints and performs its comparisons in integer sample units.

| Activity | Recordings | Unique ECG beats | Recordings permitting reuse | Maximum extra hits | Extra hits on real wrist signal, zero offset |
| --- | ---: | ---: | ---: | ---: | ---: |
| Car driving | 15 | 19,227 | 1 | 1 | 0 |
| Cycling | 15 | 14,287 | 2 | 3 | 2 |
| Lunch break | 14 | 37,564 | 0 | 0 | 0 |
| Sitting | 15 | 9,263 | 0 | 0 | 0 |
| Stair climbing | 15 | 12,823 | 2 | 13 | 4 |
| Table soccer | 15 | 6,940 | 1 | 1 | 0 |
| Walking | 14 | 15,458 | 3 | 21 | 2 |
| Working | 14 | 21,545 | 0 | 0 | 0 |
| **Total** | **117** | **137,107** | **9** | **39** | **8** |

There are 45 consecutive gaps shorter than 300 ms. Some form chains, so counting gaps alone overstates the maximum of 39. Two more walking gaps are exactly 300 ms. Counting endpoints as eligible raises the maximum to 41. The full-reference pooled F1 difference is at most 200 × 39 / 137,107, or 0.0569 percentage points, even without counting any detections in the denominator. This particular bound applies to a pooled score retaining all listed reference beats. With exclusions, use the actual denominator. The largest full-reference single-record bound is 3.86 points, in walking.

## Wrist-signal check and interpretation

To see whether reuse can occur on real sensor data, we applied a fixed third-order 0.5–5 Hz Butterworth bandpass forward and backward to each wrist recording and used local peaks at least 20 PPG samples apart. The 148,481 peaks were generated without ECG input. We compared the two matching rules on identical peaks with offsets of zero and +250 ms applied to the reference. Their pooled F1 differences were 0.00560 and 0.00490 percentage points. This simple retrospective detector illustrates the scoring issue. No parameter was fitted to the annotations. A separate sparse bipartite matcher verifies both counts and attains the sharp bound on constructed detections for each real record.

The benchmark reports median F1 by person and activity and optimizes a lag per recording and detector. Its 93–96% sitting result for eight detectors is immune to this particular ambiguity on these sitting annotations, even with a common lag or eligibility exclusions. With streams, masks and alignment held fixed, one-to-one matching can only lower or preserve exercise F1. Reuse therefore cannot explain why the study found lower scores during exercise than sitting. Exact changes to the published exercise medians or rankings require the original detector outputs, alignment and exclusion masks. The pooled full-record bound cannot be applied directly to those medians. The data do not determine whether a close pair reflects physiology or annotation error. The conclusions apply to this dataset and the specified scorer.

## Reproduction

Run from this directory with Python 3.12. The script downloads the eight public MAT files (about 385 MB) on request, verifies each SHA-256, and returns aggregate counts. Existing verified files can be reused.

```sh
python -m pip install -r requirements.txt
python audit.py /tmp/ppg-dalia --download > /tmp/ppg-matching.json
cmp result.json /tmp/ppg-matching.json
python crosscheck.py /tmp/ppg-dalia result.json
```

The complete input list, hashes and source version are in `repro.json`. This bounded verification addresses interpretation of human wearable signals under PHYS-20554. [Catalog source](https://doi.org/10.3389/felec.2021.668619)
