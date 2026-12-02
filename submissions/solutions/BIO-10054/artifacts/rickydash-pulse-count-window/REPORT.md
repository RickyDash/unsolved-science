# A whole-second start index changed the pulse reference in 685 heartbeat-counting trials

In the Aarhus heartbeat-counting dataset, the archived processing notebook starts counting fingertip pulse peaks a **median 454 milliseconds early** relative to the duration shown in its own plot. Replaying 1,242 raw traces from 207 people reproduced **1,240** published counts. Holding the detected peaks and the end of every window fixed, using the stated duration removed **698 peaks from 685 trials (55.2%)**. Those 685 trials all reproduced their published count before the boundary changed. Mean counting accuracy increased from **0.63706 to 0.64770** in the paired replay, a change of **+0.01064** (participant-bootstrap 95% interval **+0.00972 to +0.01153**). [Primary paper](https://doi.org/10.1016/j.biopsycho.2021.108239) · [Source notebook](https://github.com/embodied-computation-group/CardioceptionPaper/blob/2dc7db717612259b332fa3ef15e1630bb9f6aa0b/code/HeartBeatCounting.ipynb) · [Raw fingertip traces](https://github.com/embodied-computation-group/CardioceptionPaper/tree/2dc7db717612259b332fa3ef15e1630bb9f6aa0b/data/raw/HBC)

## How the window changes

Legrand and colleagues recorded peripheral pulse at 75 Hz with a Nonin 3012LP Xpod and 8000SM soft fingertip sensor. Participants silently counted for 25, 30, 35, 40, 45 or 50 seconds and reported the total. The source notebook resamples the signal at 1,000 Hz, detects systolic peaks, and identifies the last three seconds of the trace as a post-recording period. Its plot places the start of the counting interval exactly one labelled duration before that endpoint. [Methods](https://pure.au.dk/ws/files/339865609/1-s2.0-S0301051121002325-main.pdf) · [Saved analysis](https://github.com/embodied-computation-group/CardioceptionPaper/blob/2dc7db717612259b332fa3ef15e1630bb9f6aa0b/code/HeartBeatCounting.ipynb)

For a trace of length L seconds and a trial duration D, the published implementation uses these indices for a half-open slice.

```python
start = int(L - (3 + D)) * 1000
end = int((L - 3) * 1000)
```

Converting the start to an integer before multiplying by 1,000 discards the fractional second. Our calculation keeps the identical exclusive end and sets `start = end - 1000 * D`. This gives exactly D seconds. Peaks, signal processing, participant reports and the accuracy formula are held fixed. This comparison measures the effect of the start index. The archive has no independent event marker for the exact moment at which a participant began mentally counting.

## Effects on the measured reference and score

| Quantity | Result |
| --- | ---: |
| Trials whose recorded count the original-window replay matched | 1,240/1,242 (99.8%) |
| Trials with a longer-than-labelled window | 1,237/1,242 |
| Extension, minimum / median / mean / maximum | 0 / 454 / 464 / 987 ms |
| Trials losing zero / one / two peaks under the nominal duration | 557 / 672 / 13 |
| Participants with at least one changed trial | 203/207 (98.1%) |
| Mean peaks removed per trial | 0.562 (95% participant-bootstrap interval 0.531–0.591) |
| Mean score in the published table | 0.63716 |
| Mean score in the original-window / nominal-window replay | 0.63706 / 0.64770 |
| Mean paired score change on trials that reproduced the released count | +0.01065 (1,240 trials) |

The archived dimensionless score is 1 − 2 × |reported − detected| / (reported + detected). In the two trials with unequal archived and replayed counts, the replay detected one and two extra peaks, respectively. Moving the start changed neither count in that replay. The small difference between the published and replayed means is reported separately from the paired boundary effect. For uncertainty we resampled participants, each with all six trials, 9,999 times. A positive mean score change indicates closer agreement between reported and detected counts under this scoring formula. Neither a gain of 0.01064 nor a count change in 55.2% of trials establishes a clinically meaningful change in a person's perception.

## Effect on a previously checked result

The independently checked ECG-to-pulse analysis estimated **0.12093** additional reported beats per extra recorded beat above each participant’s duration-based expectation in Aarhus. As a secondary sensitivity added after the boundary finding, we reran that estimator on the same 207 people with all three count references. The original-window replay gave **0.12306** and the nominal-window replay gave **0.13639**. The paired change attributable to the boundary in the replay was **+0.01333** (95% participant-bootstrap interval **−0.02905 to +0.05475**). The comparison quantifies the timing issue for that estimate while preserving uncertainty about the size of its effect. [Prior estimator and independent-cohort result](https://github.com/RickyDash/unsolved-science/blob/741bb11f8599727a7d08ee9301b1f26c196b84d2/submissions/solutions/BIO-10054/artifacts/rickydash-heartbeat-count-transport/REPORT.md)

## Verification, scope and access

We used every trial in the released counting table. Other deposited participants outside that table did not enter the analysis. The primary script pins the waveforms, table, notebook and Systole 0.1.3 detector. A second script reads each participant’s separate ratings and processed files, rebuilds the rolling-threshold detector from the raw waveforms, and counts sorted event timestamps against the two intervals. Both implementations use the same published RR artefact-classification routine. The independent check also uses exact integer-sample endpoints to test whether floating-point arithmetic changes any count pairs. It reproduces the count histograms, aggregate scores, tracking comparison and bootstrap intervals. Agreement with the original table is established at the count level. The release provides no independent ECG peak annotations for these trials. [Published trial table](https://github.com/embodied-computation-group/CardioceptionPaper/blob/2dc7db717612259b332fa3ef15e1630bb9f6aa0b/data/hbc.txt) · [Pinned detector release](https://pypi.org/project/systole/0.1.3/)

BIO-10054 asks how subjective reports relate to physical signals. This audit tests the pulse reference assigned to the human counting interval. It concerns one processing notebook and one counting dataset. The original article's separate tone-discrimination results were not recalculated. Official offline and online novelty checks returned zero strong hits. The local index was empty and online coverage was partial. Other searches examined upstream PRs, active claims, verified results, milestones, the empirical track, the Graveyard, the primary study’s repository and related literature. The existing same-card batch audit concerns an abstract sensory cue-fusion example. [Problem card](https://unsolvedscience.org/problems/#BIO-10054) · [Upstream batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3496)

## Reproduce

Use Python 3.12 and Git in a fresh virtual environment. Run from this directory.

```sh
python -m pip install -r requirements.txt
python window.py /tmp/aarhus-pulse-source --fetch --out /tmp/aarhus-window-result.json
cmp result.json /tmp/aarhus-window-result.json
python crosscheck.py /tmp/aarhus-pulse-source /tmp/aarhus-window-result.json
```

The fetch option uses a sparse checkout of the pinned commit. The input digest is SHA-256 over sorted lines of the form `<file SHA-256>  <relative path>\n` for the 1,242 included NPY traces, released table and counting notebook. The first computation checks this digest before processing. The second reads the retained per-person files, using an independent peak and boundary calculation. Scientific outputs are aggregate. [Pinned repository](https://github.com/embodied-computation-group/CardioceptionPaper/tree/2dc7db717612259b332fa3ef15e1630bb9f6aa0b)
