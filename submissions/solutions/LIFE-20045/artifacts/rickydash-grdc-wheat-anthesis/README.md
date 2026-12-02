# How well do wheat flowering dates transfer to a new state and season?

A calendar built from 2019 trials in three Australian states predicted directly recorded wheat anthesis in the fourth state in 2020. Naming the cultivar reduced mean absolute error from 31.31 to 18.98 days. A calendar that knew only the spring or winter growth habit had an error of 21.10 days. Even the cultivar-specific calendar missed by 13.91 to 25.55 days across the four held-out states.

## Decision and scope

At sowing, what does cultivar identity add to a date-based calendar at a site with no local training outcomes? After heading has been observed, how well does its date estimate anthesis, with or without an interval calibrated elsewhere? These are two different decisions, scored on their respective available observations.

LIFE-20045 covers testing crop models under changing conditions. Upstream PR #3526 illustrates the limits of pooled scores with simulated crop yields. This submission tests the geographic and temporal transfer check with measured flowering dates. Celestina et al. already established a heading–anthesis relationship in thermal time. The CAMP study already validated a process model on these trials, including alternate-year fits. The new quantities here are errors in calendar days for simple baselines when both the test state and the test year are excluded from fitting. The results concern the phenology component of the catalog question. [Catalog source](https://doi.org/10.1017/S0021859621000150) · [Upstream audit](https://github.com/Okidoki9903/unsolved-science/pull/3526) · [Field study](https://doi.org/10.1016/j.eja.2022.126732) · [CAMP study](https://doi.org/10.1111/nph.70651)

## Data and method

The GRDC National Phenology Initiative archive contains four Australian states in 2019 and 2020. New South Wales, Victoria and Western Australia used the same named sites across years. South Australia used Callington in 2019 and Urrbrae in 2020. State exclusion covers both South Australian sites. Wheat accounts for 5,104 plot records. Direct anthesis dates exist for 351 plots across 12 cultivars, with three sampled sowing dates per state and year. There are 343 plots with both direct anthesis and heading. The trial was partially replicated. For each state, year, cultivar and actual sowing date we take the median days from sowing to anthesis, and separately the median within-plot anthesis-minus-heading interval from paired observations. No heading-derived flowering dates enter the outcome. [Versioned data and license](https://doi.org/10.26181/21894084.v1)

For each 2020 state, training uses exclusively the other three states in 2019. For each training state and actual sowing day, take median durations across cultivar cells for the all-cultivar, growth-habit and named-cultivar calendars respectively. Interpolate linearly between sampled sowing dates, carrying the nearest endpoint duration outside the sampled range. Combine state predictions by their median. Score all three calendars on the same cells and the same training states, requiring at least two training states with two distinct sowing dates for the target cultivar. Dates are expressed relative to March 1 to handle leap years. MAE is computed within each state and the four states receive equal weight.

For the heading comparison, the raw estimate is the observed heading date. The corrected estimate adds the median of the three training-state median intervals. Every held-out cell with paired dates contributes. A negative interval is retained. The trial assessed heading and anthesis on different plant samples, and anthesis can be recorded first. This is a retrospective stage conversion whenever heading follows flowering.

## Field results

Mean absolute errors are in days. The first three error columns use identical calendar cells. The two heading estimates use the independent paired-date eligibility rule.

| Held-out state in 2020 | Calendar cells | All cultivars | Growth habit | Named cultivar | Paired cells | Heading | Heading + trained lag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| New South Wales | 32 | 32.34 | 22.30 | 18.63 | 34 | 5.19 | 5.28 |
| South Australia | 30 | 25.62 | 15.08 | 13.91 | 33 | 5.14 | 3.32 |
| Victoria | 33 | 37.29 | 28.31 | 25.55 | 36 | 5.57 | 4.18 |
| Western Australia | 32 | 29.97 | 18.72 | 17.81 | 35 | 5.36 | 3.81 |
| Equal-state mean | 127 total | 31.31 | 21.10 | 18.98 | 138 total | 5.31 | 4.15 |

A separate analysis restricted to dates inside every contributing curve retained 53 calendar cells. The errors in the same order were 30.40, 22.81 and 21.54 days. Reversing the years gave 26.38, 20.94 and 17.65 days across 124 calendar cells. For the post-heading comparison, the trained correction improved three of four forward folds and worsened New South Wales slightly. In the reverse calculation it worsened two of four folds. All folds, signed errors, fractions within seven days and sample counts are in `results.json`.

## Limits

Sowing-date coverage is sparse and varies by state. Direct flowering observations cover a selected subset of the 64 wheat cultivars. Calendar scores apply to previously observed cultivars with sufficient training coverage, and three sowing dates per trial cannot resolve nonlinear responses between dates. There are four geographic folds and two seasons with overlapping training data. Their spread is descriptive. A population confidence interval treating plots as independent would overstate precision. The calendars omit temperature, photoperiod and vernalization. No causal climate effect, process-model performance, yield, or optimum sowing date was estimated. Validation on additional states, seasons and independently scored cultivars remains open.

## Reproduction

From this directory, use Python 3.12 with the pinned packages. The script checks the workbook SHA-256 before reading any observations. The workbook is available from the archive under CC BY-NC 4.0.

```sh
python -m pip install -r requirements.txt
curl -fLsS https://ndownloader.figshare.com/files/38833413 -o field.xlsx
python analyze.py field.xlsx > rerun.json
diff -u results.json rerun.json
```
