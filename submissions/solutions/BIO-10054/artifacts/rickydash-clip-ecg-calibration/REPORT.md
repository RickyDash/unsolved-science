# Can a fingertip-clip correction predict the ECG-only heartbeat-counting score in a second study?

Subtracting a **13.25 percentage-point correction** estimated in 67 participants lowered prediction error from **30.76 to 25.55 points** in a separate study of 31 people. The reduction in root mean squared error (RMSE) was **5.21 points**, with a two-sample participant-bootstrap 95% interval of **1.39 to 8.38**. The correction brought **18 people closer** to their measured ECG-only score and moved **13 farther away**. The estimated chance of a closer score was 58%, with a bootstrap interval of 42% to 77%. [Primary paper](https://doi.org/10.1016/j.biopsycho.2019.107765) · [Public archive](https://osf.io/9p2f5/)

## What the reference measures

In both studies, adults counted their own heartbeats across four timed trials in each device condition. Each participant’s accuracy score averaged the trial values of 100 × (1 − |reported beats − recorded beats| / recorded beats). Study One compared a hard fingertip pulse oximeter, ECG and a phone camera. Study Two compared hard and soft clips with an ECG-only condition. Crucially, ECG supplied the recorded beat counts for **all three conditions in Study Two**. The target here is the participant’s score during the separate ECG-only task. The experiment measures the effect of wearing a clip and completing different trials on a human counting score. Physical beat-detection accuracy of the clip would require simultaneous measurements from both devices. [Methods, sections 2.2, 3.1, 5.2 and 6.1](https://kclpure.kcl.ac.uk/ws/portalfiles/portal/116926159/1_s2.0_S030105111930208X_main.pdf)

## Held-out comparison

The transfer rule and comparators were specified after reading the published group summaries and before calculating individual results. Study One supplied the mean paired difference between the clip and ECG-only scores. We subtracted that fixed value from each Study Two clip score. All fitted parameters came from Study One. Higher positive bias means the prediction exceeded the measured ECG-only score.

| Rule evaluated in the 31-person second study | RMSE, score points | Mean absolute error, score points | Mean bias, score points |
| --- | ---: | ---: | ---: |
| Use the person’s hard-clip score directly | 30.76 | 21.89 | +17.69 |
| Subtract the 13.25-point Study One offset | 25.55 | 19.00 | +4.44 |

The mean absolute-error reduction was 2.90 points (95% interval −1.52 to 6.95). A comparator that assigned everyone the **Study One ECG-only mean** of 38.25 had an RMSE of 27.23. The offset’s 1.68-point advantage over that comparator had a wide interval (−6.64 to 10.57). A second, prespecified sensitivity fitted a free intercept and slope in Study One. Its rule, 3.264 + 0.6794 × clip score, gave an RMSE of 22.75 in Study Two. Its advantage over the fixed offset was 2.80 points (−0.18 to 5.34). Three additive predictions fell below zero. Applying a zero floor as a sensitivity gave an RMSE of 25.21.

For a participant with observed clip-minus-ECG difference D and a training offset a, the reduction in squared prediction error is D² − (D − a)² = a(2D − a). Thus, at the observed positive offset, a person benefits if their difference exceeds **6.62 points**. The archive’s separately deposited difference columns give the same 18 improved, 13 worsened and zero tied. Uncertainty intervals resampled participants independently within both studies, preserving all paired scores and refitting each training rule in 9,999 draws.

## Check of the published effect size

The archived scores reproduce both published clip–ECG rank correlations (0.668 and 0.520) and paired t statistics (4.532 and 3.851). Study Two section 6.3 prints **d = 1.0** for the hard clip versus ECG. Standardizing by the standard deviation of the paired differences gives **d<sub>z</sub> = 17.6908 / 25.5772 = 0.692**. The same convention reproduces the paper’s Study One clip–ECG value of 0.55 and its adjacent Study Two hard–soft value of 0.66. The denominator behind the printed 1.0 is unspecified. The raw mean difference and paired t remain reproducible. [Published tables and section 6.3](https://doi.org/10.1016/j.biopsycho.2019.107765)

## Limits and prior work

Both samples came from the same research team. The released files contain participant-level condition averages. Study One lost 13 datasets to equipment failure and averaged available trials for three people missing one trial. Hard-clip order affected the Study One difference, and Study Two used a different counterbalancing schedule. The public data support a held-out score comparison within these protocols. Device pressure, attention, order, genuine state changes and ordinary task variability can all affect an individual's result. A second laboratory and repeated ECG-only trials would help distinguish those contributions. [Order analyses in the supplement](https://ars.els-cdn.com/content/image/1-s2.0-S030105111930208X-mmc1.pdf)

The paper already establishes higher average hard-clip scores and cross-device rank correlations. This analysis tests the individual held-out error of a correction trained in the other study. The current catalog, upstream PRs, advisory claims, verified results, milestones, empirical track, Graveyard, primary supplement and searches of citing literature yielded no matching check. The existing same-card audit tests an abstract cue-fusion example. The project prior-art tools returned zero strong hits. Their local index was empty and four online services returned errors, so the search is incomplete. [Problem card](https://unsolvedscience.org/problems/#BIO-10054) · [Existing audit](https://github.com/Okidoki9903/unsolved-science/pull/3496)

## Reproduce

Run in a fresh Python 3.12 environment from this directory.

```sh
python -m pip install -r requirements.txt
python calibrate.py /tmp/murphy-count-source --fetch --out /tmp/murphy-count-result.json
cmp result.json /tmp/murphy-count-result.json
python crosscheck.py /tmp/murphy-count-source /tmp/murphy-count-result.json
```

The analysis checks each OSF version 1 SHA-256 before reading the two score columns. The second script independently decodes the SPSS files, uses the separately stored paired differences, verifies the other hard–soft effect size and reconstructs all point estimates and seven intervals. The printed means and paired t also recover both primary RMSEs within 0.03 points of the archive result. All outputs are aggregate. [Study One version record](https://api.osf.io/v2/files/5d5414cce7391a001618b6ff/versions/1/) · [Study Two version record](https://api.osf.io/v2/files/5d5414cd278c070018ae8e59/versions/1/)
