# Does a wearable improve estimates of free-living expenditure beyond fat-free mass?

Among 47 participants with a valid Garmin vívoactive 4 log-based estimate, adding that estimate to fat-free mass reduced leave-one-person-out mean absolute error against doubly labelled water (DLW) from 443.5 to 357.3 kcal/day. For the GENEActiv log-based output, the corresponding error increased from 387.3 to 393.8 kcal/day in its 41 evaluable people. Both outputs correlate with the criterion. The held-out comparisons test what each adds to a body-size measurement available for the same person. [Public dataset, methods and authors' study abstract](https://doi.org/10.25532/opara-1565)

## Source check

The OPARA project description reports 56 healthy adults who wore four devices for ten days. The inclusion rule was at least eight days of at least 12 hours of wear. LOG denotes log-based wear processing and SW denotes software-based processing. The authors report direct manufacturer total energy expenditure (TEE) for Polar Ignite 3 and Garmin vívoactive 4, and wear-time expenditure plus estimated non-wear expenditure for Polar Verity Sense and GENEActiv. We use the released valid TEE fields. The time scale is average kcal/day over the observation period, which is also the resolution of the DLW reference.

The workbook reproduces the overall DLW mean and sample SD of 2,930 ± 697 kcal/day. Across the seven sensor/processing outputs we recover the reported raw MAPE range (13.6–16.6% at one decimal), squared correlations (0.39–0.65) and fractions of participants within 10% of DLW (30.3–56.9%). We treat the dataset deposit's study abstract as the source for those reported summaries. [Project description and variable dictionary](https://opara.zih.tu-dresden.de/items/5d25a28e-a9f7-4b05-8671-12fa52424dfe/full)

## Method

For each sensor output, use people with measured DLW, fat-free mass, body mass and a numeric valid sensor estimate. Empty cells and empty strings are missing. Split by person, holding out one whole participant at a time. Fit ordinary least squares with an intercept on the remaining people. Predict the held-out DLW total from fat-free mass alone and from fat-free mass plus the sensor estimate. Compare mean absolute error (MAE) on the same participants for each model. A positive reduction means the added sensor gave a smaller MAE. No pooled subject was scored with its own DLW value in the training set. We did not select features or tune a model using held-out errors.

| Device and processing | People | Raw sensor R² with DLW | Fat-free mass MAE | Fat-free mass + sensor MAE | Reduction (kcal/day) | Reduction on 28 common people, refitting on that subset |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Polar Ignite 3, LOG | 51 | 0.61 | 421.0 | 377.0 | +44.0 | −11.5 |
| Polar Ignite 3, SW | 51 | 0.59 | 411.9 | 382.6 | +29.3 | −10.9 |
| Polar Verity Sense, LOG | 41 | 0.42 | 439.4 | 416.8 | +22.6 | −6.6 |
| Polar Verity Sense, SW | 33 | 0.39 | 404.5 | 396.0 | +8.5 | +0.6 |
| Garmin vívoactive 4, LOG | 47 | 0.65 | 443.5 | 357.3 | +86.2 | +23.3 |
| GENEActiv, LOG | 41 | 0.40 | 387.3 | 393.8 | −6.4 | −16.3 |
| GENEActiv, SW | 42 | 0.39 | 366.8 | 379.7 | −12.9 | −12.7 |

**Which people train and test the models matters.** The last column holds both the training pool and test group common across all seven outputs (27 train, one held out). For an additional comparison, we evaluated those same 28 test people while retaining each device's larger training pool, always excluding the person being scored. The Garmin gain then measured 66.4 kcal/day and the Ignite LOG gain was 34.0 kcal/day. Restricting both fitting and evaluation therefore changes more than the scoring population alone. Missing sensor estimates and small samples limit interpretation of differences between models.

We also omitted each participant in turn and reran the entire leave-one-out comparison on the remainder. The Garmin LOG reduction ranged from +57.4 to +101.2 kcal/day. For GENEActiv LOG the range was −13.4 to +5.8, and for GENEActiv SW it was −16.1 to −3.1. These are sensitivity ranges. The JSON includes uncalibrated and sensor-only errors, RMSE, and an alternate body-mass baseline. Adding GENEActiv gave small positive MAE reductions with body mass alone (+8.3 LOG and +9.9 SW), illustrating why the comparator must be named.

## Interpretation and limits

The dataset's raw correlations and group means reproduce. They do not quantify how well a sensor predicts an unseen person's criterion measurement beyond body size. The Garmin output consistently added information in the fitted linear comparisons here. GENEActiv's incremental result was small and sensitive to the body-size covariate and analysis population. No participant-level causal claim follows. The fitted estimates require a DLW calibration cohort and access to a body-size measurement. They answer a different question from the accuracy of the uncalibrated device display.

These are internal cross-validation results from a single group of healthy adults. The study does not supply repeated independent DLW periods per person, daily criterion totals, or an external calibration cohort. The workbook supplies valid aggregate outputs rather than every daily wear record, so the published inclusion rules cannot be rebuilt from raw days here. Seven related outputs were examined. The tables describe estimation errors on these data and do not establish a population device ranking. No individual records are redistributed. This bounded benchmark addresses wearable measurement interpretation under PHYS-20554. [Catalog source](https://doi.org/10.3389/felec.2021.668619)

## Reproduction

Run from this directory with Python 3.12 and the pinned packages. The main script checks the input SHA-256 and explicitly refits every fold. The separate check uses QR leverage and the PRESS identity to recover leave-one-out residuals analytically for all five model variants. The source workbook is licensed CC BY-NC 4.0 by the repository. [Data and attribution](https://doi.org/10.25532/opara-1565)

```sh
python -m pip install -r requirements.txt
curl -fL 'https://opara.zih.tu-dresden.de/server/api/core/bitstreams/f85d4d37-0417-455a-987f-7f5d7d3d25a1/content' -o /tmp/dlw.xlsx
python audit.py /tmp/dlw.xlsx > /tmp/dlw-result.json
cmp result.json /tmp/dlw-result.json
python crosscheck.py /tmp/dlw.xlsx result.json
```
