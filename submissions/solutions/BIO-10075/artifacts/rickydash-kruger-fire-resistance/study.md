# Does a 2 m onset predict which savanna stems retain living aboveground tissue after fire?

In 31 dry-season fires at South Africa’s Kruger National Park, allowing the probability of stem persistence to change across the full measured height range gave a mean held-out Brier score of **0.11798**. A forecast with a flat probability up to 2 m scored **0.13447**. Lower scores indicate smaller probability errors. The continuous forecast performed better in 28 fires. These were forecasts for a whole fire omitted from fitting, with the same weight for each fire.

## Which claim travels between the two field studies?

At Lamto, Côte d’Ivoire, N’Dri and colleagues tracked sub-adults across six annual fires. They identified approximately 2 m as the height at which the fitted probability of resisting mid- and late-dry-season fires began to rise. In early-dry-season fires they identified approximately 1 m. The authors used a separate criterion for recruitment. Figure 5 includes successive fires, and the trees tagged at the initial census ranged from 0.50 to 2.54 m. [Lamto study, especially Figure 5 and sections 2.3 and 3](https://doi.org/10.1111/1365-2664.14149)

This analysis asks what happens to forecasts in another reserve if a model suppresses all variation with height below the proposed onset. Both the intercept and slope are estimated from Kruger training fires. The 2 m forecast can assign an appreciable probability of persistence below 2 m. The authors at Lamto gave a visual interpretation of a fitted curve. A perfectly flat segment is our operational version of that interpretation. The original Lamto probabilities are not inputs to this analysis. [Design frozen before scoring Kruger fates](https://github.com/RickyDash/unsolved-science/blob/4bf6751cefb12ee248e9b0862dd660124330019f/research-handoff/checks/kruger-stem-height-plan.md)

## Field cohort and forecasts

Ongole and colleagues deposited processed records for trees in two Kruger fire experiments. Plot-scale assessments took place in the following growing season. They classified complete loss of aboveground height as topkill, including basal resprouters. Their landscape-scale experiment assessed collapse a few weeks after fire and was excluded. We linked the plot-scale tree table to the fire table by fire ID and retained records with concordant dry-season labels. The outcome is retention of some original aboveground stem. A plant that retains only living roots or basal regrowth can survive topkill. [Versioned data, methods and author code](https://doi.org/10.5281/zenodo.23915836)

The primary cohort contains 2,860 observations of 38 species. Twelve fires and 1,051 records came from Pretoriuskop, ten fires and 837 records from Satara, and nine fires and 972 records from Skukuza. The number of eligible records per fire ranged from 2 to 152. Both training and scoring give equal total weight to each fire. The four forecasts use an intercept alone, a nonnegative slope on log height, or a nonnegative slope on the positive part of log(height / onset) for an onset of 1 or 2 m. The frozen design specifies the small slope penalty and eligibility rules. [Design](protocol.md) · [Field records used](input/records.csv)

| Height model | Mean Brier, equal fire weight | Mean Brier, equal observation weight |
| --- | ---: | ---: |
| Height-free | 0.13096 | 0.12006 |
| Continuous log height | **0.11798** | **0.10099** |
| Rise above 1 m | 0.12038 | 0.10129 |
| Rise above 2 m | 0.13447 | 0.11452 |

The paired improvement from continuous height over the 2 m model averaged **0.01650**. Its median was 0.01496, and its middle half spanned 0.00316 to 0.02560. The 2 m model scored worse than the height-free forecast when fires received equal weight, and better when observations received equal weight. In a second test that omitted entire landscapes during training, the continuous model’s average improvement was 0.01690. Extending the upper height limit to 3.5 m gave 3,253 records and an improvement of 0.01258. [Per-fire results](results/fire_scores.csv) · [Scores and coefficients](results/scores.json)

| Original stem height | Stems retaining some aboveground height | Observed fraction |
| --- | ---: | ---: |
| 0.50 to under 1 m | 25 / 1,150 | 2.17% |
| 1 to under 2 m | 230 / 1,429 | 16.10% |
| 2 to 2.54 m inclusive | 140 / 281 | 49.82% |

These are pooled observations. The cohorts at each height can differ in species, fire history and growing conditions. The historical literature already documents a height effect and species-specific topkill in Kruger, including estimates at 2 m. Ongole and colleagues also modeled height, season, fire intensity and elephant damage. This result quantifies the forecast cost of imposing an externally proposed onset and supplies the error for each held-out fire. [Original Kruger analysis](https://doi.org/10.1111/j.1365-2745.2012.02026.x) · [Subsequent Kruger archive and analysis](https://doi.org/10.5281/zenodo.23915836)

## Limits of interpretation

The processed data group dry-season months together. Exact fire dates, stable individual tree or plot identifiers, and pre-fire resprout histories are unavailable for the selected records. Fires could therefore share plots or histories. Leaving out landscapes checks a broader spatial transfer, but there are only three landscapes in one park. The 281 records at or above 2 m give limited support for fitting a slope above that height in the original range. Species composition, rounding of original heights and the mixed season can change model performance. The outcome captures a single recorded event per row. None of these comparisons locates a physiological changepoint, estimates the causal effect of growing taller, or evaluates the six-year probability of recruitment at Lamto.

## Independently reproducible comparison

From this folder, run the commands below with Python 3.12 and the versions in `requirements.txt`. The first command scores the included data offline. The remaining commands rebuild the field cohort, replay the comparison and check it using a separate SQL selection and an independent logistic solver.

```sh
python analyze.py input/records.csv /tmp/kruger-offline
curl -fL 'https://zenodo.org/api/records/23915836/files/data.zip/content' -o /tmp/kruger-data.zip
python extract.py /tmp/kruger-records.csv --zip /tmp/kruger-data.zip
cmp input/records.csv /tmp/kruger-records.csv
python analyze.py /tmp/kruger-records.csv /tmp/kruger-replay
python verify.py /tmp/kruger-data.zip
python -m unittest -v test_prospective
```

Two public downloads matched the archived MD5 and pinned SHA-256. A fresh extraction and fit reproduced the input and all three analysis outputs byte for byte in the pinned environment. The independent solver reconciled 3,253 source rows, 11,440 primary forecasts, 372 per-fire model scores and the two frozen forecasts’ coefficients. The maximum held-out probability difference was below 5 × 10⁻⁹. [Checks](results/independent.json) · [Source versions and attribution](sources.json) · [Prior art and search limits](prior-art.json)

## Prediction for future field measurements

For late-dry-season fires in at least three other African savanna reserves, predict that the fixed continuous Kruger forecast will improve the equally reserve-weighted Brier score by at least 0.005 relative to the fixed 2 m forecast. A fully observed eligible trial with a smaller improvement falsifies this prediction. Incomplete follow-up or insufficient coverage makes the trial inconclusive. The field prediction and its margin were recorded before the Kruger outcomes were scored. No observations from the prospective trial are used here. [Registered field protocol](protocol.md)

The scorer accepts three CSVs in the order `python prospective.py events.csv registration.csv followup.csv`.

| File | Required columns |
| --- | --- |
| Events | `reserve,fire,fire_date,late_start,late_end` |
| Registration | `reserve,fire,tag,height_m,height_date` |
| Follow-up | `reserve,fire,tag,visit,following_growing_season,exposed,stem_status,basal_regrowth` |

Use ISO dates and the registered local late-dry-season window for each reserve. Use `yes` or `no` for the season, exposure and basal-regrowth indicators and `persisted` or `topkilled` for known original-stem fates. Register the sites, field procedures and tagged stems before ascertainment. The scorer reads the frozen coefficients from `results/scores.json` and weights the eligible reserves equally. [Scorer](prospective.py)
