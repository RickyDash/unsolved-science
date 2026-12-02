# Does a 95 m seed-tree cutoff predict persistent gaps in conifer regeneration?

**Seven of nine survey belts beyond the published 95 m cutoff held live conifers at the 2023 census.** Four of five belts inside the cutoff also held conifers. Using distance alone to predict presence inside and absence outside gave 6 correct classifications in 14 belts (42.9%). Predicting presence everywhere gave 11 correct (78.6%). These six springs share one severe-fire landscape in central Idaho. The result tests a later application of the cutoff at spring-centered sites. [Belt measurements](results/belts.csv) · [Full scores](results/results.json)

![Distance to surviving seed trees and observed conifer occupancy, grouped by six springs. Seven of the nine markers beyond 95 m indicate observed conifers. Four distant occupied belts belong to Wolf Skull spring.](idaho-belts.png)

## What transferred from the earlier study

Kemp, Higuera and Morgan studied conifer regeneration 5–13 years after fires in 2000 and 2007 in Idaho and Montana. They measured the mean horizontal distance from each belt center to the ten nearest surviving trees capable of bearing seed. In their all-species model, a classification probability of 0.87 corresponded to 95 m with other predictors at their medians. The full model also used pre-fire basal area. We froze the reported distance and asked whether it identifies belts that still lack conifers decades later. A live stem beyond 95 m is compatible with the earlier probabilistic result. [Original model and Figure 3](https://doi.org/10.1007/s10980-015-0268-3)

Peven and colleagues counted conifers at montane springs in 2023 using 40 m belts and the same ten-tree mean distance. They had already shown that Douglas-fir density declined with increasing continuous seed-source distance and that spring margins and outer segments differed. Their release allows a separate question about the accuracy of a specific, previously published occupancy cutoff and whether distant detections occur in the outer portion of a belt. The archive contains 72 belts at 28 springs. Restricting it to the field's High severity label removes Game Knob, the sole Low/Moderate site, and reproduces all four published counts across 27 springs and 69 belts. The survey recorded 521 Douglas-fir, 261 lodgepole pine, 34 ponderosa pine and seven Engelmann spruce. [Peven et al. field study](https://doi.org/10.1002/ecs2.70009) · [Archived data and code](https://doi.org/10.5281/zenodo.11659544)

## Fire histories and sampling

The primary comparison uses all 14 measured-distance belts at six field-high springs with 1988 or 2006 fire-year labels and no named Diamond fire or 2000 severity entry. We withheld the 2000 Diamond Point cohort to avoid possible overlap with Kemp's original fire years. Ceanothus names the 1988 Golden fire but also records high severity in 2000. Its two belts appear in sensitivity results. The census was 35 years after the 1988 Golden fire. Five of the six springs had lower-severity reburns in 2006, 17 years before the census. At Wolf Skull the year and severity entries place the severe fire in 1988. The fire-name field also mentions Dunce while the 2006 severity entry is empty. One fire landscape and one census cannot distinguish changes over time from differences in location or repeat burning. [Cohort rules](design.md) · [Source fields](input/sites.csv)

All four 10 m segments in each belt have recorded survey area. Counted stems were summed by belt. Each segment's area was counted once. The field team chose belt widths based on apparent tree density. The near group covered 400–1,200 m² per belt and the far group 200–1,200 m². The distance variable refers to survivor trees observed at the later census. Historical seed supply at the time of establishment, mortality before the census and individual parent trees are unresolved.

## Occupancy and density

| Observed on a 40 m belt | Mean seed-tree distance ≤95 m | Mean seed-tree distance >95 m |
| --- | ---: | ---: |
| At least one live postfire conifer | 4 | 7 |
| No live postfire conifer | 1 | 2 |
| At least one conifer other than lodgepole pine | 4 | 6 |
| Mean stems per hectare | 530.0 | 182.9 |
| Median stems per hectare | 225.0 | 50.0 |

The rule identified 4 of 11 occupied belts and 2 of 3 empty belts. Its balanced accuracy was 51.5%. A baseline that held out each spring, predicted the majority occupancy of the remaining springs and weighted training springs equally also classified 11 of 14 belts correctly. Belt-level distant occupancy was 77.8%. Giving each of the five springs with a distant belt equal weight gave 80.0%. Omitting one spring at a time placed distant occupancy between 60% and 100%. The four occupied belts at Wolf Skull accounted for four of the seven distant detections. The 2006-labeled group alone had conifers on three of five distant belts. These small, clustered denominators limit transport to other burns.

The pooled mean density was higher inside the cutoff. Only three springs had belts on both sides. The within-spring near-minus-far mean density differences were −33, +188 and −375 stems/ha at Black Talus, Little Hole and Sedge, respectively. Their equal-spring mean was −74 stems/ha. Belt width, differences among springs and the particular sites represented on each side can matter to a density comparison. These data do not identify a causal effect of seed-source distance.

Among the nine distant belts, four contained conifers in both the 0–10 m spring-margin segment and the 30–40 m outer segment. Two had conifers in the margin alone, and three had neither endpoint occupied. One of these last three nevertheless had a conifer in a middle segment. The outer-segment detections establish presence at least 30 m from the wetted spring edge along those belts. Soil moisture and seed origin at those stems were unmeasured. [Segment counts and fire histories](results/belts.csv)

## Sensitivity to the cohort, area and distance rule

| Comparison | Distant belts occupied | Cutoff accuracy | Always-present accuracy |
| --- | ---: | ---: | ---: |
| Primary 95 m comparison | 7/9 | 6/14 | 11/14 |
| Include Ceanothus | 8/10 | 7/16 | 13/16 |
| Belts within the original 60–600 m² area range | 5/7 | 5/10 | 8/10 |
| Most frequent primary width, 10 m | 4/6 | 5/9 | 7/9 |
| All field-high springs with a measured distance | 31/38 | 20/52 | 44/52 |
| All field-high springs, including no-visible-tree codes as distant | 43/55 | 25/69 | 56/69 |

The expanded results include 2000 fire records and therefore have weaker separation from the earlier fire cohorts. Seventeen belts lack a measured distance. Peven's code assigns 500 m when no tree is visible. Removing the two numeric 500 m records as well as those missing measurements gives 29 occupied among 36 distant belts. Moving the primary cutoff from 95 m to 75 or 115 m gives 6/14 and 8/14 correct classifications, respectively. None of these comparisons estimates the location of a threshold. The later census covers accumulated establishment and subsequent survival. The separate age table lacks belt identifiers, so initial occupancy at years 5–13 cannot be reconstructed for each belt. [All sensitivity results](results/results.json)

## Prospective field test for domain review

The prediction is that by year 20, at least four of eight spring-centered belts initially beyond 95 m will contain a naturally established conifer in at least two of three independent dry mixed-conifer fires. Before examining seedling outcomes, register three fires and stratify new belt centers by the year-one mean distance to the ten nearest surviving reproductive conifers. At each fire randomly select eight remote and eight nearby 40 × 5 m belts across at least four springs per class. Permanently mark the four equal segments. Record the original ten seed trees, pre-fire stand information, repeat fires and planting history. Count naturally established stems by species at years 5, 10 and 20. Remeasure source distances and report year-one classification as primary.

For each fire calculate the minimum and maximum possible count of occupied distant belts, assigning missing year-20 observations first as empty and then as occupied. If fewer than two fires could reach four occupied distant belts even at the upper bound, the prediction is falsified. If two or more fires reach four at the lower bound, it is supported. Intermediate outcomes remain unresolved. The Idaho cross-section supplies the retrospective evidence motivating this future test.

## Reproduction and source credit

Run from the artifact directory. The primary analysis uses the Python standard library. The independent reconstruction uses NumPy and pandas. The compact input tables retain original row order and unrounded values for the variables used. The released source also contains the unused coordinates, personal field labels and height measurements.

```bash
python analyze.py --input input --out /tmp/idaho-regeneration-results
python verify.py --input input --results /tmp/idaho-regeneration-results
python fetch.py --out /tmp/idaho-regeneration-input
python analyze.py --input /tmp/idaho-regeneration-input --out /tmp/idaho-regeneration-fresh
python figure.py --table /tmp/idaho-regeneration-results/belts.csv --out /tmp/idaho-regeneration.png
```

The two downloads reproduced the input excerpts and result files byte for byte. A separate pandas reconstruction read V2's original field CSVs, rebuilt all 72 belts and agreed with every score across nine scenarios, both fire-year groups and all six spring omissions to an absolute tolerance of 10⁻⁹. The two original CSVs also matched the Git blobs in the authors' V2 tag. [Source digests](sources.json) · [Prior-art search](prior-art.json)

Grace Peven released the field data and code as V2 on 14 June 2024 under CC BY 4.0. The excerpts select columns and standardize line endings. The effect estimates and figure are new calculations. [Versioned Zenodo record](https://doi.org/10.5281/zenodo.11659544) · [Author's pinned source](https://github.com/springmother/springs-regeneration/tree/21298994df83120b582a8b1a51fbbeb5fe65b535) · [License](https://creativecommons.org/licenses/by/4.0/)
