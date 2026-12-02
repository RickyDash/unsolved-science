# A one-day clover visitor count as an indicator of seed production

In 21 Viennese greenspaces, a model using visits per flowering head had higher held-out error for seeds per head than a species-specific training mean. The comparison is a check of whether one short survey can stand in for a functional outcome. It uses a separate city, plants and protocol from the British allotment study.

## Field observations

Kanduth et al. observed co-occurring red clover (*Trifolium pratense*) and white clover (*T. repens*) in one 1 m² plot per site in June–July 2018. Six 15-minute observation bouts in one day represented each site. Developed seeds per head were estimated from three at least two-thirds-withered heads per species, using ten sampled florets per head and flower counts. Heads came from the plot or its immediate surroundings. Thus the seeds reflect earlier visits and conditions. The habitat models in the original paper address relationships with local resources and green area. The comparison here evaluates the accuracy of a one-day visit measure for a site omitted from calibration. [Primary paper](https://doi.org/10.1111/njb.03005) · [Data and protocol](https://doi.org/10.5061/dryad.z34tmpgcf)

## Held-out comparison

For each species and held-out site, fit an intercept and one slope by least squares to the other 20 sites. Use log(1 + visits per head per hour) as the primary predictor. Compare predictions with the mean seeds per head in the same training sites. Apply the identical split to total daily plot visits and to the number of open flower heads. Each site contributes one error per species. Primary error is root mean squared error (RMSE), in seeds per head. Skill is one minus the ratio of model to baseline mean squared error. Negative values mean the observation-based model predicted less accurately than the training mean.

| Predictor | Red clover RMSE | White clover RMSE |
| --- | ---: | ---: |
| Training mean | 13.18 | 20.03 |
| Visits per head per hour | 13.77 | 21.07 |
| Total daily plot visits | 13.83 | 21.10 |
| Open flower heads | 13.62 | 20.22 |

Primary prediction skill was −0.092 for red and −0.107 for white clover. Omitting any one site and repeating the entire cross-validation gave skill ranges of −0.122 to −0.014 and −0.134 to −0.070, respectively. The ranges are influence diagnostics. There are 21 distinct locations. Uncertainties for the two species are related because they share the same sites.

## Interpretation and reproduction

The result is specific to the simple calibration, one city, one summer and a brief observation window. Seed development also depends on compatibility, resources, prior visitation and weather. The observations provide neither a pollen-exclusion treatment nor a matched allotment–park contrast. A repeated visit survey covering the receptive period of marked flowers would test a different question.

The archive is CC0. The script checks the workbook member's SHA-256 before reading it. From this directory, use the following commands with Python 3.12.

```sh
python -m pip install -r requirements.txt
curl -fLsS https://datadryad.org/api/v2/versions/102050/download -o vienna.zip
python clover.py vienna.zip > rerun.json
diff -u results.json rerun.json
```
