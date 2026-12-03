# Testing a published black-birch forecast after hemlock logging

Case and colleagues used SORTIE-ND to predict how many black birch saplings would occupy each of two logged Harvard Forest stands. Their paper appeared in July 2017. Across the four subsequent censuses within the published forecast horizon, the curves missed the field density by **544 stems/ha** on average. Holding each plot at its last density shown in the paper missed by **1,151 stems/ha**. Holding it at the latest prepublication census missed by **1,068 stems/ha**. The improvement over this second benchmark was **1,010 stems/ha in the valley and 37 stems/ha on the ridge**. [Original forecast, Figure 4](https://doi.org/10.1002/ecs2.1893) · [Harvard Forest field archive, HF106 version 36](https://portal.edirepository.org/nis/mapbrowse?packageid=knb-lter-hfr.106.36)

## Archived field-data result

The field crews counted live black birch (*Betula lenta*) in one permanent 30 × 30 m core in each logged stand. The dataset identifies saplings as trees taller than 1.3 m and below 5 cm in breast-height diameter. The printed model paper reverses the height inequality in one methods sentence. Its eight historical black-birch markers, from 2007 through 2013, agree with the archived sapling counts to within **0.67 stem/ha** after division by 0.09 ha. That also identifies the figure's time scale. Steps 4, 6, 8 and 10 match 2007, 2009, 2011 and 2013. The winter census takes the first calendar year's label. The plotted observations stop at 2013 and the plotted simulations end at 2023. [Field methods and species definitions](https://harvardforest1.fas.harvard.edu/exist/apps/datasets/showData.html?id=hf106) · [Registered analysis plan](https://github.com/RickyDash/unsolved-science/blob/7d35b50c7ffbe275b68b26649299faaea0a5d632/research-handoff/checks/hemlock-sapling-forecast-plan.md)

| Winter census | Valley stems counted | Valley observed / forecast, stems/ha | Ridge stems counted | Ridge observed / forecast, stems/ha |
|---|---:|---:|---:|---:|
| 2017–18 | 760 | 8,444 / 9,042 | 852 | 9,467 / 9,923 |
| 2019–20 | 674 | 7,489 / 8,233 | 832 | 9,244 / 9,437 |
| 2021–22 | 671 | 7,456 / 7,434 | 846 | 9,400 / 8,973 |
| 2023–24 | 514 | 5,711 / 6,676 | 680 | 7,556 / 8,507 |

Both plots and all four winters have equal weight. The study's final shown counts were 805 and 811 in 2013. The corresponding 2015 counts were 798 and 827. Using the 2015 counts as the benchmark gives a **49.0% reduction in mean absolute error**. The published curves overpredicted density by 432 stems/ha on average. Absolute errors across individual core censuses ranged from 22 to 965 stems/ha. Black birch was the single most numerous recorded sapling species at all eight visits.

| Mean absolute error in stems/ha | Published curve | Fixed 2013 count | Fixed 2015 count |
|---|---:|---:|---:|
| Valley, four winters | 582 | 1,669 | 1,592 |
| Ridge, four winters | 507 | 633 | 544 |
| Both plots, four winters | 544 | 1,151 | 1,068 |
| Both plots, 2021 and 2023 only | 591 | 1,642 | 1,603 |

The last row extends beyond the 2019 endpoint of a later study of vegetation change at these plots. That study already reports birch regeneration and uses pooled black and yellow birch for several analyses. The 2015 census sits between the last observations drawn in Figure 4 and publication. Scored separately on that census, the model missed by 789 stems/ha and the 2013 persistence rule by 128. The period used to evaluate a forecast changes the conclusion. [Later synthesis](https://doi.org/10.1002/eap.2957) · [Published synthesis data and R scripts](https://harvardforest1.fas.harvard.edu/exist/apps/datasets/showData.html?id=hf443)

## Reconstruction and scope

The model densities were read from the printed vector markers. A second implementation traced the connecting lines against all major grid lines with a different PDF engine. The two reconstructions agreed to within 0.48 stem/ha on all 48 historical and simulated points. The independent primary mean absolute error was 544.48 stems/ha. The original simulation runs and their uncertainty distributions are unavailable in this packet.

Allowing every forecast marker to vary by 5 stems/ha gives an overall mean absolute error from 539 to 549. For a one-year shift in either direction, 2017, 2019 and 2021 have forecasts for all three choices. The earlier, registered and later alignments give errors of 627, 407 and 316 stems/ha, respectively. The 2015 persistence benchmark gives 626 on those same dates. These shifts quantify calendar sensitivity. The observed historical markers identify the registered alignment.

There were two logged experimental units at one Massachusetts site, with repeated observations in one core per unit. Most of the gain over the latest prepublication count came from the valley. In 2023 both model curves overpredicted by more than 950 stems/ha. A density decline can reflect death, fewer stems crossing 1.3 m, or growth beyond the diameter cutoff. The data used here measure the standing sapling population. Tree-scale transitions, future canopy composition, landscape-wide accuracy and effects attributable to logging require further observations or comparisons.

Each core contained a 15 × 30 m ungulate exclosure during the scored period. Many earlier saplings lacked a recorded fence side. For example, 245 of 760 valley black birches and 392 of 852 ridge black birches lacked that classification in 2017. Both 2023 censuses assigned all black birches to a side. The full-core totals include every category throughout. The study estimates forecast performance for those cores under their observed management.

## Prospective prediction and falsification

In independent, initially hemlock-dominated northeastern US forests undergoing comparable preemptive harvest, test the valley and ridge curves as fixed templates. The prediction is a positive median reduction in mean absolute error relative to holding density at its eight-year value, with lower error in at least 75% of the enrolled forests. Both criteria must hold. A complete network missing either criterion falsifies this proposed transfer. This independent field trial is pending.

Before accessing later counts, register at least four forests, both terrains in each forest, plots, harvest dates, measurement rules and fence regimes. Require more than 50% initial hemlock basal area and at least 60% stand basal area removed. Use a permanent 900 m² core per distinct stand. Count black birch using the HF106 sapling definition at 8, 12, 14, 16 and 18 years after harvest. Assign the template from the preclassified terrain. Calculate mean absolute error for the four follow-ups, average stands within terrain and terrains within forest, then calculate the median forest improvement. Retain all enrolled stands in the submitted roster. Missing visits, missing terrains, ineligible stands and fewer than four forests give an inconclusive evaluation. Sites with different browsing regimes should be identified in the field report. [Registered protocol and field definitions](protocol.md)

## Reproduce the result

The input folder contains the losslessly compressed field CSVs and versioned metadata and the intact figure page. The figure is © 2017 Case, Buckley, Barker-Plotkin, Orwig and Ellison, distributed under CC BY 3.0. Field data are © Aaron Ellison and Audrey Barker Plotkin, Harvard Forest LTER, released under CC0. Source versions, checksums, alternate copies and the extraction record are in [sources.json](sources.json). The scientific and repository overlap checks are in [prior-art.json](prior-art.json).

From this artifact directory, use Python 3 with the versions in [requirements.txt](requirements.txt).

```bash
python verify_sources.py
python analyze.py input /tmp/harvard-sapling-replay
python independent.py input/case-figure4.pdf input/saplings.csv.gz /tmp/harvard-sapling-replay /tmp/harvard-sapling-replay/independent.json
diff -r results /tmp/harvard-sapling-replay
python check_prospective.py
```

To verify the public paper copies and field files again, run `python verify_sources.py --download`. For new field data run `python prospective.py roster.csv`. The roster header is `forest,stand,terrain,fence,area_m2,hemlock_basal_percent,removed_basal_percent,n8,n12,n14,n16,n18`. Use globally distinct stand IDs, terrain values `valley` or `ridge`, fence values `unfenced` or `half_fenced`, and whole-stem counts. Dates, harvest eligibility, survey consistency and stand independence require inspection of the preregistered field records.
