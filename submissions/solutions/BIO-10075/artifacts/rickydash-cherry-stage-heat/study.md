# Can Seattle cherry-bud heat requirements predict peak bloom in Washington, D.C.?

From the National Park Service's green-bud announcement, Seattle's published heat requirement located Tidal Basin peak bloom with a mean absolute error of **1.67 days** across nine springs (2018–2026) when supplied with the temperatures that actually followed. At the time of the announcement, substituting weather from the 13 historical training seasons gave **6.78 days** of error. The local rule of waiting 27 days gave **8.00 days**. The archive supports an external check of a published rule under a different field protocol. It contains one test season after the Seattle paper's June 2025 publication. [Pre-scoring protocol](https://github.com/RickyDash/unsolved-science/blob/a0ab0fca0e54706706ae818e8eb843f038f74b74/research-handoff/checks/cherry-stage-heat-plan.md) · [Published Seattle field study](https://doi.org/10.1002/ppp3.70037) · [D.C. field dates](https://www.nps.gov/subjects/cherryblossom/bloom-watch.htm)

## Observations and rules

Maust and colleagues estimated the heat between stages on 61 Somei-yoshino cherry trees on the University of Washington campus during 2018–2024. Observers recorded the **first appearance** of each intermediate stage on a tree and peak at approximately 70% of its flowers open. Table 2 reports mean stage increments above 2.8 °C. Summing the successive printed increments gives the remaining budgets below. In D.C., NPS announces a stage when **70% of the Tidal Basin buds** have reached it. NPS supplies one peak per year for this population. Neither individual-tree dates nor the fraction of flowers open each day are available in its table. [Seattle methods and Table 2](https://doi.org/10.1002/ppp3.70037) · [NPS stage definitions](https://www.nps.gov/subjects/cherryblossom/bloom-watch.htm)

The separate NPS legacy table fixes training to 2004–2016. All 78 stage dates in that table agree with the current page. For each landmark, the local calendar rule uses the median duration to peak in those 13 years. The local thermal rule uses their median accumulated heat. We froze the rules before scoring the later outcomes. The heat gained in a full day is the larger of zero and the daily mean temperature minus 2.8 °C, with the daily mean halfway between the maximum and minimum. Starting the day after the landmark, we predict the first date the remaining budget is reached. For the estimate possible at the announcement, we start each of the 13 training-year temperature sequences at the target month and day, then take the median predicted duration. No post-announcement temperatures enter that estimate. Both it and the fixed calendar rule are retrospective simulations. [Legacy NPS table](https://www.nps.gov/featurecontent/cherryblossom/bloom-watch.html) · [Frozen design](protocol.md)

Reagan National Airport station USW00013743 is about 4.13 km from the field site. The by-station file available for this analysis ended in February 2025. It supplies the complete 2004–2024 springs. NOAA's annual TMAX and TMIN files supply 2025 and 2026 from the same station. The 2,766 days from February through May in each season, 5,532 temperature readings in total, include both extremes with blank quality flags. Airport measurements approximate thermal exposure at the trees. The source inventory gives the exact releases, file sizes, units and checksums. [Station choice in the earlier D.C. study](https://doi.org/10.1371/journal.pone.0027439) · [NOAA archive](https://registry.opendata.aws/noaa-ghcn/) · [Source inventory](sources.json)

## Nine seasons with a common field definition

All error columns are mean absolute date error in days. Local and Seattle budgets are degree-days above 2.8 °C. The two recorded-weather columns use future measurements. The last two use historical weather only. All five rows within a year share a peak date.

| D.C. starting stage | Seattle budget | Local budget | Local calendar error | Seattle, recorded weather | Local, recorded weather | Seattle, historical weather | Local, historical weather |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Green buds | 145.7 | 174.45 | 8.00 | 1.67 | 1.78 | 6.78 | 8.11 |
| Florets visible | 106.3 | 115.35 | 3.67 | 1.00 | 0.89 | 3.78 | 4.78 |
| Floret extension | 84.1 | 88.05 | 1.89 | 0.67 | 1.00 | 3.56 | 4.22 |
| Peduncle elongation | 50.4 | 63.10 | 2.22 | 0.89 | 0.89 | 2.44 | 3.22 |
| Puffy white | 10.8 | 39.35 | 1.56 | 1.56 | 1.33 | 1.33 | 3.22 |

From green buds the Seattle rule supplied with recorded temperatures was early by 0.78 days on average. Its mean absolute error improvement over the calendar rule was 6.33 days. Year-specific gains ranged from −3 to +12 days. Leaving out each year in turn gave a mean gain from 5.63 to 7.50 days. Crediting the full announcement day changed the Seattle error to 1.89 days and local thermal error to 1.56. The locally fitted budget also performed well with known temperatures. With only earlier weather available, the Seattle rule improved on the calendar by 1.22 days on average. The holdout compares model dates with public field dates. Actual NPS-issued forecast errors and effects of climate change require other measurements. [All year and stage estimates](results/field-hindcasts.csv) · [Scores and sensitivity calculations](results/scores.json)

Only 2019 and 2026 met the registered cool-week criterion after green buds. Their mean errors with Seattle recorded weather, Seattle historical weather and the calendar rule were 3.50, 5.50 and 6.00 days. In the seven other years they were 1.14, 7.14 and 8.57 days. Weather over the following week determined the cool grouping. Two seasons are too few to estimate a dependable response to cold. In 2026, the only full season after publication, green buds were announced March 11 and peak was March 26. Seattle with recorded weather was four days late, historical weather eight days late, and the calendar twelve days late. [Year-specific inputs and estimates](results/field-hindcasts.csv)

A freeze in 2017 killed many blossoms. NPS used surviving blossoms as the denominator for puffy white and peak that year. From green buds the Seattle estimate with recorded weather matched the reported March 25 peak. Adding 2017 yields Seattle errors of 1.50 days using recorded weather and 6.20 days using historical weather, with 7.40 days for the calendar rule. The nine-season estimate above uses the ordinary denominator. [NPS freeze annotation](https://www.nps.gov/subjects/cherryblossom/bloom-watch.htm) · [EPA technical documentation](https://www.epa.gov/system/files/documents/2024-05/cherry-blossoms_documentation.pdf)

At puffy white, 10.8 degree-days gave an early date in eight of nine seasons and matched the date in one. Its mean signed error was −1.56 days, while the fixed five-day calendar rule had a signed error of +1.56 days. Starting a fixed nonnegative heat sum earlier can only preserve or advance its crossing date. Earlier starting dates alone could therefore give no improvement against these nine population peaks. Geography, bud-stage definition, local exposure and aggregation all differ between the sites. The archive cannot separate their contributions. [Seasonal comparisons](results/field-hindcasts.csv)

## Independent verification and replay

An independent implementation parsed both NPS tables with pandas and lxml, derived the Seattle budgets from the cumulative column and used prefix sums and binary search to recover the threshold dates. It reproduced all 350 method durations and 420 summary error or bias values. The Regional Climate Centers' ACIS service distributed the same station readings at whole-degree Fahrenheit precision. All 5,532 values agreed after rounding, with a maximum difference of 0.26 °F. Using the ACIS values changed none of the 50 Seattle threshold crossings with recorded weather. Both distributions describe one weather station and both NPS tables record the same field series. [Independent report](results/independent.json) · [NOAA Regional Climate Centers ACIS](https://www.rcc-acis.org/)

Run these commands from the study directory with Python 3.12 and the versions in requirements.txt. The primary calculation, source check and prospective scorer use the standard library. The independent calculation requires NumPy, pandas and lxml. DuckDB is needed for the optional NOAA source rebuild.

```sh
python verify_sources.py
python analyze.py input /tmp/cherry-stage-replay
python independent.py input /tmp/cherry-stage-replay /tmp/cherry-stage-replay/independent.json
diff -r results /tmp/cherry-stage-replay
python check_prospective.py
```

To reconstruct the station extract, run the commands below. The script checks all 33 original object hashes before selecting the station and dates. Updated source objects may cease to match the registered version. The exact analysis extract remains in this branch.

```sh
python prepare_weather.py /tmp/cherry-noaa /tmp/cherry-weather.csv.gz --download
python -c "import gzip; assert gzip.open('/tmp/cherry-weather.csv.gz','rb').read() == gzip.open('input/ghcn-daily.csv.gz','rb').read()"
```

## Prospective field test, awaiting observations

The registered hypothesis is that beginning the published 10.8 degree-day rule at first puffy white will reduce tree-level mean absolute peak-date error by at least one day, with positive improvement in at least 75% of new gardens, compared with starting at 70% puffy white on the same tree. D.C.'s early puffy-white predictions make this a stringent test. Its population-stage record cannot supply the paired times on individual trees.

Register at least four gardens outside the source and target studies, with at least ten of the same individually identified Yoshino trees in each of two or more full seasons per garden. Fix the tree-season roster before bloom. Survey marked buds daily on each tree for both starts and the same 70%-open endpoint. Record local daily extrema through both predicted crossings. The scorer weights trees equally within garden-season, seasons within garden and gardens overall. A complete series failing either quantitative condition falsifies the prediction. Missing paired observations, missing temperatures needed for a crossing or insufficient replication yield an inconclusive result. External registration and field logs establish enrollment, full-season observation and protocol compliance. No prospective observations have been submitted.

Run `python prospective.py roster.csv landmarks.csv weather.csv`. The roster has `garden,tree,year`, with year defined by the first puffy-white date. The field file has those same columns plus ISO dates `first_puffy,puffy70,peak70`. The weather file has `garden,date,tmin_c,tmax_c`. Include every enrolled tree-season. The synthetic checks cover both decision boundaries, nesting, missing and duplicated records and missing weather. [Registered prediction](protocol.md) · [Scoring program](prospective.py) · [Prior-art checks](prior-art.json)
