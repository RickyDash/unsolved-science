# ECG phase scheduling on independently measured heartbeats

The ECG-based phase adjustment task (PAT-ECG) schedules a tone using the mean of the preceding three beat intervals. In the independent Fantasia recordings, its archived timing rule placed a modeled half-cycle tone **more than 30 ms from the measured midpoint in 27.1% of cycles** for the average younger participant (participant-bootstrap 95% interval **20.4%–34.0%**). The corresponding figure was **5.6%** among older participants (2.9%–9.0%). Mean participant median signed errors at the midpoint were only **+0.75 ms** and **−0.25 ms**, respectively. The signed and absolute results describe different properties of the same commands. [PAT-ECG study](https://doi.org/10.1111/psyp.70415) · [Fantasia 1.0.0 ECG recordings and annotations](https://doi.org/10.13026/C2RG61)

## Protocol and measured reference

The PAT-ECG authors reported a median difference below 5 ms between anticipated and observed heart periods at trial endpoints. We tested how accurately a fixed encoder position would target the next beat cycle in an independent resting cohort. In Fantasia, 20 younger adults aged 21–34 and 20 older adults aged 68–85 rested supine while watching a film. Investigators visually checked the detected ECG beats. The younger group was the primary group because its age range more closely matches the original task demonstration. Fantasia supplied the ECG reference. Tone onsets were calculated from the published firmware. [Original methods and Figure 3](https://pmc.ncbi.nlm.nih.gov/articles/PMC13627759/) · [Reference cohort](https://physionet.org/content/fantasia/1.0.0/)

We used five consecutive normal beat markers per window. The first three intervals supplied the forecast, and the fourth provided the measured reference. For each of the task’s nonzero starting angles (90°, 180°, 270°), the target was that fraction of the measured fourth interval. We reproduced the integer millisecond arithmetic, the cap at the preceding interval, and the early termination of the wait when a new R wave arrives. A fixed position on the dial lets the timing rule be tested independently of participants’ adjustments. We reset after an uncertain or non-normal beat. All 40 recordings contributed. We used each record’s own clock: 39 had 250 Hz and one had 333 Hz in both the signal and annotation metadata. [Archived timing implementation](https://github.com/Shaunmac68/PAT-ECG/blob/acaf1c89f0ca523059dbcceaa28089ee5df1ba68/Exteroceptive_Training_v2.1_Commented/Exteroceptive_Training_v2.1_Commented.ino) · [Versioned data checksums](https://physionet.org/files/fantasia/1.0.0/SHA256SUMS.txt)

## Absolute timing and the comparator

| Measure | Younger, 20 people | Older, 20 people |
| --- | ---: | ---: |
| Eligible normal-beat windows | 145,114 | 131,615 |
| Midpoint median absolute error, averaged across people | 19.18 ms (95% interval 15.90–22.80) | 8.35 ms (6.75–10.15) |
| Midpoint 90th percentile absolute error, averaged across people | 50.53 ms | 22.40 ms |
| Cycles missing 90° by more than 30 ms, average fraction | 7.4% | 0.9% |
| Cycles missing 180° by more than 30 ms, average fraction | 27.1% | 5.6% |
| Cycles missing 270° by more than 30 ms, average fraction | 42.0% | 13.3% |

Using the last completed interval as the midpoint predictor yielded miss rates of 24.3% in younger and 3.9% in older adults. The three-beat minus last-beat difference was **+2.83 percentage points** in younger adults (paired 95% interval −0.09 to +5.42) and **+1.70 points** in older adults (+0.86 to +2.65). Both rules had the same caps. The three-beat full-period forecast had a mean participant median signed error of +1.80 ms and −0.30 ms, respectively. At the midpoint, the early-arriving R-wave cap operated in 2 younger-group cycles and 20 older-group cycles. [Source algorithm](https://doi.org/10.5281/zenodo.17063595)

The main estimates weight people equally and resample people within age strata (9,999 draws). The raw counts exceeding 30 ms were 37,744/145,114 for younger adults and 6,394/131,615 for older adults. Requiring all four intervals to be 400–1,500 ms gave mean participant miss rates of 27.0% and 4.9%. Thresholds of 26 ms and 34 ms gave 32.4% and 22.8% in younger adults, and 7.7% and 4.1% in older adults.

## Which tone duration is the benchmark?

The 30-ms benchmark was chosen from the article before inspecting the cohort outcomes. Footnote 2 says the demonstration used **200 ms** and describes a release duration of **30 ms**. The archived v2.1.0 sketch’s timer callback runs for **200 ms** under its stated interrupt interval. A later public sketch runs for **20 ms**. We compiled and exercised both callbacks to confirm their nominal durations. Using 20 ms as the midpoint-error benchmark gives **42.0%** and **13.3%** in the two age groups. Using 200 ms gives **0.18%** and **0.07%**. Each calculation uses the same v2.1.0 onset scheduler. [Article footnote 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC13627759/) · [Archived release](https://doi.org/10.5281/zenodo.17063595) · [Later public sketch](https://github.com/Shaunmac68/PAT-ECG/blob/c28c52b2ba27022d695acc8bcdae655caf38e0c7/Exteroceptive_Training_ALL_2026/Exteroceptive_Training_ALL_2026.ino)

## Interpretation and scope

The reference is a fraction of the future ECG interval. A participant’s preferred perceptual phase can differ from that fraction. Fantasia has no PAT judgments, measured audio output or hardware timing loopback. The replay assumes prompt detection of the annotated beat and omits electronic and acoustic latency. It evaluates eligible normal cycles during passive rest, across two small age strata. The 30-ms benchmark comes from a task parameter, with no independently validated threshold for perceptual importance. The original experiment’s participant classifications and trial-end median are separate outcomes.

The primary paper, archived software, live project issues, exact method/data literature searches, upstream PRs and claims, verified results, empirical track, milestones and the Graveyard yielded no matching external replay. The same-card upstream audit concerns an abstract cue-fusion problem. The earlier fork’s optical counting-window check uses a different instrument, cohort and endpoint. Both official prior-art checks returned zero strong hits. The local index was empty and four online services returned errors. [Open problem](https://unsolvedscience.org/problems/#BIO-10054) · [Existing batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3496)

## Reproduce

Use Python 3.12. The independent check requires a C++11 compiler available as `c++`. Run from this directory in a fresh environment.

```sh
python -m pip install -r requirements.txt
python schedule.py /tmp/fantasia-pat-source --fetch --out /tmp/fantasia-pat.json
cmp result.json /tmp/fantasia-pat.json
python crosscheck.py /tmp/fantasia-pat-source /tmp/fantasia-pat.json
```

The primary script verifies the PhysioNet release manifest, all 40 headers and 40 annotation files, the article and both sketches. The independent check decodes the MIT binary annotations, compiles the timing arithmetic directly from the pinned Arduino source and checks every one of the 830,187 modeled onset commands using aggregate digests. It also reproduces all cohort summaries, the six participant-bootstrap intervals and both tone callbacks. Statistical output contains cohort aggregates. [Dataset version](https://physionet.org/content/fantasia/1.0.0/) · [Task release](https://doi.org/10.5281/zenodo.17063595)
