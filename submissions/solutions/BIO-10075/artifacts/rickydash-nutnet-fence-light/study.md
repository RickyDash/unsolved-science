# Does an early light measurement improve a fifth-year forecast of grassland plant richness?

Across 40 grasslands, adding early ground light to two plant censuses changed the mean absolute forecast error from **2.674 to 2.685 species** for the year-five difference between fenced and open fertilized plots. The light measurement improved forecasts at 20 sites and worsened them at 20. A direct forecast of equal richness in the two treatments had an error of 2.663 species. The target was the difference between two 1 m² quadrat counts, with whole sites held out of fitting.

## Field question

Borer et al. found that fencing effects on ground light and plant richness covaried when both were measured in the third treatment year at 29 grassland sites. The measurements came from a randomized block experiment with full-nutrient and ambient treatments inside and outside herbivore exclosures. The relationship was apparent across nutrient treatments. [Borer et al., Figure 3 and Extended Data Figure 2](https://doi.org/10.1038/nature13144)

Niu et al. later archived plot observations for 70 grasslands. Their analyses model temporal nutrient-addition effects in the presence and absence of herbivores, including how same-year nutrient effects on light and richness relate to one another. Their public code estimates these relationships within early and late stages. Here, the plot contrast is fencing within full nutrient addition. The prediction uses only baseline and first-year measurements from the held-out site. The question, fifth-year target, forecasts, later-cohort check and prospective margin were fixed before scoring outcomes. [Niu et al., version 1](https://doi.org/10.6084/m9.figshare.34005066.v1) · [Registered plan](https://github.com/RickyDash/unsolved-science/blob/ba16ccca7e0408e66764d7cd8de3de6bae645639/research-handoff/checks/nutnet-fence-light-plan.md)

## Repeated plot pairs

For each experimental block, we linked the same fenced and open full-nutrient plots at baseline, year one and year five. Each census records plant richness in a permanent quadrat. At baseline and year one, the archive also records the ground-to-above-canopy fraction of photosynthetically active radiation. An early light change of +10 percentage points means the fenced-minus-open light gap rose by 0.10 between those two surveys. The fifth-year light reading does not enter either forecast.

Of 232 candidate blocks, 56 lacked a required treatment or visit, four lacked eligible richness and 47 lacked usable early light after the preceding exclusions. The remaining 125 pairs spanned 40 sites in nine countries. The first treatment seasons ranged from 2008 to 2019 and the fifth-year censuses from 2012 to 2023. Twenty-four sites were in North America, nine in Australia, four in Europe, two in South America and one in Asia. The observed fifth-year richness gap averaged −1.045 species when sites received equal weight. [Field pairs](input/pairs.csv) · [Coverage](input/coverage.json)

We forecast the fenced-minus-open richness gap. The richness-only model uses the baseline and first-year gaps. The augmented model also uses the first-year change in the light gap. We fitted each linear model on the other sites, weighted each training site equally, and evaluated each on the same withheld pairs. The two additional benchmarks carry the first-year richness gap forward or use a gap of zero. Positive gain below means that measuring light lowered error.

| Held-out test | Sites / pairs | Richness-only MAE | With early light | Gain from light | Sites improved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Year 5, primary | 40 / 125 | 2.6743 | 2.6845 | −0.0102 | 20 |
| Year 3 | 39 / 122 | 2.9724 | 2.9635 | +0.0089 | 22 |
| Year 7 | 27 / 83 | 2.5188 | 2.4367 | +0.0821 | 13 |
| Year 5, later starts with earlier training data only | 10 / 33 | 3.4672 | 3.5367 | −0.0695 | 5 |

The primary zero-gap and carry-forward forecasts scored 2.6625 and 3.3383 species, respectively. With equal weight per block, the two fitted forecasts scored 2.6971 and 2.7017. The middle half of site-specific gains ranged from −0.124 to +0.185 species. A few sites can have larger errors, and the durations contain different complete-case cohorts. [Site errors](results/site_errors.csv) · [All scores](results/scores.json)

For the chronological comparison, we predicted each site whose first treatment year was 2015 or later using only sites whose fifth-year data preceded that first year. This left 22 to 30 training sites for each held-out site. The primary geographic cross-validation allows later calendar years in training. The chronological check better represents the information that could have been available when a later site made its forecast.

In the fitted historical model, a 10-percentage-point increase in the light contrast corresponded to +0.169 species in the predicted year-five gap at fixed baseline and first-year richness contrasts. Any benefit for prediction must also transfer to other sites. The early light measurement supplied little average improvement under these particular models and horizons.

## Interpretation

Fencing changes access by herbivores. The recorded light is a post-treatment measurement that may reflect canopy structure, biomass, grazing and weather. Without an independent manipulation of light, this comparison cannot attribute a fence response to light or estimate a direct causal effect. A German field experiment independently manipulated understory light and grazing and addressed that mechanism directly. Differences in richness can also reflect detectability, species arrivals or losses. Results are conditional on both study-arm plots and their light readings being available, and on the linear forecast forms. [Independent light experiment](https://doi.org/10.1038/s41586-022-05383-9)

## Reproduction and independent check

Run from this folder with Python 3.12 and the NumPy version in `requirements.txt`. The first command works with the included data. The other commands reproduce the cohort from the author file and refit the comparison independently.

```sh
python analyze.py input/pairs.csv /tmp/nutnet-light-scores
curl -fL 'https://ndownloader.figshare.com/files/69387693' -o /tmp/nutnet-field.csv
python extract.py /tmp/nutnet-light-input --source /tmp/nutnet-field.csv
cmp input/pairs.csv /tmp/nutnet-light-input/pairs.csv
python verify.py /tmp/nutnet-field.csv
python -m unittest -v test_prospective
```

Two downloads matched the publisher’s MD5 and the pinned SHA-256. The fresh source replay reproduced both input files and the three analysis files byte for byte. A separate SQL selection and a 45-digit decimal solver agreed on 330 matched block-by-horizon records, 1,452 block forecasts, 464 site-specific model errors and all seven frozen coefficients. Forecast checks include the later-start training cutoff. The largest numerical difference was below 9 × 10⁻¹⁵. [Independent check](results/independent.json) · [Sources and attribution](sources.json) · [Prior-art checks](prior-art.json)

## Prospective field test

The separate, preregistered prediction is that early light will reduce equally site-weighted year-five MAE by at least 0.25 species at eight or more new grasslands using the frozen forecasts. This archived evaluation missed that margin. A complete future trial below the margin falsifies the prospective prediction. Missing registered plots, missing early measurements or inadequate site coverage make it inconclusive. [Protocol](protocol.md)

Register each site, three or more matched blocks, both plot IDs, the calendar and census procedures before follow-up. The field scorer reads two CSVs and the frozen coefficients. Preserve the usual 1 m² peak-biomass census and ground-to-incident light definitions in the registration.

| CSV | Columns |
| --- | --- |
| Registration | `site,block,baseline_year,open_plot,fenced_plot` |
| Field visits | `site,block,plot,year,year_trt,trt,rich,proportion_par` |

Use `NPK` and `NPK+Fence` in `trt` and 0, 1 and 5 in `year_trt`. Final-year light can be blank. Run `python prospective.py registration.csv visits.csv`. Four scorer tests use constructed records to exercise coverage and both possible decisions. [Field scorer](prospective.py)
