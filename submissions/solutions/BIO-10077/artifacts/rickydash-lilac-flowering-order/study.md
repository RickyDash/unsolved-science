# When can field visits distinguish flowering order in cloned lilacs?

Thirty of 415 comparisons between pairs of shrubs had strictly separated flowering-onset windows. They came from nine of the 34 eligible sites. Giving each site and then each year within it equal weight, the fraction of comparisons with distinguishable order was **13.35%** (95% whole-site bootstrap interval **4.26% to 24.29%**). An additional 100 pairs had windows touching on a common observation date. Counting that date as sufficient to establish an order would raise the site-balanced figure to 32.20%. The first result uses the more conservative rule because the archive gives visit dates without synchronized observation times.

## Field observations

The USA National Phenology Network identifies *Syringa × chinensis* ‘Red Rothomagensis’ as its cloned lilac. Its species-specific “open flowers” threshold is reached when at least half of the shrub’s flower clusters each have an open fresh flower. The protocol therefore concerns a stage of the whole shrub. Registered individual IDs distinguish separately monitored plants. Co-location means a shared registered station. [USA-NPN clone program](https://usanpn.org/nn/campaigns/Lilacs) · [Species protocol](https://mynpn.usanpn.org/npnapps/species/Syringa/chinensis)

The source supplied 17,545 January–July observations in 2015–2025 for species 35 and phenophase 205, covering 252 individual IDs at 157 stations. There were 13,811 negative, 3,669 positive and 65 uncertain reports. Of 1,109 plant-years, 736 contained a usable first-yes and preceding last-no bracket. A further 299 had no reported spring positive, 68 lacked a preceding negative and six had at least one same-day disagreement between definite statuses. The six conflict cases contained seven conflicting plant-days. There were 145 same-plant days with more than one report in the full extract. The API supplied 14,442 rows with an unspecified dataset code and 3,103 with the Nature’s Notebook mobile-app code. [Observation database](https://doi.org/10.5066/F78S4N1V)

## Paired test

Take the first definite yes in a plant’s season and the last definite no before it. Unknown statuses provide neither endpoint. For the main comparison, require both brackets to span at most seven calendar days and both plants to have identical definite visit dates between the earliest last-no and the latest first-yes. A first-yes date strictly before the other shrub’s last-no date establishes the direction under the recorded-transition assumptions. Overlap can contain either a tie or a genuine difference. The minimum calendar-date separation across the 30 strictly ordered cases ranged from one to eleven days.

The main sample includes 76 distinct pairs, 83 individual shrubs, 146 site-years and all eleven seasons. One station provided 156 of the 415 pair-years. The raw fraction resolved is 7.23%. For the site-balanced estimate, average pair indicators within each site-year, average those years within each site, then average sites. Resampling whole sites preserves dependence between pairs that share plants or years. The interval uses 20,000 such resamples. Leaving out one station at a time gave 10.72% to 13.75%. Neither interval design makes volunteer stations a random sample of all lilacs.

| Maximum bracket and visit rule | Sites | Pair-years | Strictly ordered | Site-balanced ordered |
|---|---:|---:|---:|---:|
| 7 days, matched dates | 34 | 415 | 30 | 13.35% |
| 3 days, matched dates | 24 | 331 | 28 | 25.02% |
| 14 days, matched dates | 38 | 452 | 31 | 10.02% |
| 7 days, schedules may differ | 34 | 423 | 35 | 14.48% |

The membership of the sensitivity panels changes with the visit rule. The differences between rows therefore combine observation resolution and sample composition.

## Can last spring’s order predict the next?

The same pair met the seven-day matched-visit rule in two consecutive springs 298 times. In 276 cases the first spring gave no strictly distinguishable order. The remaining **22 comparisons at five sites** provided an earlier shrub to predict. Three next springs confirmed that direction, zero showed a strict reversal and **19 remained unresolved**. The empirical range for the fraction that repeated is 3/22 to 22/22. The site- and year-balanced range is **45% to 100%**. These are identification bounds formed by varying the unknown outcomes. They are not confidence intervals. Of the 22 comparisons, 15 came from one station. The observations are too sparse to establish a reliable recurring leader. Permitting different schedules produced three confirmations, three reversals and 21 unresolved targets.

## Scope

The data resolve differences between reported stages for a subset of pairs carrying the same cultivar label. Physical genotype, microhabitat, plant age, pruning, observer identity and true unobserved onset are unmeasured here. A recorded bracket assumes accurate scoring and no missed earlier flowering episode. Two plants at one registered site may grow under different conditions. The study estimates the fraction distinguishable under the visit and reporting rules. True asynchrony can exceed that fraction. The archive does not identify a biological mechanism for variation or establish that overlapping windows represent synchronous flowering.

The historical lilac publication documents variable definitions and some reporting aggregated across plants. The present analysis uses later dated, individual status records. Beiter and Crimmins evaluated phenological order between species. The present test asks whether the order of two plants of one named cultivar can be resolved and forecast. A separate published analysis of lilac records examined geographic and temporal inconsistencies. The prior-art file also lists the existing BIO-10077 work on willow flowering overlap, within-plate lifespan variation and measurement-error identification. [Historical archive](https://doi.org/10.1038/sdata.2015.38) · [Between-species order study](https://doi.org/10.1007/s00484-023-02477-5) · [Lilac quality-control study](https://doi.org/10.1371/journal.pone.0140811)

## Prospective field test

At 12 new gardens, follow one preselected pair of separately tagged ‘Red Rothomagensis’ shrubs of documented cutting provenance for two consecutive springs. The prediction is that at least **three of 24 pair-springs** will have strictly separated threshold windows. Photograph and score both plants each morning from before either crosses until both have crossed. Use two independent scorers unaware of the other score and the previous year’s order. Retain disagreements as uncertain. Require agreed negative and positive endpoints no more than two days apart in each plant and report incomplete coverage if any of the 24 pair-springs lacks such brackets. Zero, one or two strict separations would refute the prediction in a complete cohort. This prospective criterion was selected after the archive analysis and awaits new measurements.

## Sources and reproduction

Data were provided by the USA National Phenology Network and the many participants who contribute to its Nature’s Notebook program. USA National Phenology Network. 2026. *Plant and Animal Phenology Data*, Status and Intensity, January 1 to July 31 in each of 2015–2025. USA-NPN, Tucson, Arizona. Accessed December 2, 2026. The data are licensed under CC BY 4.0. This bundle selects observations, removes geospatial and other unused fields, and supplies derived tables. `sources.json` records each original query and response checksum. The public source is revisable. The included snapshot pins the six fields used for reconstruction. [Dataset DOI](https://doi.org/10.5066/F78S4N1V) · [Terms and attribution](https://www.usanpn.org/about/terms) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Run these commands from the artifact directory with the pinned NumPy installed. The SQLite verifier independently rebuilds every bracket, pair, next-year classification, site mean and reported interval. Two complete downloads produced identical raw hashes for all eleven annual requests and reproduced all five result files byte for byte.

```sh
python analyze.py observations.csv.gz /tmp/lilac-order-replay
python verify.py observations.csv.gz sources.json /tmp/lilac-order-replay
```

To audit the mutable service against the archived version, use `python fetch.py /tmp/lilac-source --expect sources.json --raw-dir /tmp/lilac-annual`, then run `python verify.py /tmp/lilac-source/observations.csv.gz sources.json /tmp/lilac-order-replay --raw-dir /tmp/lilac-annual`. An update to the observation history can cause the checksum comparison to stop. The bundled snapshot remains replayable offline.
