# Did Hurricane Hugo’s tree-mortality forecasts transfer to Hurricane María?

Among 1,385 tagged nonpalm trees in Puerto Rico’s Luquillo Forest Dynamics Plot, retaining separate Hugo mortality probabilities for broken and uprooted trees improved the forecast of death at the later María census. The equally injury-weighted Brier score fell from **0.23320** for the pooled Hugo rate to **0.20941** for the two injury-specific rates. The gain was **0.02380**, or 10.2% of the pooled score. Both historical probabilities exceeded the observed proportion dead by the later census. [Registered analysis](protocol.md) · [Individual forecasts](results/primary-forecasts.csv)

## Historical risks and later outcomes

Uriarte, Thompson and Zimmerman used observations after Hugo in 1989 to anticipate delayed mortality after María in 2017. In their Supplementary Table 8, 115 of 384 broken stems and 213 of 384 uprooted stems were dead at the 1995–1996 remeasurement. The authors summarized these risks as 30% and 55%. We fixed the predictions at the unrounded fractions. Pooling the two equally numerous historical classes gives a risk of 328/768 (42.71%). Hugo’s assessment ran in 1990–1991. The authors refer to approximately five years of follow-up. [Original forecast](https://doi.org/10.1038/s41467-019-09319-2) · [Original counts, Table 8](https://pmc-oa-opendata.s3.amazonaws.com/PMC6433954.1/41467_2019_9319_MOESM1_ESM.pdf)

Brown et al. released measurements of tree damage, neighborhood conditions and later vital status at the same 16 ha plot. Their 2026 paper already reports within-María damage effects and lists mortality by species and damage category in Supplementary Table S2. The distinct question here is whether the two absolute risks published seven years earlier forecast a later tagged tree’s fate more accurately than their common historical mean. All three probabilities came from Hugo. No parameter was fitted to María outcomes. [Later field study](https://doi.org/10.1111/nph.71621) · [Pinned data and code, version 2](https://doi.org/10.5281/zenodo.21023647) · [Prior-art record](prior-art.json)

| Injury recorded after María | Tags | Forecast mortality from Hugo | Later recorded deaths | Observed mortality | Observed minus forecast |
| --- | ---: | ---: | ---: | ---: | ---: |
| Broken stem | 1,108 | 29.95% | 212 | 19.13% | −10.81 percentage points |
| Uprooting | 277 | 55.47% | 140 | 50.54% | −4.93 percentage points |

The separated risks predicted 331.8 deaths among the broken trees and 153.6 among the uprooted trees. The observed risk difference between injury classes was 31.41 percentage points. The historical difference was 25.52 points. The ordering transferred in these absolute risks, while their levels ran high. Brown et al.'s conclusions about adjusted damage effects account for size, species and other conditions. Those estimates answer a different question from forecasting the absolute risk of the observed injury groups. [Source definitions](https://doi.org/10.5281/zenodo.21023647) · [All score components](results/scores.json)

## Cohort and score

Brown et al.'s primary candidate-tree file contains 4,089 unique nonpalm tags. We selected every tag with recorded diameter of at least 10 cm, a break or uprooting, and a recorded binary vital status at census 7. The initial assessment assigns each tree its most severe reported injury, giving uprooting priority when several kinds of injury coexist. The source defines a break as complete or partial stem breakage and uprooting as complete or partial unearthing of the root bole. Twenty-one species contributed eligible tags and 20 had both injury classes. We retained tags with missing relative growth in the primary score because the forecast only uses damage class. [Cohort and observed fates](input/maria-cohort.csv) · [Selection counts](input/coverage.json)

The Brier score is the mean squared difference between a forecast probability and the observed binary outcome (one for death). Smaller is better. The primary score gives each injury class half the weight, preserving the injury weights in the published Hugo counts. In the María cohort, breaks accounted for 80% of the tags. Giving each individual tree equal weight gave scores of 0.18362 for the injury-specific forecasts and 0.21946 for the pooled Hugo probability. A second common forecast weighted the two historical rates by the later injury mix, using damage counts alone. Its score was 0.19885, so retaining the individual injury information improved that comparison by 0.01523. The designs and future threshold were made public before the later outcomes were scored. [Dated protocol](https://github.com/RickyDash/unsolved-science/blob/756737b7febff5629a4ee41943c7b9bc003533bb/research-handoff/checks/luquillo-delayed-mortality-plan.md)

| Prespecified check | Trees | Equal-injury Brier gain over pooled Hugo |
| --- | ---: | ---: |
| Primary, observed census interval | 1,385 | +0.02380 |
| At least 4.5 years of follow-up | 546 | +0.02799 |
| Measured historical relative growth | 1,328 | +0.02618 |
| Include 41 additional unambiguous palm tags | 1,426 | +0.02605 |
| Constant-hazard adjustment, 4-year Hugo interval | 1,385 | +0.02279 |
| Constant-hazard adjustment, 5-year Hugo interval | 1,385 | +0.02196 |
| Constant-hazard adjustment, 6-year Hugo interval | 1,385 | +0.02152 |

Omitting one of the 21 species at a time gave primary gains from +0.01847 to +0.02857. This range measures sensitivity to species composition within the observed forest. For the palm check, unique new palm tags came from the authors' supplementary file. The primary nonpalm file defined all other tags. The supplement contains repeated identifiers and represents a different candidate filter, so replacing the primary file wholesale would change the cohort. [Sensitivity results and species counts](results/scores.json)

## Interpretation

The Hugo baseline and follow-up surveys spanned more than one season. The individual historical intervals are unavailable in Table 8. The later trees were followed for 3.69–4.93 years after their María damage assessment, averaging 4.29 years for breaks and 4.44 for uprootings. The primary score tests the published probabilities against the observed subsequent census. The three horizon checks use a constant hazard to rescale a probability to the recorded time for each tree. The archive supplies no exact five-year death time for the later tags. Shorter follow-up can explain some of the difference between forecast and observed mortality.

The historical table covers 24 study species and includes palms. The later primary release contains selected nonpalm trees that met the source study’s inclusion criteria. The archive can identify death of a tagged individual by census 7. A damaged main stem can die while the tree persists through a resprout. Damage classifications, anatomy, species mix, exposure and the intervening disturbances can differ between cohorts. The two storms share a site and could include some of the same individuals. One transfer between storms cannot establish how frequently the gain would recur in a different forest or attribute later deaths to wind damage. [Luquillo growth and resprouting study](https://doi.org/10.1073/pnas.2532451123) · [Historical storm comparison](https://doi.org/10.1038/s41467-019-09319-2)

## Prospective field prediction

In at least three separately registered tropical cyclones, with one prespecified forest site per event, the Hugo injury-specific risks will reduce the equally site- and injury-weighted five-year Brier score by at least **0.005** relative to the pooled Hugo risk. The threshold and protocol preceded the archived María comparison. Register living trees of at least 10 cm diameter within twelve months of each cyclone, with at least 30 tags of each injury class in each site. Follow every registered tree at 57–63 months after its baseline assessment and record original-stem and tagged-tree fates separately. A living attached basal resprout counts as a living tree. In a fully observed, eligible trial, a gain below 0.005 falsifies the prediction. Unascertained fates, incomplete coverage or missed dates make the trial inconclusive. The present archive provides one later storm and does not decide this prediction. [Registered protocol](protocol.md) · [Field scorer](prospective.py)

## Reproduce

Run from this artifact directory. The main score and the prospective tests need only Python's standard library. Source extraction also uses Poppler's `pdftotext`. The independent verifier uses PyMuPDF and SQLite.

```sh
python analyze.py input /tmp/luquillo-offline
python -m unittest test_prospective
python -m pip install -r requirements.txt
python extract.py /tmp/luquillo-source /tmp/luquillo-input
python analyze.py /tmp/luquillo-input /tmp/luquillo-replay
python verify.py /tmp/luquillo-source --output /tmp/luquillo-independent.json
```

The source replay checks both complete downloads by SHA-256 and the two data tables, metadata and three R files against their member digests. A separate PDF reader recovered the nine historical table cells from word coordinates. Independent SQL queries reconciled 1,426 tag records, all 1,385 primary tree forecasts, seven scoring scenarios and 21 species omissions. As an arithmetic cross-check, binary outcomes and equal weights imply an exact balanced gain of 971915/40845312 (0.0237950). [Source versions and attribution](sources.json) · [Independent checks](results/independent.json) · [Reproducibility manifest](repro.json)

For future data, the scorer takes a JSON registry with a `sites` list (`site,event,storm_date`) and a `trees` list (`site,tag,injury,baseline_date,dbh_cm`). The outcomes CSV uses `site,tag,followup_date,status`. Use ISO dates, injury `Break` or `Uprooting`, and status `alive`, `dead` or `unascertained`. Preserve separate stem observations in the field ledger.

```sh
python prospective.py trial-registry.json trial-fates.csv
```
