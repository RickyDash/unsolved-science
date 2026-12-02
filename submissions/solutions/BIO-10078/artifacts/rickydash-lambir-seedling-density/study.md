# Does planting more dipterocarp seedlings leave fewer survivors in the same area?

After 3.8 years at Lambir Hills National Park in Sarawak, the more densely planted water-control plots averaged **7.50 living seedlings**, compared with **4.75** in the paired plots that started with fewer. The difference was **+2.75 living seedlings per 40 × 40 cm plot** across 12 sites (95% site-bootstrap interval +0.67 to +4.92). The higher-density plot finished with more living seedlings at ten sites, the same number at one, and fewer at one. Yet average per-seedling survival was **13.62 percentage points lower** in the more densely planted plots.

![July 2018 differences in living seedling counts and survival fractions in 12 pairs of equal-area water-control plots. One site has fewer final survivors in the more densely planted plot.](density-contrasts.png)

## What the field experiment can test

A decline in individual survival with crowding can reduce or even erase a planting advantage. When the larger initial cohort finishes with fewer living trees, mortality has **overcompensated** for the original difference at those two planting levels. Bagchi et al. documented this reversal in a field experiment with *Pleradenophora longicuspis*. Cannon et al. subsequently discussed its plausibility in a short Bornean shadehouse study. The Lambir experiment followed a different species, *Dryobalanops aromatica*, through nearly four years in forest plots. Its original paper modeled individual survival and growth. We compare absolute cohort counts within adult-tree sites and identify where the two measures give different directions. [Earlier field result](https://doi.org/10.1111/j.1461-0248.2010.01520.x) · [Bornean shadehouse comparison](https://doi.org/10.1002/ece3.6906) · [Lambir field study](https://doi.org/10.1002/ece3.8478)

Following a mast event, investigators transplanted nursery-raised seedlings into 48 plots at 12 sites. Six sites were centered on an adult of the same species and six on an adult of another family. All plots had the same planted footprint. Each site received two starting numbers drawn from 4, 9, 12, 16, 20 and 25. Each number was represented by a water-control plot and a plot assigned fungicide. Cleared buffers varied with treatment. The published effective density, which includes the buffer, differs from the number planted divided by 0.16 m². We use the common planted footprint to compare the surviving members of the planted cohorts. The archive has 688 individually identified seedlings and 61 survival entries per seedling. [Dryad data](https://doi.org/10.5061/dryad.gxd2547nv) · [Pinned public data](https://zenodo.org/records/7374929)

## Paired counts and survival

The primary comparison uses the 344 seedlings in the 24 water-control plots. At each site, subtract the lower planting level from the higher one for the final number alive and for the fraction of the original cohort alive. Average those differences with equal weight per site. The primary field visits (T59) occurred July 5–11, 2018. July 12 summary entries (TFINAL) agree on every tag. The mean initial difference was 12 seedlings per plot. The mean of the 12 site-specific ratios of final count difference to initial count difference was +0.257 survivors per extra transplant.

| Site group in water controls | Paired sites | Mean difference in living counts | Mean difference in survival, percentage points |
| --- | ---: | ---: | ---: |
| All sites | 12 | +2.75 | −13.62 |
| Adult of another family | 6 | +1.67 | −19.29 |
| Adult of the same species | 6 | +3.83 | −7.95 |

Six sites had a lower survival fraction at higher planting density. Four of those still had a larger surviving cohort, one had a tie, and one reversed. At the reversing site (A4), eight of nine seedlings survived in the less dense plot and two of twenty survived in its pair. A4 was the only water-control site with a count reversal at any recorded census through T59. At the tied site (A1), both plots finished with nine survivors, from 12 and 20 transplants. The count difference across all 12 sites was +2.92 in June 2017, the preceding field census. In the separate plots historically assigned fungicide, the July 2018 difference was +5.33 seedlings with a +0.55 percentage-point difference in per-seedling survival. Treatment had ceased before the July 2018 comparison. These secondary numbers describe the recorded treatment groups.

Dropping one site at a time left a mean count difference of +2.18 to +3.55. The 95% interval resamples whole sites within adult-neighborhood group and uses the exact discrete bootstrap distribution. With six sites in each group and one forest, this interval describes the dependence of the estimate on the observed sites. The 61 visits repeatedly measured the same individuals.

## Record checks

The field-status sheet marks **293** of the 688 seedlings alive in both July 2018 entries. The growth sheet includes **294** tags with a July biomass estimate. The one additional tag, 563, belongs to a historically fungicide-treated plot. The published text reports 294 living and 395 dead. This analysis uses the tag-level survival field for the survivor counts. The water-control estimate is unaffected by tag 563.

Twelve tags have an interval with a dead flag followed by a live flag in visit order. Seven of these belong to controls. Allowing arbitrary final fates for every status-reversal tag and the single cross-sheet discrepancy gives bounds of **+2.42 to +3.00** on the primary mean count difference. One or two control sites could reverse under these assignments. These are measurement bounds conditional on the flagged records. Visit dates also go backward for all tags at T28→T29 and T31→T32. The published tables retain the original dates. The trajectory is indexed by visit label, and no daily mortality rate is inferred from those dates. [Paired census data](results/pairs.csv) · [Status bounds by site](results/flag_bounds.csv)

## Scope

The data cover a single mast cohort, a single abundant species and one forest on sandy soil. Each site received two density levels, with the dose gap differing among sites. Individual microsites can differ within a pair. The measured outcome is survival among transplants that had already germinated. A reversal at one site cannot identify its cause. These records do not estimate natural seed input, complete recruitment from seed, adult replacement, or stabilization of population density.

## Prospective field prediction

In an independent mast cohort of this species in comparable forest, predict that higher planting levels will yield **at least one additional living seedling per planted footprint on average**, while reducing mean per-plant survival by **at least five percentage points** at 46 months. Falling below the first threshold or above −5 percentage points on the second contrast refutes the joint prediction.

Register 24 sites across the two adult-neighborhood types. Within each type, allocate two sites to each lower/higher pairing used at Lambir (4/16, 4/25, 9/16, 9/20, 12/20 and 12/25). Randomly assign the two planting levels to equal-area plots within site. Use water controls, map and tag the starting cohort, and have field crews adjudicate ambiguous vital status at the final visit. Publish the two equal-site mean contrasts, uncertainty, and bounds for unlocated tags. This independent test has yet to be performed.

## Reproduction

Run these commands from this directory with the dependencies in `requirements.txt`.

```sh
python analyze.py inputs /tmp/lambir-replay
python verify.py inputs /tmp/lambir-replay
python figure.py /tmp/lambir-replay/pairs.csv /tmp/lambir-contrast.png
```

The primary implementation reads the workbook with pandas and openpyxl. The second implementation reads the original spreadsheet XML, groups records in SQLite and independently enumerates the stratified bootstrap distribution. A fresh download matched both archived file hashes. Replay reproduced the seven numerical output files byte for byte. To repeat from the public source, run `python fetch.py /tmp/lambir-inputs` and use that directory in the analysis and verifier commands.
