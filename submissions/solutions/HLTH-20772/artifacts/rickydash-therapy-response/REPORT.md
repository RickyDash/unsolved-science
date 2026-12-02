# Can the published CST category predict a detectable gain in assisting-hand performance?

In a randomized rehabilitation trial, 16 of 79 children with unilateral spastic cerebral palsy gained at least five units on a blinded Assisting Hand Assessment (AHA) immediately after treatment. A rule using only treatment arm gave a leave-one-child-out Brier score of **0.163403**. Adding the reported corticospinal tract (CST) category gave **0.163347**, a reduction of **0.000056** on the 0–1 Brier scale. The direction of this small difference changed with the method used to estimate probabilities in sparse groups. [Primary trial, Figure 2 and Table 1](https://doi.org/10.3389/fneur.2021.660780) · [Trial registration](https://clinicaltrials.gov/study/NCT02918890)

## Measured endpoint and denominators

Friel and colleagues compared 90 hours of constraint-induced movement therapy (CIMT) with Hand-Arm Bimanual Intensive Training (HABIT). The AHA was video-recorded and scored off-site by a blinded evaluator. We used the paper’s smallest detectable improvement, an increase of at least five AHA units from before treatment to immediate post-test. This is a measurement-error threshold. The trial reported continuous-score time effects and the number reaching the threshold in each arm. It also highlighted that three of the five CIMT children reaching the threshold had a contralateral CST. We tested how much the published categories add to a probability estimate for a held-out child. The classifications are used as printed. No imaging or stimulation data are processed. [Trial methods and discussion](https://doi.org/10.3389/fneur.2021.660780)

| Assigned treatment | Ipsilateral CST | Bilateral CST | Contralateral CST | All with CST classification |
| --- | ---: | ---: | ---: | ---: |
| CIMT | 2/26 | 0/7 | 3/7 | 5/40 |
| HABIT | 9/30 | 2/6 | 0/3 | 11/39 |

The numbers are children reaching the threshold divided by children plotted. The Results text and Figure 1 caption give 39 CIMT and 40 HABIT, reversing the arm sizes in Table 1. Counts from all six stacks in Figure 2 agree with Table 1 and with the reported 5 and 11 detectable improvements. This check uses those plotted denominators. There were 83 randomized children and 82 treatment completers, of whom 79 had a CST determination. Stratification probabilities are particularly imprecise for the contralateral group. For 3/7 in CIMT the exact 95% interval is 9.9%–81.6%, and for 0/3 in HABIT it is 0%–70.8%. Intervals for all six cells are in `result.json`. [Published figure and tables](https://doi.org/10.3389/fneur.2021.660780)

## Held-out probability scores

Each child contributes one held-out binary outcome. Within every training set, the primary group rate is (successes + 0.5)/(children + 1), the Jeffreys-smoothed estimate. The comparator trains on children in the same treatment arm. The extended model additionally requires the same CST category. Brier score is mean squared error of the held-out probabilities. Lower scores are better. We chose the primary rule and sensitivity analyses after inspecting the source figure and before computing any Brier scores.

| Rate estimate | Scored | Treatment arm | Arm and CST | Reduction in Brier |
| --- | ---: | ---: | ---: | ---: |
| Add half a success and half a failure | 79 | 0.163403 | 0.163347 | +0.000056 |
| Add one success and one failure | 79 | 0.163371 | 0.163960 | −0.000589 |
| Unsmoothed training proportion | 79 | 0.163554 | 0.164457 | −0.000903 |
| Shrink each subgroup toward the held-out training-arm rate with five pseudo-observations | 79 | 0.163403 | 0.161321 | +0.002082 |
| Primary rule, omit the three-child cell from scoring | 76 | 0.166421 | 0.168698 | −0.002277 |

The last row changes only the scoring population. The shrinkage row estimates each arm’s rate with the primary rule using that fold’s training data. For the primary comparison we also fixed the three subgroup sizes and the total number improving within each treatment arm and enumerated all 588 possible responder tables. Under the null assumption that responder labels are exchangeable among the categories within each arm, the exact one-sided probability of an improvement at least as large as observed is **0.1460**. Each table is weighted by its number of individual allocations. This tests an association conditional on the published margins. Randomization of treatment does not randomize CST category. [Trial design](https://doi.org/10.3389/fneur.2021.660780)

## Interpretation and scope

The observed threshold counts differ across cells. Their apparent differences yielded essentially the same held-out probability error under the two primary rules. This comparison cannot establish equivalence, infer a causal effect of CST or identify which treatment would be better for a particular child. The rare categories, selection of participants with an assigned CST pattern, prior therapy in many participants and the single-trial analysis limit transportability. The released figure permits training and testing the small models because arm, category and binary outcome are sufficient for their predictions. It does not link age, baseline clinical severity or individual lesion data to each outcome. The comparator is consequently narrower than the age-and-severity baseline required to solve the full card. This is an internal validation of a specific clinical endpoint and prediction rule. [Parent card](https://unsolvedscience.org/problems/#HLTH-20772) · [Trial](https://doi.org/10.3389/fneur.2021.660780)

The official offline and online prior-art checks found zero strong hits. The local index contained zero entries and online services returned partial HTTP errors. Separate checks covered all-state upstream PRs, claims, verified results, milestones, the empirical track, the Graveyard and the primary literature. The trial already reports arm totals and a continuous-outcome analysis. The new comparison scores threshold predictions held out by child using the published trial counts. The closed synthetic-model audit and the later same-session wrist PR concern different data and outcomes. [Synthetic audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Actigraph PR](https://github.com/Okidoki9903/unsolved-science/pull/3956)

## Reproduce

The analysis extracts Figure 2 from the pinned publisher PDF using Poppler `pdfimages` (tested with 25.03.0). It reads the plotted axis and fixed group centers and counts the dark upper and lower arcs of the circles at each whole AHA unit. This separates stacked markers from the horizontal group-mean lines. The independent verifier uses a manual tally of the six sets of positive markers, reads the denominators from the pinned article XML, explicitly omits one anonymous child at a time, and reproduces every Brier score and the full exact conditional comparison. The public output contains grouped counts and statistics.

With Python 3.12, Poppler and curl, run from this directory.

```sh
python -m pip install -r requirements.txt
python audit.py /tmp/friel-trial.pdf --fetch --out /tmp/friel-result.json
python crosscheck.py /tmp/friel-trial.xml /tmp/friel-result.json --fetch
cmp result.json /tmp/friel-result.json
```
