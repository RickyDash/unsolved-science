# Can one field season predict the next pollen-supplementation response?

A population's previous season predicted its next measured response to pollen addition more accurately than a historical benchmark drawn from other species. Across 136 consecutive-season comparisons from 53 publications, mean absolute error was **0.389 versus 0.599 log-response units**. The study-balanced difference was **−0.210** (95% publication-bootstrap interval −0.370 to −0.067). A closer comparison within the same study and species gave a smaller difference with an interval that included zero.

## Archived field measurements

GloPL records reproductive output after extra pollen was added and under natural pollination. A response of zero on the log scale means equal output in the two arms. A response of ln(2) means twice as much output in the supplemental arm. We asked how well a field crew could predict its next season's measured log response using either its own preceding experiment or the protocol-matched literature already published by that season. This is a case study of variability across times, populations and species under BIO-10076. [GloPL descriptor](https://doi.org/10.1038/sdata.2018.249) · [Database](https://doi.org/10.5061/dryad.dt437)

We used the authors' versioned tables of treatment means and derived effects. Of 2,969 cases, 2,827 carry the curators' inclusion flag, 1,944 of those use additional pollen on open flowers, and 1,537 also explicitly report no emasculation. The eligible pool contained 1,524 cases with a named taxon, known application level and numeric publication year. Of these, 992 also supplied a usable single field year, population number and coordinates. [Pinned author tables and code](https://github.com/idiv-biodiversity/pollen-limitation-data-descriptor/tree/abbe193770981b2c61713e75a0f01e004bdded8e)

To pair years we required the same source study, accepted taxon, population number, coordinates, preferred response, pollen-application level and ancillary treatment annotation. We removed the focal four-digit year from annotations and normalized punctuation and case. This retains morph, seasonal timing and treatment labels. Duplicate cases with an identical key in one year cannot form a pair. We selected the latest consecutive pair per series before checking response values or historical coverage. A paper may contribute multiple populations or labelled series at one population. For example, a published *Primula farinosa* experiment followed two morphs in four populations, and a *Collinsia verna* experiment followed three populations across three years. [Primula field study](https://doi.org/10.1111/j.1469-8137.2005.01615.x) · [Collinsia field study](https://doi.org/10.1890/02-0519)

This gave 164 candidate pairs in 65 publications. Ten had a zero in at least one treatment arm in either year. Eighteen more had fewer than three eligible historical publications. The 136 scored pairs include 117 study–taxon–population combinations, 54 taxa, and target field years from 1987 to 2011. The target endpoints were fruit set (53), seeds per ovule (22), seeds per flower (6), seeds per fruit (26) and seeds per plant (29). Eighty-six targets used whole-plant supplementation.

## What was available to each forecast

The local prediction is the earlier observed log response at the same population. For the historical benchmark, select cases with the same endpoint and pollen-application level from papers published strictly before the target field year. Exclude both the focal publication and all data from the focal accepted species. Take one median per publication, then take the median of those medians. Each target had 3–53 historical publications. The two additional forecasts were a fixed midpoint between local and historical estimates, and zero. We averaged absolute errors within each target publication before averaging publications equally.

| Archive panel | Comparisons | Publications | Local error | Historical error | Midpoint error | Local minus historical, 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Primary, positive means in both arms | 136 | 53 | 0.389 | 0.599 | 0.387 | −0.210 [−0.370, −0.067] |
| All consecutive pairs | 187 | 53 | 0.384 | 0.592 | 0.389 | −0.207 [−0.365, −0.064] |
| Exact unmodified annotation | 18 | 16 | 0.325 | 0.508 | 0.292 | −0.183 [−0.328, −0.065] |
| Include zero-arm corrected responses | 146 | 53 | 0.438 | 0.564 | 0.409 | −0.126 [−0.271, +0.017] |
| Whole-plant application | 86 | 29 | 0.311 | 0.585 | 0.355 | −0.274 [−0.496, −0.086] |

The primary local estimate reduced mean absolute error by 35.1% relative to the historical benchmark. Predicting zero gave 0.613. With equal weight for every series, local and historical errors were 0.323 and 0.489. Removing individual target publications gave a primary difference from −0.237 to −0.172. Intervals resample target publications 10,000 times and condition on the historical reference pools. With the archive's zero-arm correction included, the interval reached +0.017.

### Cross-check of the continuity correction

The authors' formula adds 0.5 to both means if either arm is zero. Recomputing the response from the natural and hand-pollinated means reproduced the preferred endpoint, arm and numeric effect for **all 2,969 records**. Seventy-three records had a zero arm. Fourteen of those had a false `Constant_added` flag in the pinned author table. Using that flag alone initially counted 140 primary comparisons. Checking the numeric means gave the 136 reported above. The fourteen case IDs, means, flags and published effects are in `zero-flag-audit.csv`. These are flag discrepancies in this version. The independently reconstructed effect values agree with the archive. [Author formula](https://github.com/idiv-biodiversity/pollen-limitation-data-descriptor/blob/abbe193770981b2c61713e75a0f01e004bdded8e/Scripts/helper_functions/ES_functions.R)

## How much of the advantage is specific to place?

The primary historical benchmark excludes the focal species. Its errors therefore reflect variation among species, publications and field protocols as well as populations. In the planned subset with a different population of the same species and study measured during the target year, there were 63 series in 16 publications. Errors were 0.496 for the focal population's prior year and 0.476 for the other populations measured in the target year. The latter requires observations from that season.

After the primary tabulation we added a comparison holding the study, species, pair of years, endpoint and application level fixed. We took the population median across series that were measured at both dates and compared sites with equal numbers of such series and distinct population identifiers and coordinates. In 44 population targets from 12 publications, error was 0.323 using the focal population's prior year, 0.361 using other populations' prior year, and 0.295 using those same other populations in the target year. The local-minus-other-prior difference was −0.038 (95% publication-bootstrap interval −0.077 to +0.002). Matching the number of series still permits differences in morphs or seasonal windows across populations. A greater advantage for the particular site remains uncertain.

## Limits and prospective field test

These are errors for recorded treatment contrasts in a selected set of repeat experiments. Publication bias, sampling error in both arm means, different plants between seasons, flower-level resource redistribution, and selection of experiments that observed flowering can affect them. A common study protocol can improve transfer across years. Population codes and public coordinates describe study locations, and distinct populations can share reported coordinates. Neither error nor the log response decomposes pollen quantity, pollen quality, resources, weather, or pollinator abundance. The analysis estimates no long-term pollinator trend. The archive was assembled retrospectively, and the focal crews' preceding-year measurements could precede their publication. [Experimental design and resource reallocation](https://pubmed.ncbi.nlm.nih.gov/21646188/) · [Published GloPL analysis of range position](https://pmc.ncbi.nlm.nih.gov/articles/PMC8784924/)

**Future prediction.** In a new cohort of at least 20 wild populations in ten independent field projects, the preceding-season observation will give lower project-balanced absolute error than the frozen cross-species benchmark for the second-season log response. Register populations, the reproductive endpoint, application level and two consecutive flowering seasons before measuring outcomes. Assign open-control and supplemental-pollen plants or flowers using the same protocol both years. Archive the first-season arm means and both forecasts before the second season. Publish the second-season arm means, field dates and coverage when scoring. Score all eligible positive-arm pairs and report zero-arm cases separately. A local-minus-historical difference at or above zero refutes the direction at the specified coverage. Report insufficient coverage if either minimum is missed.

## Reproduce

From this directory, install the pinned dependencies for Python 3.12.14. The included GloPL tables support offline replay. The verifier derives effects from the original arm means and uses independent data-frame joins for year pairing, historical publication cutoffs, eligibility, and matched-site comparisons. Both fresh downloads and the four generated outputs matched the packaged versions byte for byte in the recorded environment.

```sh
python -m pip install -r requirements.txt
python analyze.py --out-dir /tmp/glopl-replay
python verify.py --expected /tmp/glopl-replay
diff results.json /tmp/glopl-replay/results.json
diff forecasts.csv /tmp/glopl-replay/forecasts.csv
diff site-comparisons.csv /tmp/glopl-replay/site-comparisons.csv
diff zero-flag-audit.csv /tmp/glopl-replay/zero-flag-audit.csv
```

To replay directly from fresh copies of the two hash-pinned source files, run the following commands.

```sh
python fetch_inputs.py --out-dir /tmp/glopl-inputs
python analyze.py --source /tmp/glopl-inputs/field-cases.csv.gz --out-dir /tmp/glopl-fresh
python verify.py --raw /tmp/glopl-inputs/original-arm-means.csv.gz --processed /tmp/glopl-inputs/field-cases.csv.gz --expected /tmp/glopl-fresh
```
