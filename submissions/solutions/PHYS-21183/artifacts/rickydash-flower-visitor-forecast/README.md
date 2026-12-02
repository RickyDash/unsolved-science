# Which visitor will be recorded on a flowering plant next year?

Eight field studies had sites with three consecutive years of dated observations in the Schwarz et al. archive. Across 21,106 records in the last year of each three-year window, the visitor distribution learned for the same plant over the preceding two years scored **4.921 bits per record**, compared with **5.326** for the site's distribution in the same calendar month. The plant model scored better in each of the eight studies. For the more specific comparison within a month, including plant identity improved the study-balanced score by **0.137 bits** with the primary smoothing setting. That improvement reversed with weaker smoothing.

## Scope and field sources

Godfray and May asked what attributes of ecological communities can be predicted. An upstream audit demonstrated how a fixed simulated trajectory can reward replay and proposed a defined target, forecast horizon, proper scoring rule and scoring on unseen outcomes. Here the target is the recorded visitor label for an encounter in a specified site, year, month and plant. Model inputs are restricted to the previous two years at that site plus the plant and month for the target encounter. The split uses public archives and is retrospective. [Catalog source](https://doi.org/10.1186/1741-7007-12-22) · [Upstream PR #3561](https://github.com/Okidoki9903/unsolved-science/pull/3561)

Schwarz et al. studied how temporal aggregation changes network structure. The original field studies describe turnover, persistence and other ecological processes. This comparison instead scores conditional probabilities for later recorded visitors on a common time-ordered protocol. Fields come from their harmonized database to preserve comparable dates, site keys and archive-specific plant and visitor codes. The data are CC0. [Schwarz et al., Oikos](https://doi.org/10.1111/oik.07303) · [Versioned Dryad data](https://doi.org/10.5061/dryad.qz612jmbp)

The table gives test counts and the change in log loss when a plant is added to the month-specific model. A positive number is an improvement. Author credit and available original data references follow the contributor workbook in the archive.

| Field study | Test site-years | Test records | Improvement in bits | Original study and field data |
| --- | ---: | ---: | ---: | --- |
| Alarcón et al., California | 1 | 1,089 | +0.582 | [Oikos](https://doi.org/10.1111/j.0030-1299.2008.16987.x) |
| CaraDonna et al., Colorado | 1 | 2,865 | +0.102 | [Ecology Letters](https://doi.org/10.1111/ele.12740) · [Field archive](https://doi.org/10.6073/pasta/27dc02fe1655e3896f20326fed5cb95f) |
| Chacoff et al., Argentina | 4 | 5,939 | +0.221 | [Sampling completeness](https://doi.org/10.1111/j.1365-2656.2011.01883.x) · [Interaction persistence](https://doi.org/10.1002/ecy.2063) · [Field archive](https://doi.org/10.5061/dryad.8cz8w9gm1) |
| Fang and Huang, China | 1 | 1,904 | +0.056 | [Integrative Zoology](https://doi.org/10.1111/1749-4877.12190) |
| MacLeod et al., USA | 2 | 4,228 | +0.175 | [Ecology](https://doi.org/10.1002/ecy.1574) |
| Petanidou et al., Greece | 3 | 3,671 | +0.153 | [Field thesis](https://doi.org/10.12681/eadd/10184) · [Ecology Letters](https://doi.org/10.1111/j.1461-0248.2008.01170.x) · [Acta Oecologica](https://doi.org/10.1016/j.actao.2014.06.001) |
| Resasco, Colorado | 1 | 1,016 | −0.212 | [Contributor record, archived as ResascoYY](https://doi.org/10.5061/dryad.qz612jmbp) · [Related five-year field study](https://doi.org/10.1002/ecy.3359) |
| MacLeod et al., WinfreeYYb, USA | 3 | 394 | +0.021 | [Journal of Applied Ecology](https://doi.org/10.1111/1365-2664.13543) · [Field archive](https://doi.org/10.5061/dryad.gf1vhhmjv) |

## Forecast and scoring

1. Read positive-frequency rows of the distributed CSV. Use the archive's study, harmonized site (`sSite`), plant (`lower`), visitor (`higher`) and date (`cdate`). Treat taxon labels as study-specific. Dates in three southern-hemisphere studies were shifted by 182 days by the compilers. The relevant Argentinean seasons are therefore labeled by standardized year and month. Nearby plots were also pooled in some studies. The distributed table has 150,914 rows, including one zero-frequency row, before this analysis's filters.
2. Require at least four distinct recorded dates spanning at least two months in each of three consecutive years at a site. Fit on the first two years and score the third. Slide the three-year window for longer series. All ten eligible study-site units are used, giving 16 test site-years. The archive reports the smallest meaningful assemblage grain as day, week or month, depending on the protocol. We condition on month throughout. Eligibility defines the evaluation sample using the observed sampling schedule.
3. In the primary analysis count one archived row as one recorded interaction. The archive's `freq` can count repeated visits by the same individual. A separate sensitivity weights each row by `freq` during both fitting and scoring.
4. Define the named visitor vocabulary from training years alone. Estimate the probability of the single outcome “visitor absent from both training years” using the fraction of records in the second training year whose visitor was absent in the first, with a half-count at each binary outcome. This is a shared approximation based on one year of prior coverage. Each model assigns the same mass to that outcome, and the remaining mass to named earlier visitors. The archive contains 1,739 primary test records (8.24%) from unseen visitors. The score measures novelty at this grouped resolution. The unseen labels never enter training.
5. Among known visitors, use a site-wide distribution proportional to the counts plus half a count per taxon. Smooth month counts toward the site distribution by adding 20 records allocated according to those site probabilities. Smooth plant counts in the same way toward the site. For the plant-by-month model, smooth counts for that combination toward the monthly distribution. Thus a new plant-month combination receives the monthly forecast exactly. Of the 21,106 test records, 1,956 had no prior observation for that plant-month, including 558 with a plant absent from both training years.
6. Score the negative base-two log probability assigned to the recorded category. Lower is better. Average across records within each site-year, equally across test years within a site, equally across sites within a study, and then equally across the eight studies. This weighting limits the influence of prolific observers or long studies. Each forecast is frozen for the whole target year. No held-out visitor identity, abundance, species list or later-in-year network is used to set probabilities.

| Model | Primary log loss in bits per record |
| --- | ---: |
| Site, pooled months and plants | 5.338 |
| Month within site, pooled plants | 5.326 |
| Plant within site, pooled months | **4.921** |
| Plant and month within site, shrunk toward the monthly distribution | 5.189 |

At 20 records of smoothing the plant-by-month model improved on the monthly distribution in 7/8 studies and 14/16 site-years. Deleting one study at a time gave improvements of 0.074 to 0.187 bits. This range describes sensitivity to individual studies. With 5 or 100 records of smoothing the respective improvements were −0.077 and +0.183 bits. Frequency weighting at 20 gave +0.088 bits over 53,721 visits. The plant model pooling months beat the month model pooling plants in all eight studies under each of these variants. [All fold scores and sensitivities](results.json)

## Interpretation

The scores concern the identity of an observed flower visitor, conditional on a plant and month supplied at prediction time. They do not estimate visit volume, the existence of an unobserved interaction, pollen deposition or seed production. A plant-specific history can reflect habitat, local abundance, observer effort, floral phenology and taxonomy as well as visitor preference. This comparison does not separate those mechanisms. Sampling effort, identification and the mix of plants surveyed vary across studies. Several studies have a single test year and successive windows share observations. The 21,106 records are not independent ecological replicates. These public data provide a geographically replicated temporal hindcast with no species-label or parameter transfer across regions.

## Reproduce

Use Python 3.12 in this directory. The script checks the 19 MB CSV against its published SHA-256 before fitting the models. The ZIP's packaging timestamps can change independently.

```sh
python -m pip install -r requirements.txt
curl -fLsS 'https://datadryad.org/api/v2/versions/76211/download' -o schwarz.zip
python forecast.py schwarz.zip > rerun.json
cmp rerun.json results.json
```

The source record for the CSV has SHA-256 `9a9d865501d80312b0d856cc023956020fb99f744dba2b6c3192aa1540e20a3f`. The original-study citation workbook in the same ZIP has SHA-256 `4559b01a97cfa6b15c8e430078d45460ee70a3d2abb88bbd66305436cebf384c`. [Dryad file list](https://datadryad.org/api/v2/versions/76211/files)
