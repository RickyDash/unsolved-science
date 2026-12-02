# How often does the wrist-based Digital dAily Biomarker agree with a measured Assisting Hand Assessment?

Filogna and colleagues reported a mean held-out R² of 0.709 for predicting Assisting Hand Assessment (AHA) scores from bilateral wrist accelerometry. The 10 released test-fold summaries reproduce that value. Of the 80 children contributing to it, **54 had unilateral cerebral palsy and received a clinical AHA**. The other 26 were typically developing controls to whom the study assigned 100 by convention. Within the 54 examined children, **at least 32 predictions (59.3%) differed from the measured AHA by more than five units**, and at least 17 (31.5%) differed by more than ten. An independent reading of the publisher’s PDF establishes at least 31 and 17, respectively. [Primary study, sections 3.1 and 4.2](https://doi.org/10.1007/s10994-025-06950-7) · [Published held-out scatterplot](https://link.springer.com/article/10.1007/s10994-025-06950-7/figures/3) · [Public evaluation files](https://github.com/giordanoscerra/AInCP-ML/tree/da83937babd4adb7672f0d3eaeb32befced42e9c/Pipeline/Iterations)

## What the two checks measure

The study used ActiGraph wGT3X-BT accelerometers on both wrists. Its classifiers estimated how often a child’s home movements resembled those of the typically developing group. A regression combined these features into the Digital dAily Biomarker (DAB). The measured reference was a clinic-based AHA on a 0–100 scale. The figure places each held-out child’s DAB on the horizontal axis, the AHA on the vertical axis and the Manual Ability Classification System (MACS) level in color. Controls are marked MACS 0. The authors’ display also uses five- and ten-unit deviations from clinical AHA when illustrating home predictions. Here those thresholds describe whole-period prediction errors. [Study methods and figures 3–5](https://doi.org/10.1007/s10994-025-06950-7)

The released split files contain ten disjoint sets of eight held-out participants. Each training set comprises the other 72. The released R² values range from 0.367187 to 0.913058 and average 0.708738. These are mixed-group scores computed on the unrounded linear regression predictions. Figure 3 shows participant predictions capped above at 100. The article’s underlying wrist and clinical records are access-restricted. Its public fold files provide scores and split indices, while the figure provides paired predictions and clinical assessments with some points drawn on top of others. An exact pooled clinical-only R² or mean absolute error cannot be read from these public materials. [Fold calculation](https://github.com/giordanoscerra/AInCP-ML/blob/da83937babd4adb7672f0d3eaeb32befced42e9c/Pipeline/test_classifier_regressor.py#L56-L82) · [Display calculation](https://github.com/giordanoscerra/AInCP-ML/blob/da83937babd4adb7672f0d3eaeb32befced42e9c/Pipeline/plotting.py#L90-L100) · [Archive access record](https://doi.org/10.5281/zenodo.15019553)

## Agreement in the 54 clinically assessed children

| Published rendering and allowed marker radius | Number more than 5 AHA units from the measured score | Number more than 10 units away | Lower bound on mean absolute error | Lower bound on RMSE |
|---|---:|---:|---:|---:|
| Full-size publisher PNG, 13 pixels | **32–44** | **17–33** | 8.719 | 12.858 |
| PDF, 13 pixels, separate extraction | 31–44 | 17–35 | 8.663 | 12.788 |
| Publisher PNG, 16 pixels and wider axis tolerance | 28–47 | 14–37 | 7.607 | 12.006 |
| PDF, 16 pixels | 29–46 | 14–37 | 7.878 | 12.260 |

Every row uses 54 as its denominator. In the primary rendering, at least 10 children are certainly within five units and at least 32 are certainly outside. This leaves between 10 and 22 children within five units. Increasing the allowed radius to 16 pixels still establishes that more than half were outside. The ranges account for overplotting and digitization in this cohort. Sampling uncertainty for a new cohort is a separate question. [Primary aggregate output](result.json) · [Independent PDF output](verification.json)

## How the bounds work

A colored pixel is evidence for a particular child’s plotted marker. Two pixels of the same color farther apart than the diameter of a marker must come from different markers. Pixels of different clinical colors belong to different MACS groups. We retain only the interiors of colored regions in the data panel and exclude the legend and the control color. We select sets of pixels satisfying these distance constraints. The selected sets need only be valid to give lower bounds. The primary image establishes at least 47 distinct clinical markers even when some other children’s markers completely coincide.

The axis maps are linear. Write the two coordinate slopes in AHA units per pixel as a and b, and the allowed marker radius as r. A pixel’s difference between DAB and AHA can differ from the true marker-center difference by at most r√(a² + b²), plus an axis tolerance. Subtract that allowance from the absolute difference to obtain a guaranteed lower error. Add it for a guaranteed upper error. The primary PNG fit uses all seven labeled horizontal coordinates and five vertical coordinates. Its maximum tick residual was 0.079 units, rounded up. The three solid-color legend radii were under 9 pixels. The primary analysis allows 13 pixels and 0.5 additional AHA units for calibration, together allowing up to 2.835 AHA units of uncertainty for a single pixel. The wider check allows 16 pixels and one extra unit. [Pixel selection, calibration and proof checks](bounds.py)

For any set of certainly distinct children, summing the lower errors and dividing by 54 gives a lower bound on the full group’s mean absolute error. Summing their squares gives the corresponding RMSE bound. Unseen cases may have zero error. For a secondary R² bound, use the fact that the clinical total sum of squares is at most the sum of squared distances to any fixed center. The known points constrain those distances, while every unseen child’s AHA may be anywhere from 0 to 100. Combining this upper variance bound with the lower error sum gives a pooled, display-scale clinical R² no higher than 0.737 under the primary tolerance. This loose upper bound includes the reported mixed-group mean-fold value. The stronger conclusion concerns individual absolute errors.

The second program extracts the distinct JPEG embedded in the publisher’s PDF. It derives colors from that legend, calibrates axes from intervals around the end ticks, and verifies separation using a spatial tree and pairwise distances. The PNG and PDF programs also independently average the released fold scores. The two renderings depict the same participants. [Independent verification code](verify_pdf.py)

## Scope and novelty

HLTH-20772 asks about personalized upper-limb recovery after perinatal injury. This contribution checks how closely a published wearable score reproduces a measured functional examination in the target clinical group. Therapy response, corticospinal tract organization and changes in AHA across visits require separate measurements. Five units is a threshold for describing score agreement in this comparison. A clinical decision about an individual would require additional evidence. The calculations depend on the published one-marker-per-child display, the MACS color key and the stated size and calibration tolerances.

The original study reports mixed-group model performance and illustrates single-child time courses. Its July 2026 correction changes the expansion of DAB. The existing Actigraph PR tests one same-session wrist index above age and MACS in 50 affected children. A separate fork branch tests a frozen Italian wrist-index calibration against a Swedish clinical cohort. The home DAB and its clinical-only absolute errors are a separate endpoint. The 2026 paper and the previous fork branches cite related Italian work, so participant independence across publications is unestablished. This is a check within the published DAB cohort. [Original study](https://doi.org/10.1007/s10994-025-06950-7) · [Published correction](https://doi.org/10.1007/s10994-026-07123-w) · [Existing Actigraph PR](https://github.com/Okidoki9903/unsolved-science/pull/3956) · [Swedish external calibration](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-actigraph-external)

Before extraction we checked the agent brief, the open card and its verification criteria, the project’s offline and online prior-art checkers, all-state upstream PRs, claims, verified results, the empirical feed, milestones and the Graveyard. The two previous project audits examine a simulated therapy model. The offline prior-art index was empty. The online checker returned no strong hit and reported errors for OpenAlex, Semantic Scholar and Grokipedia. Primary-source searches found the study, its prior citations and the correction. [Closed audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3526)

## Reproduce

The source list pins the two public renderings and the 20 fold files. All checksums are verified before analysis. Run in this directory with Python 3.12 and Poppler’s `pdfimages` available on the command path. We used Poppler 25.03.0. A fresh download reproduced both aggregate JSON files byte for byte.

```sh
python -m venv /tmp/dab-venv
. /tmp/dab-venv/bin/activate
python -m pip install -r requirements.txt
python bounds.py /tmp/dab-data --fetch --out /tmp/dab-result.json
python verify_pdf.py /tmp/dab-data --out /tmp/dab-verify.json
cmp /tmp/dab-result.json result.json
cmp /tmp/dab-verify.json verification.json
```

[Source versions and checksums](sources.json) · [Reproducibility manifest](repro.json) · [Analysis plan](plan.txt)
