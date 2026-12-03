# Four-year re-detection of plants in their original Swiss meadow plots

Among taxa recorded in just one of two permanent plots before restoration, the advantage for re-detection in the original plot was **15.76 percentage points after harrowing and 8.56 after ploughing**. Both treatments received green hay. Across twelve paired sites, the difference was **+7.21 percentage points**. Seven sites favored harrowing, four favored ploughing and one tied. Under the sharp null of no effect of assigning the two treatment packages, 1,976 of 4,096 possible within-site label swaps produced a difference at least as large in absolute value (two-sided *p* = 0.4824). The trial leaves substantial uncertainty about the treatment difference. [Field experiment](https://doi.org/10.1016/j.agee.2026.110369) · [Original workbook](https://doi.org/10.17632/yvn32dnfd6.1)

## A within-meadow question

Forgione and colleagues located two 8 m² rectangular vegetation plots roughly 14 m apart in each meadow. Belowground markers allowed the researchers to census the same ground in 2018, 2021 and 2023. They applied the treatments in 2019. The 2023 census was four years after treatment and five years after the baseline survey. The publication combined the two plots when analyzing richness, indicator taxa, functional groups, community traits and between-meadow differences. This analysis retains the physical origins of individual **taxon records**. [Field methods and supplementary tables](https://ars.els-cdn.com/content/image/1-s2.0-S0167880926001568-mmc1.docx)

Each site contributes one meadow per assigned hay-transfer treatment and an untreated reference meadow. In the harrow arm the sward received one or two surface passes just before hay transfer. The plough arm received earlier spring ploughing to about 20 cm and repeated harrowing before the hay transfer. The comparison concerns the two restoration packages. It cannot separate depth, timing, additional passes or any one biological mechanism.

For each meadow, select baseline taxa with positive cover in one plot and zero in its neighbor. The score is the percentage of all such taxa seen again in their original plot minus the percentage seen in the neighboring plot. Equivalently, subtract the neighbor-only count from the origin-only count, then divide by all initially localized taxa and multiply by 100. Taxa recorded in both plots or in neither contribute zero to the numerator and stay in the denominator. Compute the harrow-minus-plough difference within each site and weight the twelve sites equally. The baseline cohorts can differ between its two meadows.

The original Mendeley v1 workbook contains 181 taxon columns, 58 recipient meadows and 348 plot visits across all treatments. All 36 meadows used here have two distinguishable coordinates and complete censuses at the three time points. Coordinates are exact Swiss-grid pairs carried forward from baseline. In the ploughed Hessigkofen meadow (HE_htp), the numerical labels of both plots reverse relative to their coordinates after 2018. Matching physical coordinates retains that site. [Plan fixed before scoring](https://github.com/RickyDash/unsolved-science/blob/af9656f087d911cf0e960f077fa7604ac5bc2ca1/research-handoff/checks/swiss-meadow-plot-fidelity-plan.md)

## Outcomes for the baseline taxa

| Four years after treatment | Localized at baseline | Original plot only | Neighbor only | Both plots | Neither plot | Mean plot advantage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hay after harrowing | 105 | 24 | 4 | 36 | 41 | +15.76 pp |
| Hay after ploughing | 122 | 13 | 10 | 41 | 58 | +8.56 pp |
| Untreated reference | 104 | 21 | 8 | 36 | 39 | +10.36 pp |

The counts are summed taxon-by-meadow records. The final column gives each meadow equal weight. The twelve site differences ranged from −60.00 to +73.59 points. Omitting one site at a time gave mean differences from +1.17 to +13.32 points. The randomization calculation conditions on which two meadows within each site received the hay-transfer treatments and fixes the untreated meadows. Its 4,096 assignments are the twelve possible binary within-site swaps in all combinations.

| Prespecified comparison | Paired sites | Harrow minus plough | Two-sided randomization *p* |
| --- | ---: | ---: | ---: |
| 2023, coordinate-matched taxon records | 12 | +7.21 pp | 0.4824 |
| 2021, two years after restoration | 12 | +8.89 pp | 0.1104 |
| 2023, initial occupied plot had at least 1% cover | 12 | +5.24 pp | 0.6875 |
| 2023, pool records to genus before assigning origins | 12 | +9.12 pp | 0.3359 |
| 2023, match recorded plot numbers | 12 | +5.54 pp | 0.5684 |
| 2023, retain only labels initially localized in both treatment meadows at each site | 8 | +23.26 pp | 0.5000 |

The last check retained only 21 site-by-taxon pairs. Four sites had no jointly eligible baseline taxon. The genus analysis reduces sensitivity to species versus aggregate naming differences and measures a coarser botanical unit. Percent cover in the workbook is based on visual field estimates. Survey timing and detectability affect which taxa enter the baseline cohorts and which are recorded again. Re-detection can reflect regrowth, recolonization or new input of donor seed. No individual was tracked. Site selection and the small assignment sample limit transfer outside this experiment.

## Independent reproduction

The workbook in input is the original Mendeley Data v1 file by Laura Forgione, Daniel Slodowicz, Miro Bergauer, Richard Arthur Dupont, Raphaël Arlettaz and Jean-Yves Humbert, released under CC BY 4.0. A separate download of the official bulk archive yielded the identical workbook. Source URLs, the publisher's SHA-256 and the methods files are recorded in sources.json. Run in this directory with Python 3.12 and an unused output directory.

```sh
python -m pip install -r requirements.txt
python analyze.py input/TableA.1.xlsx /tmp/swiss-meadow-fidelity
python verify.py input/TableA.1.xlsx /tmp/swiss-meadow-fidelity
diff -r results /tmp/swiss-meadow-fidelity
python -B -m unittest -v test_prospective
```

The primary implementation reads Excel through openpyxl, pairs the surveys and enumerates treatment assignments using exact integer-scaled differences. The independent implementation reads the workbook XML directly, reconstructs taxon fates with SQL joins, and counts the randomization tails by combining two halves of the assignment set. It checked 1,451 taxon fate rows, 204 meadow summaries, 68 paired site contrasts and 20,736 assignments across the six analyses. A second download reproduced the five result files byte for byte. [Results](results/scores.json) · [Site differences](results/site_differences.csv) · [Taxon records](results/taxon_fates.csv) · [Independent check](results/independent.json)

## Separate prospective prediction

In at least twelve new independently registered site blocks, predict that the four-year harrow-minus-plough difference in original-plot re-detection advantage will reach **at least five percentage points**. The effect size and decision rule were fixed before the archived comparison. A complete new-site test below five points falsifies the prediction. A missing site, registered taxon assessment or plot survey leaves it inconclusive. No prospective outcome has been observed.

Randomly assign the two soil-preparation treatments within each site and use the same local source of green hay. Before the first disturbance, register both physical plots per meadow, the taxon dictionary, survey windows and the full baseline cohort derived from exhaustive surveys. The terminal census is in May or June four calendar years after the treatment. Keep the original field inventories, marked-plot map, timing, assignments and pre-outcome registration for review. Use these CSV inputs.

- plots.csv has one row per meadow and columns `site,arm,meadow,plot_a,plot_b,treatment_date`. Use `harrow` or `plough`, two distinct physical plot IDs, and the date of the first treatment operation. Use ISO dates throughout.
- baseline.csv has one row per initially localized taxon and columns `site,meadow,taxon,origin,baseline_date`. The origin is one of the two registered physical plot IDs. Seal this list before applying treatments.
- followup.csv has columns `site,meadow,taxon,plot,survey_date,status` and exactly one observation at **each** registered plot for every baseline taxon. Use `present` or `absent` after examining the plot. A skipped or uncertain assessment is unresolved.

Run `python prospective.py plots.csv baseline.csv followup.csv`. Each site carries the same weight irrespective of its number of eligible taxa. [Scorer](prospective.py) · [Field protocol](protocol.md) · [Prior-art record](prior-art.json)
