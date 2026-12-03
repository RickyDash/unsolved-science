# Early shoot number and later re-detection of seed-origin eelgrass

Among tagged *Zostera marina* plants seen in May 2017, the July re-detection difference for plants with multiple shoots versus one shoot ranged from **−13.13 to +6.10 percentage points** across three Virginia meadows. This is the full range compatible with the archived records **if each tagged plant remained within its recorded grid-cell label** and the two censuses cover the same roster. The released field ledger allows both directions of association. Relaxing the spatial linkage to the 1 m² quadrant widens the range to −47.90 to +54.55 points. [Primary field study](https://doi.org/10.1111/1365-2745.13362) · [Dryad v1](https://doi.org/10.5061/dryad.2bvq83bm5)

## What can be linked

Johnson, Orth and Moore identified naturally established seed-origin eelgrass in one 4 m² plot at each of four lower Chesapeake Bay locations. Divers marked the seedlings with washers and recorded the location, 1 m² quadrant, finer grid cell, presence, number of shoots attached to the seedling and shoot height. The authors' published analysis related seedling numbers to surrounding adult vegetation and compared survival in a separate neighboring-shoot removal experiment. This study uses the tagged seedling's **own** shoot count as the May predictor. Plants in the multi-shoot group had at least two attached shoots as judged in the field. The study did not genetically type the seedlings. [Field notes and data](https://zenodo.org/records/4957635)

The authors report finding additional seedlings after initial tagging. The May ledger has 71 rows. The three locations with both shoot classes contribute 17 multi-shoot and 28 single-shoot May plants across 44 recorded cells. Fourteen other May rows in those locations have no group contrast weight, including one plant with an unrecorded shoot count and thirteen recorded absent. Their follow-up records still occupy places in the matching roster. The twelve May plants at Sandy Point all had multiple shoots, so that location supplies no within-site comparison.

The field ledger has no persistent unique tag column. Eight cells in the comparable locations each have multiple records. The numbers of records at the May and July censuses agree within each cell, including the literal split-cell labels. The workbook explains that a misplaced grid or growing rhizome can change a plant's cell assignment and that missing seedlings were coded absent. It records no rule for matching individuals by file order. July presence therefore means re-detection. An absence cannot separate death from a missing plant or marker.

## Identified ranges

Within a location, take the fraction of May multi-shoot plants re-detected in July and subtract the corresponding fraction of May single-shoot plants. Weight locations equally. For the lower endpoint, assign a cell's July detections first to May single-shoot records, then to other records, then to multi-shoot records. Reverse the group priority for the upper endpoint. Each assignment satisfies the cell counts. As cells are disjoint, their extreme allocations can be attained together. The resulting bounds express identity ambiguity under the stated matching assumption. They do not measure sampling uncertainty.

| July field location | May multiple | May single | Other May rows | July present among all rows | Multi-minus-single endpoints |
| --- | ---: | ---: | ---: | ---: | ---: |
| Allens | 11 | 8 | 5 | 7 | −22.73 to −1.14 pp |
| Goodwin Island | 4 | 18 | 1 | 14 | −16.67 to +19.44 pp |
| My House | 2 | 2 | 8 | 2 | 0.00 to 0.00 pp |
| Sandy Point | 12 | 0 | 0 | 4 | Single-shoot comparison unavailable |

The lower and upper endpoints at Allens assign July detections to (3 multi, 4 single) and (4 multi, 3 single) respectively. At Goodwin Island the corresponding pairs are (2, 12) and (3, 10). At My House they are (1, 1) at either endpoint. Averaging the three site differences gives the primary range. These are finite, site-balanced summaries from the selected meadows. [All location counts and endpoints](results/location_bounds.csv) · [Feasible assignments attaining the bounds](results/assignment_bounds.csv)

| Prespecified comparison | Comparable locations | May multi / single | Lower | Upper |
| --- | ---: | ---: | ---: | ---: |
| July, within each recorded cell | 3 | 17 / 28 | −13.13 pp | +6.10 pp |
| July, anywhere in the same quadrant | 3 | 17 / 28 | −47.90 pp | +54.55 pp |
| July, anywhere at the same location | 3 | 17 / 28 | −88.43 pp | +71.21 pp |
| July, cells with only one recorded plant | 2 | 12 / 13 | −27.86 pp | −27.86 pp |
| June, within each recorded cell | 3 | 17 / 28 | −20.92 pp | −1.68 pp |
| August, within each recorded cell | 3 | 17 / 28 | −2.74 pp | +9.30 pp |

The singly occupied cell comparison uses only Allens and Goodwin Island and changes the baseline population. The primary July bounds after omitting Allens were −8.33 to +9.72 points, after omitting Goodwin Island −11.36 to −0.57, and after omitting My House −19.70 to +9.15. Only two May plants per shoot class were available at My House. The three matching resolutions all assume an unchanged tracked roster within the chosen spatial units. Equal record counts are consistent with that assumption, but cannot verify individual identities.

May shoot number was observed. Age, size, light, microhabitat and visibility may influence both the number of shoots and whether the diver finds a plant in July. All enrolled plants were identified as seed-origin. The result describes an early demographic transition within that group. It cannot estimate selection for sexual reproduction, relative genetic fitness, or a causal benefit of adding shoots.

## Reproduction

Dryad release 1 lists the original SHA-256 values for the two files. The Zenodo copy at record 4957635 matches both. The bundled gzip ledger decompresses to the original CSV bytes, and the original metadata workbook is supplied alongside it. The field data are CC0. Dataset authors, version IDs, file URLs and source digests are in sources.json.

Run with Python 3.12 in this directory and use a new output directory. The primary and prospective analyses use the standard library. The independent source parser uses NumPy.

```sh
python -m pip install -r requirements.txt
python analyze.py input/Adult_Shoot_Neighbors_and_Seedling_Survival_Lockwasher_MASTER.csv.gz /tmp/eelgrass-shoot-bounds
python verify.py input/Adult_Shoot_Neighbors_and_Seedling_Survival_Lockwasher_MASTER.csv.gz /tmp/eelgrass-shoot-bounds
diff -r results /tmp/eelgrass-shoot-bounds
python -B -m unittest -v test_prospective
```

The primary implementation allocates detections by their contrast weights using exact rational arithmetic. A separate implementation reads the tagged CSV using NumPy, builds its own matched rosters in SQL and enumerates every feasible integer allocation across the two May groups and other rows. It verified 460 extreme allocations in 230 strata, 24 site summaries and all six comparisons. Fresh source downloads reproduced all four result files byte for byte. [Independent check](results/independent.json) · [Summary](results/bounds.json)

## A separate test with uniquely identified plants

At six or more new Mid-Atlantic perennial eelgrass meadows, predict that plants with at least two attached shoots in May will have a July re-detection rate at least ten percentage points higher than single-shoot plants, weighting sites equally. The threshold, dates and decision rule were fixed before scoring the archive. The archived cell-matched upper endpoint is below ten points. The upper bounds under quadrant and location matching both exceed ten points. Prospective verification requires a new, uniquely tagged field cohort. [Registered design](https://github.com/RickyDash/unsolved-science/blob/5ae5adb75087dcfc714008a3e0c58a82b635ecd4/research-handoff/checks/eelgrass-seedling-shoots-plan.md)

Register the sites, search areas, census dates and tag maps before outcome collection. At the May census, register each morphologically identified seed-origin plant and record its attached shoot number and unique code. Each registered site must contain at least ten plants in each group. Re-survey every registered area in July, 42–80 days after its May census. Record an exhaustive unsuccessful search as not re-detected. Preserve unresolved coverage as missing. If coverage is complete, a difference below ten points falsifies the prediction. Missing coverage, tags without adjudicated status or insufficient enrollment make the new trial inconclusive.

The scorer takes four CSVs with these columns.

- areas.csv uses `site,area,baseline_date`, one registration per search area. Dates use ISO format.
- plants.csv uses `site,area,tag,shoots`, one row per enrolled May plant, with its whole positive shoot count and its tag unique within the site.
- searches.csv uses `site,area,survey_date,coverage`. Use `complete` only when the registered area received the full July search.
- outcomes.csv uses `site,tag,status`. Valid statuses after the search are `redetected` and `not_redetected`.

Run `python prospective.py areas.csv plants.csv searches.csv outcomes.csv`. The trial scores every enrolled tag and every registered site. [Scorer](prospective.py) · [Prior-art search](prior-art.json)
