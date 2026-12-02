# Which denominator can reproduce the published EDSS-6 performance of 18 PIRA definitions?

Table 1 of Portaccio et al. reports sensitivity, specificity, negative and positive predictive values, and accuracy for 18 definitions of progression independent of relapse activity (PIRA). Its caption gives **4,401 people reaching EDSS 6.0 among 29,410 eligible people**, an outcome frequency of **14.96%**. For **zero of the 18 definitions** can an ordinary patient-level 2×2 table with those margins reproduce all five point estimates, even allowing for rounding. Each row can be internally consistent at a different outcome frequency. No single frequency can explain all 18 rows. [Primary paper and Table 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC12477792/) · [DOI](https://doi.org/10.1212/WNL.0000000000213977)

## The authors’ recommended definition

The study used clinical records from the Italian Multiple Sclerosis and Related Disorders Register. Of 30,203 included people, 29,410 had baseline Expanded Disability Status Scale (EDSS) ≤5.5 and could reach the reference milestone of EDSS 6.0. The authors favor a roving baseline, 24-week confirmed disability accrual, and a relapse-free window covering 90 days before and 30 days after the event and confirmation scores. For this definition the table reports sensitivity of **66.7%** and specificity of **31.2%**. At the caption’s outcome frequency these two percentages constrain the other three measures as follows.

| Measure | Printed in Table 1 | Range implied by the printed sensitivity, specificity and caption counts |
| --- | ---: | ---: |
| Positive predictive value | 24.4% | 14.56%–14.59% |
| Negative predictive value | 73.8% | 84.15%–84.22% |
| Accuracy | 40.1% | 36.47%–36.56% |

For example, accuracy is sensitivity times outcome frequency plus specificity times one minus that frequency. Using the center of the printed values gives about 36.5%. The ranges above enumerate every integer true-positive and true-negative count that could round to the printed sensitivity and specificity. They describe what those two rates would imply at the specified margins. The observed whole-cohort performance cannot be recovered without the actual analytic counts. [Trial-independent registry measurements, Table 1](https://doi.org/10.1212/WNL.0000000000213977)

If the five reported percentages for the recommended row do come from one conventional table, the sharp continuous range of its EDSS-6 outcome frequency is **24.92%–25.02%**. The test uses the paper’s displayed one-decimal precision throughout. The rounding bounds include both endpoints, giving the source the benefit of any rule for half ties.

## How the denominator varies with the measurement definition

Each of the six rows below intersects the feasible prevalence intervals for the three published relapse windows within one baseline and confirmation rule. The windows are the 90-day rule, the 180-day rule, and absence of relapse from baseline to confirmation. The values describe the overlap consistent with those three rows. They do not identify who was included.

| EDSS baseline | Disability accrual confirmation | EDSS-6 frequency compatible with all three relapse-window rows |
| --- | --- | ---: |
| Fixed | 24 weeks | 30.09%–30.18% |
| Fixed | 48 weeks | 30.48%–30.55% |
| Fixed | Sustained | 38.43%–38.50% |
| Roving | 24 weeks | 24.93%–25.01% |
| Roving | 48 weeks | 25.21%–25.26% |
| Roving | Sustained | 32.55%–32.62% |

Across the 18 individual rows, the lowest feasible endpoint is 24.90% and the highest is 38.54%. All six family intervals are disjoint. One possible explanation is conditioning on a different set of people who first met each definition of disability accrual. Weighting, differing analytic units or differing denominators could also change these identities. The table and public article do not supply the 18 sets of cell counts needed to distinguish these explanations. [Definition descriptions and analytic methods](https://doi.org/10.1212/WNL.0000000000213977)

## Proof and independent checks

Write the four nonnegative cell fractions as TP, FP, FN and TN, summing to one. For a metric with numerator A, denominator B and reported value r, impose (r−0.0005)B ≤ A ≤ (r+0.0005)B with r in probability units. All five pairs of inequalities are linear in the cells. For each row we minimize and maximize TP+FN. The main script enumerates the vertices of this bounded set using integer determinants and rational comparisons. All accepted vertices have positive metric denominators. The separate whole-cohort test fixes TP+FN = 4,401 and TN+FP = 25,009 and exhausts all integer counts allowed by the printed sensitivity and specificity.

The independent script reads the HTML table, checks all values against the article XML, verifies the whole-cohort calculation using integer arrays, and solves two linear programs per definition in a separate parameterization (outcome frequency, PIRA-positive frequency and true-positive fraction). It reproduces all sharp bounds and intersections. Only the public aggregate measurements enter these checks.

## Relevance and limitations

HLTH-20771 asks for calibrated estimates of clinically confirmed PIRA. This audit tests whether reported performance for a measured disability milestone can be used as a common full-cohort reference. The arithmetic rules out that direct interpretation under standard unweighted patient-level definitions. A reader evaluating or comparing a new model needs the analytic population and four cell counts for each reference definition. The milestone is reaching EDSS 6.0, which can result from more than one mechanism. No individual trajectories, imaging, treatment effects or relapse-independent biological mechanisms were analyzed. The published confidence intervals concern sampling uncertainty and do not alter the identities among point estimates on the same table. [Parent card](https://unsolvedscience.org/problems/#HLTH-20771) · [Primary paper](https://doi.org/10.1212/WNL.0000000000213977)

The project’s offline and online novelty checks returned zero strong hits. The offline index contained no local entries and the online services returned partial errors. Separate checks covered all-state upstream PRs, active claims, verified results, milestones, the empirical track, the Graveyard, the authors’ article, related definition studies and its accompanying commentary. The earlier project audit concerns leakage from future clinical scores in a synthetic prediction pipeline. The present calculation uses published clinical measurements and verifies their possible denominators. [Closed audit #2481](https://github.com/Okidoki9903/unsolved-science/pull/2481) · [Related definition study](https://jamanetwork.com/journals/jamaneurology/fullarticle/2832250) · [Accompanying commentary](https://doi.org/10.1212/WNL.0000000000214206)

## Reproduce

With Python 3.12 and curl, run from this directory.

```sh
python -m pip install -r requirements.txt
python audit.py /tmp/portaccio-pira.xml --fetch --out /tmp/portaccio-pira-result.json
python crosscheck.py /tmp/portaccio-pira.html /tmp/portaccio-pira-result.json --fetch
cmp result.json /tmp/portaccio-pira-result.json
```

The complete Europe PMC article XML is SHA-256 pinned. The independent PMC HTML reader pins a canonical serialization of all displayed Table 1 cells, including confidence intervals, because the surrounding site navigation changes. Row-specific exact rational endpoints, projected values and integer feasibility counts are in `result.json`. [Europe PMC XML](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC12477792/fullTextXML) · [PMC article and table](https://pmc.ncbi.nlm.nih.gov/articles/PMC12477792/)
