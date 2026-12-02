# Does frost damage improve a forecast of flowering again in the aspen sunflower?

At Maxfield Meadow in Colorado, adding the fraction of aborted stalks to a plant-size and stalk-count forecast reduced the held-out Brier score by **0.0301**, from 0.2463 to 0.2162. The test followed 216 previously flowering plants across six paired snow-removal and control plots from 2014 to 2015. The model still substantially underpredicted return to flowering. Giving each plant its plot's mean damage fraction yielded a Brier score of 0.2143. This last comparison helps distinguish the information in a plot-wide frost event from the value of counting damage on each plant.

## Field records and question

Iler and colleagues tracked *Helianthella quinquenervis* at three elevations. We used the middle population at Maxfield Meadow (2,886 m), where they later removed snow from six plots adjacent to six control plots. Controls occupied portions of the long-term demographic plots. In 2014 the removal and control plots became snow-free on 14 and 24 May, respectively. Plot pairs share one meadow and one weather transition. The experiment excluded the youngest plants. Here, eligibility further requires an individual that already attempted at least one stalk in 2014. The two releases use different individual coding schemes, so the number of plants seen in both campaigns is unknown. [Primary study](https://doi.org/10.1111/1365-2745.13146) · [Dryad field release](https://doi.org/10.5061/dryad.863c8sk)

The original study examined how snowmelt timing and the snow-removal treatment affected floral abortion, subsequent flowering and other vital rates. It also modeled population growth. An earlier field study described a mid-May snowmelt split in surviving flower-head counts, and a 2013 conference abstract related floral abortion to subsequent plant size. The quantity tested here is the out-of-period change in prediction error for an individual flowering again when the observed aborted fraction enters a fixed model. All three earlier studies informed interpretation. [2008 field study](https://doi.org/10.1890/06-2128.1) · [2013 presentation](https://programarchives.z20.web.core.windows.net/2013/Paper41085.html) · [2019 field study](https://doi.org/10.1111/1365-2745.13146)

## Records, fits and scores

The response is an explicit field observation that the plant attempted at least one stalk in the following year, including a stalk subsequently damaged by frost. The predictors are current rosettes, all attempted stalks and the fraction of these stalks aborted. The archive attributes abortion to frost. Stalk counts do not measure surviving flowers or seeds. A negative flowering indicator is usable when the numeric stalk count is missing. An unknown follow-up stays missing. [Source variables and versions](sources.json)

Of 13,716 mid-elevation demographic rows, 52 plant-year keys occurred more than once. We collapsed 24 sets of identical records, removing 158 extra rows. We omitted all 228 rows for 28 keys with conflicting records. Of 2,426 remaining records eligible at baseline, 167 lacked an explicit next-year flowering response. The fit used **2,259 plant-years from 539 identifiers** across 14 baseline years (1998–2011), with follow-up through 2012. The later experiment had 506 records. All 216 initially flowering plants passed the predictor checks and had known follow-up. The remaining 290 had no initial flowering and fall outside this target. Identities may repeat across training years.

The prespecified models were a historical return rate, a ridge-logistic forecast using log(1 + rosettes) and log(1 + attempted stalks), and the same model adding the aborted fraction. Each historical year received equal total weight. Training means and standard deviations, the unit penalty on standardized slopes and the unpenalized intercept stayed fixed for prediction. No later outcome entered model fitting. The primary Brier score is the mean squared error of flowering probabilities, averaged over plants within plot, then equally across the two arms in a pair and across complete pairs. Lower scores indicate smaller errors. The sensitivity analyses, treatment of duplicate keys and within-plot ranking were specified before scoring. [Analysis plan](design.md)

| Later field plots | Returning / eligible | Observed return, equal plots | Brier, historical rate | Brier, size + stalks | Brier, adding damage | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Controls | 72 / 88 | 0.8140 | 0.2399 | 0.2464 | 0.2372 | −0.0092 |
| Snow removal | 109 / 128 | 0.8463 | 0.2389 | 0.2461 | 0.1953 | −0.0509 |
| Six complete pairs | 181 / 216 | 0.8301 | 0.2394 | 0.2463 | 0.2162 | −0.0301 |

The damage model forecast a mean probability of 0.5291 against 0.8301 observed with the same plot weights. The size-and-stalks model forecast 0.4796, and the historical constant was 0.5165. Equal-plot mean log loss fell from 0.6845 to 0.6223. At the historical medians of six rosettes and two attempted stalks, the fitted probability was 0.374 with no stalks lost and 0.608 with both lost. These probabilities describe an observational fit. Averaged over the 11 plots with both outcomes, the probability that a returning plant outranked a non-returning plant changed from 0.768 to 0.773. In the remaining plot every eligible plant flowered again.

![Plot-specific changes in Brier score and forecast means compared with the observed return fraction](sunflower-return.png)

The individual-damage forecast improved on size and stalk count in all six snow-removal plots and four of six controls. The six paired changes ranged from −0.0467 to −0.0161. Omitting each test pair in turn gave changes from −0.0329 to −0.0267. Refitting while omitting each historical year gave −0.0363 to −0.0155. Weighting all historical plant-years equally gave −0.0434. Excluding even identical repeated keys retained 2,254 training records and gave −0.0301. All 216 test plants lay within the historical range of each predictor considered separately. Leave-one-out ranges describe influence in these data and carry no population confidence level. [Scores and sensitivity runs](results/results.json) · [Individual forecasts](results/predictions.csv)

## How much information was plant-specific?

In the removal plots, 120 of 128 flowering plants lost every stalk, compared with 50 of 88 in control plots. After viewing the primary scores we substituted the average damage fraction of a plant's plot for its own fraction, retaining its rosettes, stalk count and frozen coefficients. The resulting score was **0.2143**, a further reduction of 0.0019 relative to using each plant's measured damage. The reductions were 0.0023 in controls and 0.0015 in snow-removal plots. Computing each plot average uses its baseline field measurements. It supplies no later outcomes. This exploratory comparison and the small change in within-plot ranking limit the evidence for an additional benefit from identifying which individual lost the stalks.

The conditional forecast concerns flowering in a single later transition. The experiment manipulated snow cover at plot scale. Individual frost damage, vigour and earlier census conditions may covary. Plot sharing, regional weather and repeated training plants constrain inference. These scores do not estimate an individual causal response, resource reallocation, survival or population growth. The archive gives no next-year flowering status for 167 otherwise eligible historical records. Their absence can affect the training fit. The near-universal loss in the removal arm also limits resolution among degrees of damage.

## Separate prospective field prediction

In three distinct Colorado meadows observed in three different spring-to-spring transitions, the frozen damage model will lower the equal-pair Brier score by at least **0.010** relative to the frozen size-and-stalks model in at least two meadow-years. This threshold is a prospective choice made after the archival test. Register six control and snow-removal pairs at each meadow before outcomes, tag all plants that attempt a stalk in the baseline spring, and record rosettes, attempted and aborted stalks. Resurvey each marked plant for any stalk attempt the following summer. Retain the archived coefficients. Report the two arms separately and calculate each plant's own-damage and shared-plot forecasts.

An improvement is the size-and-stalks score minus the damage score. For unknown outcomes, calculate the smallest and largest possible improvement using both binary labels with the original plot weights. A meadow-year with an absent sampling arm or no eligible plants in a designated plot is unresolved. Two lower bounds at or above 0.010 support the prediction. If at most one meadow-year can reach 0.010 even under its upper bound, the prediction is refuted. Other outcomes are unresolved. The later field observations are pending.

## Reproduction

The CC0 source tables are included in lossless gzip format. The manifest covers scripts, data, outputs and the figure. Python 3.12.14 and the package versions in requirements.txt were used. Run the following commands from this directory. The independent program rebuilds the cohort with pandas, fits the models with scikit-learn, and checks stored probabilities and scores with absolute tolerance 1e−8.

```sh
python -m pip install -r requirements.txt
python analyze.py --input input --out /tmp/sunflower-results
python verify.py --input input --results /tmp/sunflower-results
diff -r results /tmp/sunflower-results
python figure.py --results /tmp/sunflower-results/results.json --out /tmp/sunflower-return.png
```

A second source download matched the archived raw bytes and reproduced both numerical outputs byte for byte. To repeat the independent check against uncompressed originals, run the commands below. [Pinned public release](https://zenodo.org/records/4959606) · [Prior-art checks](prior-art.json)

```sh
python fetch.py --out /tmp/sunflower-fresh --raw /tmp/sunflower-originals
python verify.py --input /tmp/sunflower-originals --results results
```
