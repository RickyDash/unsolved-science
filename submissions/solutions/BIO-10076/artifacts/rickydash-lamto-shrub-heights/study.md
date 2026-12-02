# How many stem heights are needed to estimate the dry mass of a Lamto shrub?

Measuring only the thickest stem's height required 35 height readings for 35 harvested shrubs, compared with 326 readings for all stems. With one entire savanna type held out at a time, mean absolute log error was 0.3721 with one height and 0.3766 with all heights. The small advantage changed direction when additional plants were linked across sheets by their measurements. The test supports a field measurement comparison on this archive. It leaves regional accuracy and the value of omitting heights in new landscapes open. [Scores](results/scores.json)

## Field observations and record linkage

Kouamé and colleagues harvested 90 multistem shrubs of three species in Côte d’Ivoire's Lamto Scientific Reserve. The field study sampled nine 0.5 ha plots across dense shrubby, open shrubby and woody savanna. The workbook identifies each shrub's savanna type. It gives no individual plot identifier. At harvest, the team weighed aboveground components, dried subsamples to estimate their water content and summed the component dry masses. Wood density came from species-level literature values. The three densities used here are 0.499, 0.640 and 0.665 g/cm³ for *Annona senegalensis*, *Bridelia ferruginea* and *Piliostigma thonningii*, respectively. [Field paper](https://doi.org/10.14214/sf.10617) · [Variable definitions](https://silvafennica.fi/supp_files/article10617/S3.pdf)

The plant and stem sheets each have 90 shrub IDs, with identical stem counts by ID and 649 individual stem measurements. At 53 IDs, summing squared diameter times height from the stem sheet gives a value over 2% away from the corresponding plant-sheet volume. Before using any harvest outcome, the linkage check compared stem count, species, maximum height, equivalent basal diameter and summed stem volume. It required a unique match in both directions within numeric tolerances. Halving or doubling the tolerances produced the *same individual matches*. Of 90 plant records, 35 matched both ID and geometry, 52 matched a different stem-group ID by geometry alone and three had no compatible group. Harvest mass and biomass error played no role in linkage. [Design and tolerances](design.md) · [All 90 linkage decisions](results/linkage.csv)

The primary comparison uses only the 35 shrubs with agreeing IDs and measurements. It includes 20 dense shrubby, nine open shrubby and six woody-savanna shrubs and ranges from 3 to 23 stems per individual. The expanded 87-plant analysis retains the two IDs and treats the plant sheet as the source of habitat and harvest mass. Six of the 52 geometry-only assignments cross a habitat boundary relative to a same-ID lookup. The three unresolved plant IDs are bri.2, pil.3 and pil.29. The archive supports a compatibility check, while biological identity for differently labeled records would need the original field sheets. [Plant predictors](results/predictors.csv)

## Retrospective comparison

For each held-out habitat, fit log aboveground dry mass (kg) on an intercept, log volume proxy and log stem count using the other two habitats. Each protocol gets its own coefficients. With all heights, the volume proxy is wood density times the sum of squared basal diameter (cm) times measured height (m). With one height, multiply density and the sum of squared basal diameters by the height of the thickest stem. Break a diameter tie with the smallest recorded numeric stem suffix. The loss is the absolute difference between predicted and observed natural-log mass. Each shrub contributes equally within its habitat, and all three habitats receive equal weight. [Observations and predictions for every holdout](results/held-out.csv)

| Held-out savanna type | Primary shrubs | All heights | One height | One minus all | Expanded shrubs | Expanded one minus all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dense shrubby | 20 | 0.2953 | 0.2548 | −0.0405 | 28 | +0.0057 |
| Open shrubby | 9 | 0.2845 | 0.2836 | −0.0009 | 30 | +0.0081 |
| Woody | 6 | 0.5499 | 0.5780 | +0.0281 | 29 | +0.0356 |
| Equal-habitat mean | 35 | 0.3766 | 0.3721 | **−0.0045** | 87 | **+0.0165** |

The 35-shrub result amounts to 291 fewer height readings (89.3%). All basal diameters are still required. The design did not measure elapsed field time. The primary log-error difference corresponds to a ratio of 0.996 between the two geometric mean multiplicative errors. In kg, the mean absolute errors of the exponentiated predictions were 0.246 kg with one height and 0.285 kg with all heights. On the expanded set, log errors were 0.3342 and 0.3177, respectively, and kg errors were 0.245 and 0.233. That set would use 87 of 616 height readings. The main result changes slightly in absolute terms and changes sign under the expanded linkage.

![Archive linkage coverage and held-out biomass error differences](lamto-heights.png)

With no height measurement, density, summed squared diameter and count gave a mean absolute log error of 0.3494 on the primary set and 0.3481 on the expanded set. The thickest stem chosen by the ID tiebreak also attained the maximum measured height in all 35 primary shrubs and in 86 of the 87 expanded records. Choosing the shortest of tied thickest stems gave 0.3746 on the primary set. Substituting the one-height proxy into the all-height model *without recalibration* gave 0.4220. When the holdout was a species, one minus all was +0.0103 on the primary set and +0.0355 on the expanded set. The ranking of protocols depends on which field records and groups enter the test. [Fold scores, coefficients and sensitivity analyses](results/scores.json)

## Published benchmark and fixed-equation diagnostic

The Lamto authors already fitted local shrub equations, compared species, tested stem height–diameter relationships and applied Ifo et al.'s Congolese equation to pooled shrub volume. These are prior results. Applying the published coefficient 0.0931 and exponent 0.9135 to all 90 plant-sheet density-weighted volumes reproduces +77.84% aggregate biomass bias using the authors' script formula. Table 5 reports +78.76%. Both estimates show overprediction, but the archived inputs and printed formula leave a 0.92 percentage-point discrepancy. The primary holdout uses neither of these bias values as a target. [Table 5](https://silvafennica.fi/article/10617) · [Author analysis script, section III.3.2](https://silvafennica.fi/supp_files/article10617/S4.R) · [Congolese source equation](https://doi.org/10.1016/j.foreco.2018.05.065)

For the 35 primary plants, the fixed Congolese equation overestimated total mass by 46.52% when applied once per plant to pooled volume. Applying it once per stem and summing the results increased that bias to 70.55%. The corresponding kg mean absolute errors were 0.726 and 0.987. On the expanded set, pooled and stemwise biases were 80.10% and 105.73%. A positive exponent below one already implies that summing separate positive-stem predictions raises the total. The measured contribution here is the size of the change against these field harvests. These biases compare summed predicted and harvested mass, so large shrubs contribute more to the percent bias. [Computed external-equation scores](results/scores.json)

## Scope and prospective field test

All three habitats come from one reserve. The primary linkage preferentially retains dense shrubby savanna and plants with more stems. The source study chose the log model form using this archive. Holding out habitat groups protects coefficient fitting for each test group, but does not supply an independent model-discovery sample. Exponentiating a predicted log mass gives a geometric-scale prediction. The log-loss comparison estimates predictive information within these field samples. The observations identify neither a causal effect of architecture nor a landscape carbon-stock response. The two cohort results and the species holdouts do not establish equivalence of the protocols.

For a new field test, freeze both equations on the 35 primary plants. Write log mass as a + b log(proxy) + c log(count). The all-height coefficients (a, b, c) are (−4.0109165624, 0.6417605515, 0.9153262664). The one-height coefficients are (−4.1393722850, 0.6170190015, 0.9433600028). Use the full precision values in scores.json for either equation. [Frozen coefficients](results/scores.json)

Predict that the one-height excess mean absolute log error will be at most ln(1.05) in at least two of three independent Guinean savanna landscapes. Sample at least ten shrubs from each of the three focal species in each landscape and retain a registered sampling frame and stem numbering. Apply the same field and weighing methods, the stated density values and the two fixed coefficient sets. Average equally within species, then equally over the three species. A landscape supports the prediction when its upper bound on excess error is at or below the margin and refutes it when its lower bound exceeds the margin. For missing mass with measured predictors, the individual bounds are plus or minus the absolute difference between the two log predictions. A missing predictor or incomplete species quota leaves that landscape unresolved. Two supporting landscapes support the prediction. Two refuting landscapes refute it. The 5% margin applies to the ratio of geometric mean multiplicative errors. An individual shrub’s error can be larger. [Prescore field protocol](design.md)

## Reproduction

Use Python 3.12 and install the pinned packages in requirements.txt. The preserved workbook is the unmodified publisher original. Each row of linkage.csv names the archived plant and the stem record group used. Predictors.csv contains one row per compatible pair. Held-out.csv includes both cohorts and both grouping schemes. The following commands run from this artifact directory.

```sh
python -m pip install -r requirements.txt
python fetch.py --out /tmp/lamto-fresh/S2.xls
python analyze.py --input /tmp/lamto-fresh/S2.xls --out /tmp/lamto-fresh/results
diff -r results /tmp/lamto-fresh/results
python verify.py --input /tmp/lamto-fresh/S2.xls --results /tmp/lamto-fresh/results
MPLCONFIGDIR=/tmp/lamto-mpl python figure.py --results /tmp/lamto-fresh/results --out /tmp/lamto-heights.png
```

The primary implementation uses xlrd and NumPy least squares. The independent one reads the original binary workbook with Calamine, recomputes interval matches, fits the centered two-predictor regressions directly from scalar sums and checks 1,708 held-out log predictions, all fold scores and all frozen coefficients. Source files, release digests and search limitations are recorded alongside the study. [Sources and attribution](sources.json) · [Prior-art checks](prior-art.json) · [Reproducibility manifest](repro.json)

Original measurements and workbook © Yao Anicet Gervais Kouamé, Mathieu Millan, Aya Brigitte N’Dri, Tristan Charles-Dominique, Marcel Konan, Adama Bakayoko and Jacques Gignoux (2022). This analysis and its derived tables and figure are adaptations distributed under the same Creative Commons Attribution-ShareAlike 4.0 license. [Published article](https://doi.org/10.14214/sf.10617) · [License](https://creativecommons.org/licenses/by-sa/4.0/)
