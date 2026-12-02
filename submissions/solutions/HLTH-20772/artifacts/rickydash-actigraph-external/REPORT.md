# External check of wrist asymmetry against the Assisting Hand Assessment

A wrist-asymmetry calibration trained on 50 Italian participants with unilateral cerebral palsy gave a root mean squared error (RMSE) of **13.07 AHA units** on the **17 separately visible Swedish score pairs**. Predicting the Italian cohort mean gave **11.93 units**. The estimated reduction in error was **−1.14 units** (two-cohort bootstrap 95% interval **−6.03 to +4.73**). The Swedish study enrolled 20 children. Its clinical figure and supplementary wrist-index summary cannot be reconciled for all 20 under the rounding allowances below. The released material therefore cannot establish whether the calibration improved full-cohort RMSE. [Italian study](https://doi.org/10.1186/s12984-019-0499-7) · [Swedish study](https://doi.org/10.1080/09638288.2024.2393801) · [Swedish supplement](https://doi.org/10.6084/m9.figshare.26860925.v1)

## What transferred across cohorts

Beani and colleagues measured wrist activity on both sides during the video-scored Assisting Hand Assessment (AHA). Hedberg-Graff and colleagues independently recruited children at two Swedish habilitation services and used the same one-second ActiGraph approach during the AHA. For each participant, both studies calculated 100 times the difference in activity between the better-functioning and affected wrist, divided by the sum. Higher AHA scores indicate better assisting-hand performance on a 0–100 scale. [Italian measurements](https://doi.org/10.5281/zenodo.4061996) · [Swedish methods and clinical figure](https://uu.diva-portal.org/smash/get/diva2:1918198/FULLTEXT01.pdf)

Only the wrist index and the measured AHA are paired in the Swedish clinical figure. The earlier internal validation added the wrist index to age and Manual Ability Classification System (MACS) level. This external test therefore fits a **wrist-only** calibration. Ordinary least squares in the 50 affected Italian participants gave a prediction of **98.7951 − 0.8386 × wrist index**. The comparison predicts the Italian mean of **60.32** for every Swedish child. Both prediction rules use Italian data alone. [Earlier internal validation](https://github.com/Okidoki9903/unsolved-science/pull/3956)

| Measure on the 17 visible clinical pairs | Italian mean | Italian wrist calibration |
| --- | ---: | ---: |
| RMSE, AHA units | 11.93 | 13.07 |
| Mean absolute error, AHA units | 10.77 | 10.17 |
| Mean predicted minus observed, AHA units | −1.68 | −3.86 |
| Predictions within 5 AHA units | 2/17 | 5/17 |

The wrist calibration slightly improved mean absolute error, with a reduction of 0.60 units (95% interval −4.65 to +5.61). RMSE weights large errors more heavily. Restricting the Italian training set to the Swedish recruitment ages of 4–18 years gave 41 training participants and an RMSE reduction of −1.15 units on the same 17 pairs. The uncertainty intervals resample the Italian participants and the visible Swedish observations separately, refit the Italian calibration and retain paired comparisons on each Swedish resample (9,999 draws, seed 20772). These intervals describe uncertainty among the visible pairs. Generalizing to the other three requires information about why they are unresolved.

## What the Swedish release establishes

Clinical Figure 1b contains 17 distinct circular markers on an index axis from 0 to 70. Figure 2d, which plots daily activity against the same clinical AHA outcome, supplies 19 separately visible score markers. Its marginal score counts enter the check independently of any participant pairing across figures. The paper reports a rank correlation of −0.70 in the text, while the label on Figure 1b prints +0.70. The 17 visible clinical pairs give −0.575. Table 1 reports an AHA mean of 59.1, SD 13.3 and range 39–76 for 20 children. Supplementary Table 1 reports a clinical wrist-index mean of 53.4 and SD of 17.7 for 20. [Figure 1b, Figure 2d and Table 1](https://uu.diva-portal.org/smash/get/diva2:1918198/FULLTEXT01.pdf) · [Supplementary Table 1](https://doi.org/10.6084/m9.figshare.26860925.v1)

The 17 clinical markers have a mean index of 48.47. Allowing every plotted index to move by **±0.20 index points** (about 2.4 native image pixels), and the reported mean of 53.4 to round from anywhere in **[53.35, 53.45]**, the three remaining values must average at least **79.85**. The smallest possible SD over all 20 indices is **18.28** with the sample divisor or **17.82** with the population divisor. Both exceed **17.75**, the inclusive upper rounding limit of the published 17.7. This check requires no assumptions about the three unresolved children's AHA scores or the reason their markers are unavailable.

For the variance calculation, fix a possible full mean μ and the 17 displayed indices xᵢ. The three remaining values have a fixed sum and contribute the least variance if they all equal their required average h. The total squared deviation then equals Σ(xᵢ − μ)² + 3(h − μ)². Throughout the allowed intervals h exceeds every displayed index. Raising a displayed index decreases this expression, and raising the full mean increases it. Its minimum consequently uses the upper limit of every visible index and μ = 53.35. An independent calculation minimizes the sum of squared pairwise differences over all 20 values and checks the result against the gradient of the convex objective.

If the two published **means** are accepted, the Italian model underpredicts average Swedish AHA by **4.99–5.18 units**, regardless of the pairing of the three unresolved wrists. The individual error depends on the pairing. Omitting the incompatible wrist SD, the code constructs two examples with all three additional indices above the plotted axis. Both reproduce the published means, rounded AHA SD, score range and rounded signed rank correlation. One gives a **0.06-unit reduction** in full-cohort RMSE, the other a **1.16-unit increase**. These hypothetical completions demonstrate the ambiguity of the released aggregates. [Aggregate calculations](result.json)

## Reproducibility and scope

The primary code extracts the figure from the institutional PDF with Poppler, calibrates against all eight horizontal and eleven vertical ticks, and measures the centres of the white holes in the circular markers. The AHA marker heights align to integer units. Moving every visible wrist index within the ±0.20 allowance moves the wrist RMSE on the visible pairs within **12.94–13.20**. A second implementation decodes the embedded image with MuPDF, locates the outer dark rings against the frame, reads the training workbook as XML, fits directly by least squares and independently repeats both bootstraps, the dispersion proof and the two constructive examples. Both publish aggregates only. [Independent results](source-check.json)

The check transfers a same-session measurement between two convenience cohorts. The Swedish study reports age and MACS at cohort level. The three missing pairs and the cause of the table–figure discrepancy remain unknown. Performance of the full earlier clinical model, performance on a new visit, treatment response and corticospinal reorganization remain open. This result addresses the functional measurement component of HLTH-20772.

Before analysis, exact-phenotype, study DOI, archive and all-state PR searches covered the site claims, verified results, milestones, empirical records and Graveyard. The existing Actigraph PR calls for an independent cohort. The closed audit and batch copy examine a simulated therapy model. Beani’s later clinical/daily-life study reports associations within its own sample, and the machine-learning study predicts from free-living measurements with splits inside its study. Direct source and citation searches located no Italian-to-Swedish frozen clinical calibration or reconciliation of these published moments. Both official prior-art runs reported zero strong matches. The offline index was empty, and the online run returned HTTP 429 for OpenAlex and Semantic Scholar and HTTP 404 for Grokipedia. [Closed audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3526) · [Clinical and everyday measures](https://doi.org/10.1186/s12984-025-01601-3) · [Free-living prediction study](https://doi.org/10.1007/s10994-025-06950-7)

Run from this directory with Python 3.12 and Poppler’s `pdfimages` and `pdftotext`. The scripts check all source SHA-256 hashes before analysis.

```sh
python -m venv /tmp/aha-external-env
/tmp/aha-external-env/bin/python -m pip install -r requirements.txt
/tmp/aha-external-env/bin/python external.py /tmp/aha-transport-sources --fetch --out /tmp/aha-transport.json
/tmp/aha-external-env/bin/python crosscheck.py /tmp/aha-transport-sources /tmp/aha-transport.json --out /tmp/aha-independent.json
cmp result.json /tmp/aha-transport.json
cmp source-check.json /tmp/aha-independent.json
```
