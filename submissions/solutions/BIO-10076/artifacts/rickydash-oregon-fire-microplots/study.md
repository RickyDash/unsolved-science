# Douglas-fir seedlings on remeasured Oregon microplots after recorded fire

Of 293 permanent Oregon forest plots with a dated fire between visits, 22 had Douglas-fir seedlings on one to three of four microplots at both visits. Across these 22 plots, crews found seedlings twice at 23 numbered positions. The two visit totals alone predict 14 such positions under random relabeling. The difference was **+0.409 occupied microplots per plot**. Fourteen fire plots had comparable reference plots. Repeat occupancy also exceeded the relabeling expectation on those references, by more than on their matched fire plots.

## Field question

What does a seedling's position within a plot add to the information in a whole-plot count? This is one field case of BIO-10076, which asks about ecological variability across scales and its mechanisms. The archived comparison measures temporal association at the microplot scale, conditional on the two plot totals. Local habitat, nearby seed sources, the continued presence of individual seedlings and new arrivals at the same position can all contribute to that association. [Live catalog shard](https://unsolvedscience.org/data/shards/life-sciences.json)

## Field records and eligibility

The USDA Forest Inventory and Analysis program records live Douglas-fir seedlings (species code 202) by numbered microplot. Qualifying conifers are at least 6 inches tall and under 1 inch in diameter at breast height. The four 6.8-foot-radius microplots lie 12 feet east of their corresponding subplot centers. Subplot 1 occupies the center of the four-subplot array. A positive calculated live count records occurrence and retains the information that a species was present in older, top-coded counts. The response counts occupied positions out of four. [Oregon, Washington and California field manual](https://research.fs.usda.gov/sites/default/files/2025-04/pnw-2025_v9-4_or_wa_ca_fia_field_manual.pdf) · [FIADB field definitions v9.1](https://research.fs.usda.gov/sites/default/files/2023-11/wo-fiadb_user_guide_p2_9-1_final.pdf)

The six Oregon DataMart files have December 1, 2026 modification dates. The study uses the latest qualifying standard annual plot remeasurement ending in calendar years 2011–2025 for each physical state, inventory unit, county and plot number. Selection precedes examination of the fire and seedling records. Both visits must have production QA status (1 or 7), accessible forest, design 1, 501 or 502 and offset microplots. The later visit must explicitly reference the earlier plot visit, with positive remeasurement time. Each visit must have all four subplot and microplot areas fully sampled in a single naturally regenerated forest condition. Each later subplot with an explicit predecessor must agree with its earlier number. Where that field is blank, the permanent plot link, layout and subplot number define the repeat position. The archived identifiers are survey identifiers. [USDA DataMart](https://research.fs.usda.gov/products/dataandtools/fia-datamart) · [Pacific Northwest FIADB](https://research.fs.usda.gov/pnw/products/dataandtools/pnw-fiadb-forest-inventory-and-analysis-databases)

A fire interval requires all three treatment codes to be zero and at least one recorded fire disturbance (codes 30, 31 or 32), with every recorded disturbance a fire dated after the earlier measurement year and no later than the later year. For multiple fire entries, event lag uses the latest year. Fire can be prescribed or natural. The field disturbance threshold is at least one acre affected and damage or mortality to at least 25% of trees in the condition. A reference interval has all three disturbance and all three treatment codes explicitly zero. Undetected fire and finer-scale disturbances are possible in either group. Measurement years come from the field visit. The archive includes inventory intensifications. Each physical plot enters at most once, without population expansion weights.

| Selection stage | Physical plots |
| --- | ---: |
| Latest candidate remeasurement at each position | 9,600 |
| Linked to an earlier eligible standard plot visit | 9,449 |
| Complete, naturally regenerated forest on both visits | 4,466 |
| Excluded for treatment or unknown treatment status | 340 |
| Excluded for other or mixed recorded disturbance | 1,288 |
| Excluded for ambiguous fire date | 4 |
| Dated fire only | 293 |
| No disturbance recorded | 2,541 |

## Archived comparison

Write *a* and *b* for the numbers of occupied microplots at the earlier and later visits, and *h* for the number occupied twice. Relabel the four later positions uniformly, keeping their occupancy and the earlier positions fixed. Each of the *a* earlier occupied positions then has probability *b*/4 of a later occurrence. The excess overlap is *h − ab/4*, in microplots per plot. When either visit has zero or four occupied positions, the excess is exactly zero for any arrangement. The primary comparison therefore requires partial occupancy at both visits. This conditioning includes the observed postfire count.

| Sample | Plots | Mean observed overlap | Mean expected overlap | Mean excess |
| --- | ---: | ---: | ---: | ---: |
| All fire intervals | 293 | 0.099 | 0.068 | +0.031 |
| All reference intervals | 2,541 | 0.220 | 0.127 | +0.093 |
| Partial occupancy at both visits, fire | 22 | 1.045 | 0.636 | +0.409 |
| Partial occupancy at both visits, reference | 367 | 1.259 | 0.618 | +0.641 |

Among all 293 fire intervals, 204 had no focal seedlings at either visit. Of 68 plots with an initial occurrence, 43 had none at the later visit. Growth beyond the seedling size class is one possible reason for disappearance. In the 22 informative intervals, remeasurement intervals were 9–11 years, later measurements fell in 2016–2024 and the lag from the most recent recorded fire to the later visit was 0–10 calendar years. Calendar-year records leave the precise lag within the fire year unresolved.

The 22 fire intervals span ten counties. Resampling those counties with replacement 10,000 times gave a 95% percentile interval of +0.250 to +0.643 microplots for the plot-weighted mean excess. Deleting one represented fire county at a time gave +0.363 to +0.474. These summaries describe sensitivity within this sample. A county can contain several fires and an individual fire can cross county lines. Holding center position 1 fixed and relabeling only the three satellites gave +0.227 on the 22 fire plots. A diagnostic restricted to the 14 plots measured at least two calendar years after fire gave +0.339.

## Matched references

For each informative fire interval, select all informative reference intervals with the same inventory unit, prefire forest type code and both occupancy counts. The primary comparison also requires endpoint years within two years. Average the available references within each fire plot, then weight the supported fire plots equally. Some references contribute to multiple comparisons. The eight fire plots without support contribute to the direct fire estimate only.

| Matching rule | Fire plots | Distinct references | Pairs | Fire excess | Matched reference excess | Fire minus reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Endpoint within two years | 14 | 69 | 92 | +0.357 | +0.635 | −0.278 |
| Any endpoint year | 16 | 125 | 221 | +0.391 | +0.610 | −0.220 |
| Endpoint within two years and same interval length | 11 | 49 | 71 | +0.341 | +0.604 | −0.263 |

After deleting each represented county from both groups and redoing the matching, the primary difference ranged from −0.408 to −0.157 microplots. This is a deletion range. With the center held fixed the primary matched difference was −0.189. The exact-duration comparison and event-lag restriction were diagnostics added after the first tabulation, as recorded in `design.txt`.

The difference describes these supported cases. Reference matching conditions on both occupancy totals and a coarse baseline habitat class. Fire occurrence, severity, local seed availability and microsite conditions were unassigned. A position with seedlings at both visits could hold different individuals. Neither individual survival nor a causal change due to fire can be estimated from these records. The selected Oregon sample also cannot establish statewide incidence or long-term species replacement.

## Prospective field prediction

In a separate Oregon inventory cohort, the mean same-position excess will be positive after a dated fire among plots with partial Douglas-fir seedling occupancy at both visits. Fix later field years at 2026–2035. Before scoring, apply the archived layout, link, habitat and event rules, exclude the physical plot keys in the 2,834 archived intervals, and keep the latest qualifying remeasurement per physical plot. Count every eligible plot and publish the full two-visit occupancy margins. A mean at or below zero across at least 30 informative intervals in at least five counties refutes the directional prediction. If this cohort falls short, report its coverage and leave the prediction untested. Preserve field dates, plot links and fire incident identifiers where available. Report county and incident concentration alongside the primary mean.

## Reproduction

Use Python 3.12.14 in this directory. The main analysis uses the standard library. The independent verifier uses NumPy 2.3.5 to check the county bootstrap percentiles. The offline archive keeps the needed columns of every row of the six original tables. The analysis writes visit identifiers and four-bit occupancy masks in `intervals.csv`, the matched visit identifiers in `matches.csv`, and counts, estimates and sensitivities in `results.json`. Bit 0 represents subplot 1. Source URLs, modification dates, byte counts and SHA-256 hashes are in `sources.json`.

```sh
python -m pip install -r requirements.txt
python analyze.py --out-dir /tmp/oregon-fire-results
python verify_sql.py --expected /tmp/oregon-fire-results
diff results.json /tmp/oregon-fire-results/results.json
diff intervals.csv /tmp/oregon-fire-results/intervals.csv
diff matches.csv /tmp/oregon-fire-results/matches.csv
```

A second implementation independently selects the field records in SQLite and enumerates all 24 permutations of the four positions and all six center-fixed permutations. It checks both masks and the disturbance label for every interval, the four occupancy panels, the event-lag mean, pair membership and the three matched point estimates. The verifier also re-aggregates the same seeded county draws with NumPy, recomputes their percentiles, and uses separate SQL joins to check every county deletion and rematched difference. A second download of the original six ZIPs reproduced the projected archive and all three result files byte for byte.

```sh
python field_inputs.py --download --raw-dir /tmp/oregon-fia-originals --out /tmp/oregon-field-inputs.zip
cmp field-inputs.zip /tmp/oregon-field-inputs.zip
python verify_sql.py --raw-dir /tmp/oregon-fia-originals --expected /tmp/oregon-fire-results
```

The DataMart updates in place. The download command verifies the published version hashes and reports a mismatch if the files change. The included version supports the offline commands. The prior-art record names the closest field studies, including a regional postfire analysis using potentially overlapping FIA observations. Its response was whole-plot conifer regeneration. This study uses the identities of the four remeasured positions. [Regional FIA study](https://doi.org/10.1016/j.foreco.2026.124106) · [Western Cascades field study](https://doi.org/10.1002/ecs2.3003)
