# Does branch hydraulic damage improve a forecast of canopy condition after drought?

Across ten southeastern Australian forest sites, forecasts using the drought-time canopy survey missed the follow-up survey by **14.36 percentage points** on average. Adding nearby branch measurements gave **14.49**. Simply carrying the first survey forward gave **13.18**. Each site's outcomes were hidden while fitting its two calibrated forecasts. The outcome is the share of a species' basal area represented by trees with completely brown or absent canopies at follow-up. [Held-site predictions](results/held-site.csv)

## What the field study measured

Losso and colleagues surveyed dominant woody species after reports of extensive dieback during the 2017–2020 drought in New South Wales and the Australian Capital Territory. At each site, they surveyed two to four circular plots about 30 m across. For stems above 5 cm diameter at breast height, a browning score of 0 meant no canopy remained and 1 meant the remaining canopy was wholly brown. The denominator is basal area, so large stems contribute more. The first survey generally took place in February–March 2020. Three species at two Northern Table Lands sites were measured in November 2019. The second survey was in November–December 2020, following renewed rainfall. [Losso et al., 2022](https://doi.org/10.1038/s41598-022-24833-y) · [Nolan et al., 2021](https://doi.org/10.1111/nph.17298)

The team also measured percentage loss of branch hydraulic conductivity (PLC) on trees near the plots. A high value indicates that sampled branches transported substantially less water than after flushing. Table S1 supplies 46 species-by-site rows from 15 sites. Of these, 22 rows from 18 species at ten sites have both canopy censuses and a drought-time PLC mean. Each mean covers two to ten sampled trees. Twenty other rows have both canopy measurements and no drought-time PLC. Four lack a later canopy percentage. Some of the visually surveyed trees and hydraulically sampled trees may differ. [Source data and attribution](sources.json) · [Extracted field table](input/field-table.csv)

The original paper already compared drought and recovery basal-area percentages across plots, related branch hydraulics to browning at each census and examined satellite observations and resprouting. This reanalysis asks what an extra set of branch measurements adds to a later *species-by-site* forecast when the initial visual survey is already available. The independent field crews and new drought episode proposed below would provide an external test. [Original analyses, Figs. 4–6](https://pmc.ncbi.nlm.nih.gov/articles/PMC9751299/) · [Prior-art checks](prior-art.json)

## Forecast comparison

For each of ten held sites, fit the canopy-only model using an intercept and initial dead-canopy percentage at the remaining nine sites. The augmented model adds mean drought-time PLC. Give each training site equal total weight, shared among its eligible species. Bound predictions to 0–100%. Average errors within each test site, then equally across sites. Both models use identical training and test rows. The persistence forecast simply repeats the original canopy percentage. [Scoring rules fixed before comparison](design.md) · [Analysis](analyze.py)

| Forecast | Mean absolute error | Root mean squared error |
| --- | ---: | ---: |
| Repeat the drought-time canopy survey | 13.18 | 20.52 |
| Calibrated canopy-only forecast | 14.36 | 20.32 |
| Calibrated canopy plus PLC | 14.49 | 20.40 |

All errors are in percentage points of dead-canopy basal area. The augmented model's absolute error was lower in seven held sites. The three increases were 1.28 points at Mud Hut Road, 3.26 at Eugowra Nature Reserve and 3.75 at Henry Bayly. The largest decrease was 3.61 at Mt Alexandra. Across the ten sites the net change was **+0.13 points**. Sequentially omitting one whole site and refitting the remaining nine-site comparison shifted that contrast between **−0.37 and +0.77**. These are sensitivity results for one drought episode. The ten training sets overlap. [Per-site scores and omission refits](results/scores.json)

![Differences in mean absolute error at ten held sites. Seven values are negative, three are positive, and the ten-site mean is just above zero.](site-errors.png)

Holding out whole geographic regions yielded errors of 14.25 for the canopy-only model and 15.05 for canopy plus PLC, still weighting sites equally. Only four regions are represented, and Greater Sydney contributed one eligible site. Giving all species-by-site rows equal weight during fitting and scoring changed the primary contrast to +0.44. Removing both Northern Table Lands sites changed it to +0.93. Bounding the predictions had no effect on the primary comparison. On rows with both canopy censuses, persistence error was 13.18 where PLC was measured and 12.32 where PLC was absent, using equal site weights within each subset. These subsets overlap in geography and differ in species composition. [Region-held forecasts](results/held-region.csv) · [Sensitivity and coverage](results/scores.json)

## What these data identify

The 0.13-point average is small enough that omitting a single site can change its sign. The field archive provides rounded site–species summaries, and some canopy means have large standard errors. It provides no individual crosswalk from a sampled branch to later tree fate. The source also describes replacing nonrecovering trees for later branch measurements. This analysis uses only the initial branch sample. Whole-tree death, resprouting pathways, loss of individual stems, and the causal effect of hydraulic damage require other measurements. The illustration of persistence is specific to the sampled damaged forests, drought and revisit interval. Geography, species, initial severity, and the choice of trees for branch sampling can all influence transport to another site. [Field methods and Table S1](https://doi.org/10.1038/s41598-022-24833-y)

## Prospective field prediction

In a separate drought episode, the canopy-only forecast will come within **2 percentage points** of the PLC-augmented forecast's site-balanced mean absolute error, or perform better. This margin was chosen as an operational threshold before scoring the archive. Register at least ten new sites in southeastern Australian native forests from an independent episode. At each site, register fixed plots, complete species-by-site identifiers and the baseline sampling schedule. At the initial visit, census the dominant species on the plots with the same score and diameter cutoff, and sample branch PLC from nearby trees of the same species. Record how plot means are combined, the number and selection of branches and trees, and observer and sampling dates. Before the second visit, archive every eligible baseline row. Revisit the same plots 8–12 months later. Record resprouting, missing census values and any tree substitutions. Retain all registered rows in the scoring file. Independent recensus observers can score the crowns blind to the two forecasts. [Design](design.md)

Use the coefficients fitted to all 22 archived rows. With initial canopy percentage C and mean drought PLC H on 0–100 scales, the canopy forecast is 4.41840 + 0.698613 C. The augmented forecast is 11.74464 + 0.731564 C − 0.127167 H. The scorer uses the stored full precision, bounds forecasts to 0–100% and gives each site equal weight. The negative fitted PLC coefficient is descriptive of these aggregates. [Frozen coefficients](results/scores.json)

Subtract augmented mean absolute error from canopy-only mean absolute error. A gain greater than 2 falsifies the prediction for the new field panel. With missing follow-up, each registered row's possible gain spans minus to plus the absolute distance between its two forecasts, because the true canopy percentage can range from 0 to 100. A lower bound above 2 falsifies the prediction, an upper bound at or below 2 supports it for the observed panel, and a bound spanning 2 leaves the test unresolved. Supply one row per registered species and site with columns `site,species,initial,plc,later`. Leave missing outcomes blank. The prospective census has yet to be collected. [Field scorer](prospective.py)

## Reproduction

Losso et al. supplied the field data under CC BY 4.0. The distributed CSV selects and labels Table S1 columns, preserving the displayed numeric precision. Source URLs, versions, credit and checksums are recorded with the data. A second DOCX reader and a 45-digit decimal solution of the weighted normal equations recover the source records, all 132 geographically held-out forecasts, every sensitivity score and the full-data coefficients to within 0.000000001. The two held-out tables and the score summary reproduced byte for byte in the pinned environment. [Source manifest](sources.json) · [Independent verification](verify.py) · [Reproducibility manifest](repro.json)

Run these commands from this artifact directory.

```sh
python -m pip install -r requirements.txt
python fetch.py /tmp/au-canopy/sources
python extract.py /tmp/au-canopy/sources/losso-table.docx /tmp/au-canopy/field-table.csv
cmp input/field-table.csv /tmp/au-canopy/field-table.csv
python analyze.py --input /tmp/au-canopy/field-table.csv --out /tmp/au-canopy/results
diff -r results /tmp/au-canopy/results
python verify.py /tmp/au-canopy/sources/losso-table.docx --table /tmp/au-canopy/field-table.csv --results /tmp/au-canopy/results
MPLCONFIGDIR=/tmp/au-canopy/mpl python figure.py --scores /tmp/au-canopy/results/scores.json --out /tmp/au-canopy/site-errors.png
```

Once an independent registered field census is available, run `python prospective.py new-census.csv`.
