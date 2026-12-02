# What changes when an eyelid-based vigilance score uses the paper’s reaction-time window?

Massoz and colleagues reported that their 60-second eyelid model detected 74.19% of slow-response windows. The released model reproduces that result exactly, with 115 of 155 windows detected. Extending the upper edge of the response window from three seconds in the code to five seconds as described in the paper gives **116 of 154, or 75.32%**. The difference was **+1.13 percentage points** with a paired participant-bootstrap 95% interval of **−0.20 to +4.44**. Both definitions had positive windows in the same nine of 29 participants. [Primary article, sections 3.2, 6.3 and 7](https://doi.org/10.3390/s18092801) · [Released neural evaluation code](https://github.com/QMassoz/mts-drowsiness/blob/1b17171090311f7171d0ac37f9e9081700fb1d07/datasets/eld2multid/dataset-build.lua#L164-L189)

## What was measured

Young, healthy volunteers performed ten-minute psychomotor vigilance tests during acute sleep deprivation. A Kinect camera recorded facial images at 30 Hz. The released eye traces are the model’s numerical estimates of left and right eyelid separation from those images. A separate log contains the visual stimulus onset and the participant’s button response. The cohort released by the authors contains 88 sessions from 32 people. The original protocol required a first-morning test to calibrate each participant’s response times, leaving 82 sessions in 29 people. These sessions contain 7,709 responses. After the first minute of each session, there were 6,975 stimuli with a full minute of preceding eyelid input. We used only these numerical measurements. [Study design, section 3](https://orbi.uliege.be/handle/2268/227258) · [Original data and models](https://github.com/QMassoz/mts-drowsiness/tree/1b17171090311f7171d0ac37f9e9081700fb1d07)

The released code calibrates reciprocal response time against the participant’s first-morning mean and the equally weighted mean of all 29 participants’ morning means. Each of the 7,709 adjusted responses was positive. At each eligible stimulus the code floors its time to a video frame. For the 60-second score it starts with the first stimulus whose onset or adjusted response end reaches the left edge and includes subsequent stimuli up to the upper edge. It takes the harmonic mean of their adjusted response times. Values at or below 400 ms count as alert, those at or above 500 ms count as drowsy, and values between the thresholds are set aside for the binary scores. The 5-second model output uses the current stimulus’s individual response. [Target construction](https://github.com/QMassoz/mts-drowsiness/blob/1b17171090311f7171d0ac37f9e9081700fb1d07/datasets/eld2multid/dataset-build.lua#L146-L192) · [Class thresholds](https://github.com/QMassoz/mts-drowsiness/blob/1b17171090311f7171d0ac37f9e9081700fb1d07/datasets/eld2multid/dataset-load.lua#L50-L63)

## Paired result

Section 3.2 describes an upper edge of +5 seconds for all three longer windows. The neural code uses 0.05 minutes, which is +3 seconds. We changed only this upper edge for the primary comparison. The same 29 fold models received the same pre-stimulus inputs, with each participant held out from model fitting. All 12 published Table 4 percentages and all eight published class denominators reproduce using the released code’s window. In section 6.3 the prose gives 89.29% for the 15-second specificity and 70.69% for the 5-second accuracy. Both the table and the fixed model give 86.29% and 70.68%, respectively. [Article, Table 4](https://doi.org/10.3390/s18092801)

| Output | Detected / drowsy at +3 s | Detected / drowsy at +5 s | Sensitivity change in points (95% interval) | Anchors changing among the three classes |
|---|---:|---:|---:|---:|
| 5 s | 375 / 639 | 375 / 639 | 0.00 (0.00 to 0.00) | 0 |
| 15 s | 227 / 316 | 231 / 318 | +0.81 (−1.34 to +2.46) | 199 |
| 30 s | 175 / 231 | 179 / 236 | +0.09 (−2.82 to +3.03) | 128 |
| **60 s** | **115 / 155** | **116 / 154** | **+1.13 (−0.20 to +4.44)** | **75** |

At 60 seconds, 5,500 of 6,975 stimuli had a pure class under the code window and 5,479 under the paper window. Specificity changed from 5,067/5,345 (94.80%) to 5,047/5,325 (94.78%). Accuracy on the included stimuli changed from 94.22% to 94.23%, and balanced accuracy from 84.50% to 85.05%. The full transition table shows how opposite changes can nearly cancel in the totals.

| Old class at +3 s | Alert at +5 s | Intermediate at +5 s | Drowsy at +5 s |
|---|---:|---:|---:|
| Alert | 5,305 | 40 | 0 |
| Intermediate | 20 | 1,448 | 7 |
| Drowsy | 0 | 8 | 147 |

For a fixed predictor, rescoring sensitivity reduces to its decisions on the drowsy examples that enter or leave. All seven entrants were flagged and six of the eight leavers were flagged. The new fraction is therefore (115 − 6 + 7) / (155 − 8 + 7). The primary interval resampled all 29 people with replacement, keeping each person’s visits, stimuli, predictions and both sets of labels together. All 10,000 draws had positive denominators. The interval is conditional on the fitted models and target calibration. [Aggregate results and transitions](result.json)

## Other choices in the reference

Using the **recorded button time** at the left edge, instead of treating the adjusted response time as an elapsed duration, gave 74.21% versus 75.16% sensitivity at +3 and +5 seconds (difference +0.95 points). Using stimulus onsets only and exact stimulus anchors gave 73.72% versus 74.84% (difference +1.12). With the paper’s +5-second end fixed, simply replacing the floored frame with the exact stimulus time changed seven 60-second classes. [All endpoint variants](result.json)

The paper also compares the neural network with a separate ocular-feature support vector machine and describes their ground truth as shared. The companion MATLAB code uses exact stimulus times, onset-only half-open windows, double-precision calibration and strict thresholds below 400.37 ms or above 500 ms. We evaluated that reference on the common stimulus list with the neural decisions held fixed. Both pipelines produce exactly 5,345 alert, 1,475 intermediate and 155 drowsy labels at 60 seconds. **They disagree on 102 of the 6,975 stimuli.** Forty-one alert stimuli move into the intermediate group and 41 move back. Ten drowsy stimuli move to intermediate and ten enter the drowsy group. With the neural predictions held fixed, the literal companion reference gives 116/155 sensitivity (74.84%). This label-only comparison precedes any companion feature exclusions. Comparing model performance requires evaluating both predictors on a common reference and common eligible stimuli. [Companion entry point](https://github.com/QMassoz/mts-drowsiness-proxy/blob/825e4ad514c10b1c98a2a805a067db601f2f716e/main.m#L83-L103) · [Window rule](https://github.com/QMassoz/mts-drowsiness-proxy/blob/825e4ad514c10b1c98a2a805a067db601f2f716e/getWindowMatrix.m) · [Independent comparisons](verification.json)

## Scope and prior work

NEURO-10001 asks about the neural basis of alertness and related states. This result checks a behavioral reference used to measure alertness in one laboratory protocol. Repeated stimuli overlap, only nine participants contribute to 60-second sensitivity, and the common normalization uses first-morning behavior from everyone, including the held-out participant. The published weights were originally trained against the code’s target. The data can establish agreement with measured responses. External cohorts, neural mechanism and on-road safety outcomes require different evidence.

The original article establishes the model and validation scheme. The author’s thesis also studies subsequent reaction times and different timescales. The additional test here isolates the response-window discrepancy in the released model and counts how many signals change reference class at identical stimuli. We searched the upstream project’s PRs across states, claims, verified results, empirical track, milestones and Graveyard for the card, author, article and releases. The project’s offline index had no entries. Its online checker returned no strong matches, with timeouts or HTTP errors for arXiv, OpenAlex, Semantic Scholar and Grokipedia. A separate primary-source and citation search found the paper, thesis and companion implementation. [Primary article](https://doi.org/10.3390/s18092801) · [Massoz doctoral thesis](https://orbi.uliege.be/handle/2268/233355) · [Study release](https://orbi.uliege.be/handle/2268/227258)

## Reproduce

Run in this artifact directory on 64-bit Linux with Python 3.12. The first script checks the primary archive hash before decoding the Torch7 checkpoint, reconstructs the 23-person training mean for each held-out fold and evaluates all four model outputs. The second reads the separately released CSV signals, reconstructs calendar-relative button times, and performs its own convolutions with NumPy matrix multiplication and separate reference and bootstrap implementations. The two scripts share the archive integrity check and the checkpoint decoder. Both use the authors’ original weights. The paper and its source repositories contain no separate cohort for this check.

```sh
python -m venv /tmp/eyelid-venv
. /tmp/eyelid-venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu
python -m pip install -r requirements.txt
python analyze.py /tmp/eyelid-data --fetch --out /tmp/eyelid-result.json
python verify.py /tmp/eyelid-data --fetch --primary /tmp/eyelid-result.json --out /tmp/eyelid-verify.json
cmp /tmp/eyelid-result.json result.json
cmp /tmp/eyelid-verify.json verification.json
```

A fresh download reproduced the primary aggregate file byte for byte. The independent replay agreed on all **27,900 binary decisions**, eight pure-class confusion tables, four three-class transition tables and the primary bootstrap endpoints. Only aggregate data and newly written analysis code accompany this report. Archive versions, hashes and pinned dependencies are recorded in the manifest. [Reproducibility manifest](repro.json) · [Primary implementation](analyze.py) · [Independent implementation](verify.py) · [Analysis plan](plan.txt)
