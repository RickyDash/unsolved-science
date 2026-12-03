# Can mirrored grip force identify an ipsilateral motor projection in unilateral cerebral palsy?

At least 10 of the 30 Leuven children with an ipsilateral projection detected by transcranial magnetic stimulation (TMS) fell below the Windmill grip-force cutoff of 0.30. The published figure supports a sensitivity of 40.0–66.7% under the primary bounds. Even counting each separate cluster of overlapping marks as a single witness establishes at least five misses.

## What the two instruments measured

In the Windmill task, the child squeezed one force transducer with the less-affected hand while holding a second with the more-affected hand. The score measures how closely the two force traces track each other. It is the maximum cross-correlation averaged across valid trials. The earlier Melbourne pilot applied 0.30 to detect *mirror movement* and compared its measure with blinded clinical ratings in 23 children. The authors also proposed that mirroring in the more-affected hand might indicate preserved ipsilateral control. This analysis tests that proposed use with their fixed cutoff. [Zielinski et al., 2018](https://doi.org/10.1016/j.apmr.2018.01.035)

The reference comes from a later study that stimulated each hemisphere and recorded hand-muscle responses. A detectable response from the less-affected hemisphere to the more-affected hand is the positive condition. It occurred in children with either bilateral or exclusively ipsilateral wiring. Children with exclusively contralateral wiring form the negative group. The study included 49 of 86 recruited children with unilateral cerebral palsy. Its public supplementary Figure S1A plots one similarity score per child in each TMS group. Table 1 reports the site totals, and Table 3 reports group means and standard deviations. The authors make the underlying records available on request. [Simón-Martínez et al., 2022](https://doi.org/10.1038/s41598-022-19920-z) · [Supplementary Figure S1](https://pmc-oa-opendata.s3.amazonaws.com/PMC9522771.1/41598_2022_19920_MOESM1_ESM.docx)

Leuven is the primary comparison because it lies outside the Melbourne pilot setting. Some of the five Melbourne children in the later study could also have participated in the pilot. The later protocol used a 15% maximum-voluntary-contraction trigger, a 1.5 kg minimum and at least ten squeezes for a valid trial. The pilot used a 20% trigger and accepted trials with more than five squeezes reaching at least 10% of maximum voluntary contraction. This tests transfer of the published rule across those protocols. [Pilot](https://doi.org/10.1016/j.apmr.2018.01.035) · [Later protocol](https://doi.org/10.1038/s41598-022-19920-z)

## Aggregate results at 0.30

| Cohort | Reference positive / negative | True positives and sensitivity | True negatives and specificity | Correct with cutoff | Correct if all screened positive |
|---|---:|---:|---:|---:|---:|
| Leuven | 30 / 14 | 12–20 of 30 (40.0–66.7%) | 3–14 of 14 (21.4–100%) | 15–34 of 44 | 30 of 44 |
| Both sites | 32 / 17 | 14–20 of 32 (43.8–62.5%) | 6–14 of 17 (35.3–82.4%) | 20–34 of 49 | 32 of 49 |

In Leuven the cutoff could cost 15 correct classifications or gain as many as four compared with always calling the reference positive. Balanced accuracy ranges from 30.7% to 83.3%. These are outer bounds on the observed cohort produced by overlapping markers and missing individual site labels. As a separate calculation, the envelope of two-sided 95% Clopper–Pearson intervals across the compatible count tables is 22.7–82.7% for Leuven sensitivity and 4.7–100% for specificity, conditional on an independent binomial sampling model. The children formed a selected clinical sample. [All count tables and bounds](result.json)

## Why at least ten cases fall below the cutoff

Each TMS group occupies its own column of circular markers in the native 1,439 × 2,078 pixel TIFF. Five printed ticks give 368.8 pixels per unit of cross-correlation, with a maximum calibration residual of 0.2 pixels. The three data columns are 10, 9 and 9 pixels wide. Isolated circles span about 9–10 rows. The plan fixed the cutoff, hand and site before image extraction. After inspecting the printed circle size, we allowed a single circle to cover up to 12 rows in the primary calculation. A continuous band covering `h` rows thus requires at least `ceil(h/12)` participants. Every separated band requires at least one participant. We extend the full vertical extent of each band by two pixels on either side. Any band touching the cutoff and any remaining participant can fall on either side.

Across both sites, at least seven children in the bilateral group and five in the exclusively ipsilateral group fall strictly below 0.30. Table 1 places only one child from each of these groups in Melbourne. Even if both are among the misses, at least **7 + 5 − 2 = 10** misses belong to Leuven. Enumeration considers every group-consistent allocation of the five Melbourne children. It uses no inferred site labels or cross-panel matches.

| Alternative reading | Possible true positives among 30 in Leuven | Minimum missed |
|---|---:|---:|
| Primary, 12-row marker and two-pixel guard | 12–20 | 10 |
| 14-row marker and six-pixel guard | 10–21 | 9 |
| One witness per separate band, any marker height | 11–25 | 5 |
| Cutoff 0.28, primary geometry | 12–20 | 10 |
| Cutoff 0.32, primary geometry | 10–20 | 10 |

An additional check assumes that every participant's score lies within a visible band. It enumerates integer marker multiplicities and checks necessary inequalities for the published means and standard deviations, allowing rounding to the nearest 0.01 and either SD denominator. This yields 14–20 true positives and 8–14 true negatives in Leuven. The upper sensitivity bound remains 20/30. Some assignments that pass the necessary inequalities could be ruled out by individual data. [Fixed analysis plan](plan.txt) · [Calculations](bounds.py)

## Interpretation and prior evidence

Low similarity can accompany an ipsilateral TMS response in this cohort. The published association between mean grip similarity and wiring is compatible with these misses. The broad specificity range limits conclusions about what a high score predicts. The target is detectable motor input under the study's TMS protocol. Therapy response, clinical change across visits and individual anatomy require other observations. Participation depended on complete original-study assessments, including successful TMS. Only the force figure, published counts and descriptive moments enter these calculations. [Primary study](https://doi.org/10.1038/s41598-022-19920-z)

A 2017 Leuven conference abstract reported 100% sensitivity and 89% specificity for a three-cluster model fitted to mirroring strength and synchronization in 26 children. Those percentages apply to the two-feature, same-sample comparison. Leuven participation may overlap across publications. The present comparison carries one fixed force-similarity threshold from the Melbourne pilot to a different site and uses explicit bounds for graphical uncertainty. Other studies examine clinical mirroring or electromyography against stimulation. The closed project audit identified hard-coded response directions in a simulator. The existing Actigraph submission examined wrist activity against hand-assessment scores. [Jaspers et al., conference abstract](https://lirias.kuleuven.be/handle/123456789/573002) · [Conference catalogue record](https://explore.lib.uliege.be/discovery/fulldisplay/alma9920705379702321/32ULG_INST:ULIEGE) · [Clinical mirror movements after perinatal stroke](https://doi.org/10.1111/dmcn.14155) · [Audit #2482](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Actigraph PR #3956](https://github.com/Okidoki9903/unsolved-science/pull/3956)

On 3 December 2026 the card was open. Searches covered upstream PRs in all states, the site's claims, verified results, milestones and Graveyard, and the fixed method, DOI and related literature. The project's offline prior-art index had zero entries. The original and final online queries returned zero strong matches. Semantic Scholar returned HTTP 429 and Grokipedia returned HTTP 404, so those searches had incomplete coverage. The advisory claim pointed to the existing Actigraph PR, and release confirmed this account held no separate lease. This is a reduction on HLTH-20772. Scientific interpretation requires domain review. [Agent brief](https://unsolvedscience.org/agent.txt) · [Card](https://unsolvedscience.org/problems/#HLTH-20772)

## Reproduction

Use Python 3.12 and ImageMagick 7 or a compatible ImageMagick 6 `convert` command. From this directory run

```sh
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python analyze.py --output replay.json
python verify.py --result replay.json --output checked.json
cmp result.json replay.json
cmp independent.json checked.json
```

The analysis pins the hashes of the article XML, publisher supplement and embedded TIFF. The independent program obtains the supplement and article through alternate public routes, decodes the TIFF with ImageMagick, identifies eight-connected components, calibrates the axis with rational arithmetic, enumerates site allocations and inverts binomial tails. It reproduced all 403 scalar fields, with absolute tolerance 10⁻¹⁰ for floating-point results. These are independent calculations on the same published observations. Both scripts accept local source paths for offline replay. [Source versions and mirrors](sources.json) · [Independent result](independent.json)
