# Estimating a child’s functional hand use from wrist sensors

For ten children with unilateral cerebral palsy, the published leave-one-child-out wrist classifier had **42.48% mean absolute percentage error** against video. Predicting each child’s functional-use percentage from the **median of the other nine children** gave **38.26%** on the same measure. The classifier’s error was 4.22 percentage points higher. With absolute error measured directly on the 0–100 functional-use scale, two independent figure readings place the classifier at about **16.0 points**, compared with **12.10 points** for the reference-only median. The classifier was closer for **4 of 10** children. [Journal article, Table 2](https://doi.org/10.1111/dmcn.15895) · [Public thesis, Tables 3–4 and Figures 3–4](https://hdl.handle.net/1807/124944)

## Target and comparison

The reference was the percentage of recorded epochs in which the affected hand helped perform a task, as coded from video. The study combined six participants from the earlier Toronto Rehabilitation Institute study with four recruited at Holland Bloorview. All ten were in Manual Ability Classification System levels I or II. The random forest used bilateral wrist features from one-second windows overlapping by half a second. Its published predictions tested each child against a model trained on other children. The earlier Toronto study concerned movement presence. Here the video raters assessed functional use, including a hand that stabilized an object. [Study definitions and evaluation](https://onlinelibrary.wiley.com/doi/full/10.1111/dmcn.15895) · [Earlier Toronto cohort](https://doi.org/10.1093/ptj/pzz022)

In each of the same ten folds, we predicted the held-out child’s functional-use fraction from the other nine measured fractions. The primary baseline was their median. We also evaluated the training mean and an inverse-fraction-weighted training median. The latter minimizes absolute percentage error for a constant prediction on the training children. Each child contributed equally to the evaluation.

| Predictor | Mean absolute percentage error | Mean absolute error in functional-use percentage points |
|---|---:|---:|
| Published held-out random forest | **42.48%** | **15.99** from Figure 3, **15.97** from Figure 4 |
| Other nine children’s median | **38.26%** | **12.10** |
| Other nine children’s mean | 33.67% | 10.55 |
| Other nine children’s inverse-fraction-weighted median | 30.58% | 10.36 |

Absolute percentage error divides each child’s absolute error by their measured video percentage. Absolute error in percentage points gives the size of the error on the original scale. The thesis reports separate functional and nonfunctional columns that sum to within 0.02 points of 100. We used the printed functional column directly. Allowing ±0.005 points in each video value and in the printed forest percentage error gives **4.18–4.26 points** for the forest’s excess mean absolute percentage error over the training median. This interval covers display precision. [Numerical output](result.json)

## Independent checks

Figure 3 plots the video fraction against the sensor estimate. We calibrated its axes from the tick positions, took the centers of the ten held-out forest markers and matched their x positions to the video table. This reading reproduced the reported correlation (0.534) and gave 42.35% mean absolute percentage error. Two children’s video measurements differed by 0.02 percentage points, so their plotted x positions alone allowed either pairing. Across both pairings, ±2.5 pixels of marker and axis uncertainty, and table rounding, the forest’s excess mean absolute error stayed between **3.20 and 4.58 functional-use points**. The number of children with smaller sensor error stayed at four.

A separate implementation read the thesis table with another PDF parser. It found the optimal training constants by direct loss minimization and checked all 1,024 corners of the table-rounding box against the percentage-error envelope. It separately rendered Figure 4, the Bland–Altman plot, and recovered the reference and estimate from the plotted mean and difference. Its reconstructed video values were within 0.30 points of the table. It gave a forest error of **15.97 points**, four children with smaller forest error, and a mean forest underestimation of **11.44 points**. Figure 3 gave an underestimation of 11.46 points. [Independent result](independent.json)

After deleting each child in turn, recomputing the reference-only baseline on the remaining folds and keeping the published forest predictions fixed, the excess forest absolute error ranged from **2.91 to 8.17 points**. A population confidence interval would require stronger sampling assumptions. The training windows and code needed to refit the forest under resampling were unavailable in the release used here. The authors provide an institutional request route for underlying data. [Journal data availability statement](https://onlinelibrary.wiley.com/doi/full/10.1111/dmcn.15895)

## Interpretation and prior work

The authors had already reported poor generalization of functional-use percentages to unseen children. This check quantifies the additional information supplied by the wrist estimate against a specific sensor-free prediction. The median was more accurate on average for these ten children, while the wrist estimate helped some individuals. This comparison concerns the fraction of a supervised session spent using the affected hand. A constant prediction has no timing information. These results cannot establish accuracy for individual movements, home monitoring, longitudinal recovery or a response to therapy. The source includes six children from the earlier Toronto cohort, so it also cannot provide fully independent replication of that study.

This restricted result informs one measurement component of HLTH-20772. The project’s open card, closed audit #2482, bundled audit #3526 and open Actigraph/AHA PR #3956 were checked. The all-state upstream searches for the DOI, author, thesis handle and functional hand use, along with the project’s claims, verified results, empirical track, milestones and Graveyard, yielded no matching comparison. The thesis and journal tables compare classifiers and activity counts, with no other-child video baseline. The project’s initial offline index was empty. The online check found zero strong hits and reported unavailable Semantic Scholar and Grokipedia responses. [Card](https://unsolvedscience.org/problems/#HLTH-20772) · [Closed audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Existing Actigraph/AHA PR](https://github.com/Okidoki9903/unsolved-science/pull/3956)

## Reproduction

Use Python 3.12 with Poppler’s pdftotext and pdftoppm. From this directory run

~~~sh
python -m pip install -r requirements.txt
python analyze.py --output replay.json
python verify.py --result replay.json --output checked.json
cmp replay.json result.json
cmp checked.json independent.json
~~~

Both programs download the archived thesis and verify its SHA-256 digest. Both accept `--thesis path/to/thesis.pdf` for offline use. The public outputs are aggregate comparisons. The standard repository validator and manifest checker assess schema and file integrity. The locked universal runner passed triage, then returned FAIL with “Unrecognized bio/health payload format (expected depmap, flusight, or cell_response_prediction).” The card’s clinical verifier remains pending. [Source versions](sources.json) · [Analysis plan](plan.txt)
