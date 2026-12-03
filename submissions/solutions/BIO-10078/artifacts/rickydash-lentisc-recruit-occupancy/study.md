# Where did lentisc seedlings survive their first summer?

At Garrapilos in southern Spain, 38 surviving *Pistacia lentiscus* seedlings occupied **16** protected sowing stations. Given where 135 seedlings emerged, spreading the observed survivors at random within their sowing period and microhabitat would have occupied **22.33** stations on average. At a second woodland, El Puntal, two later cohorts also occupied fewer stations than expected. Both later counts fell within their reference intervals. This comparison measures the distribution of living recruits across small patches. [Garrapilos field study](https://doi.org/10.1111/mec.14850) · [El Puntal field study](https://doi.org/10.1111/1365-2745.14260)

| Field cohort | Complete stations | Emerged | Autumn survivors | Occupied stations | Expected occupied | Reference 95% interval | Occupancy deficit | Lower-tail probability |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Garrapilos 2014–15 | 52 | 135 | 38 | 16 | 22.33 | 20–25 | 28.4% | 0.000021 |
| El Puntal 2018–19 | 28 | 47 | 18 | 6 | 7.77 | 6–9 | 22.8% | 0.0771 |
| El Puntal 2019–20 | 32 | 79 | 25 | 10 | 11.17 | 9–13 | 10.5% | 0.2384 |

The deficit is (expected − observed) / expected. In absolute terms, the shortfalls were 6.33, 1.77 and 1.17 stations. Those correspond to 12.18, 6.32 and 3.66 fewer occupied stations per 100 complete stations. The reference interval describes the allocation of survivor labels at fixed totals within the observed woodland. Estimating variation across woodlands requires independently sampled sites.

## Question and historical data

The two original studies measured emergence and seedling survival by microhabitat and included station effects in their survival models. González-Varo and colleagues also compared dispersal periods. Quintero and colleagues followed a later field series across two growing seasons. Here we ask a distinct question on open botany card BIO-10078. With the same number of survivors, how many experimental stations retained at least one seedling, given the distribution of germinants? The analysis protocol was pinned after inspecting the published studies, design fields and missingness, and before computing these occupancy comparisons. [Problem](https://unsolvedscience.org/problems/#BIO-10078) · [Pinned protocol](https://github.com/RickyDash/unsolved-science/blob/7d0d7af27580a0ea35d961e5ffcb5a1a97b7d5ad/research-handoff/checks/lentisc-recruit-occupancy-plan.md)

Garrapilos supplied nine sown seeds per station-period. The three sowing periods spanned October 2014 through February 2015. The first-autumn assessment ended in October 2015. El Puntal used 16 seeds per station-season. We matched the authors' end-of-emergence and first-October censuses by the seed ID, planting position, habitat, station, cohort and cumulative emergence. A physical location can contribute records in multiple sowing periods or years. Each table row above uses a distinct seed cohort. The two El Puntal cohorts share one woodland. [Garrapilos ledger](https://doi.org/10.5061/dryad.3c4n8nc) · [El Puntal ledger](https://github.com/elequintero/MS_P.lentiscus_demography/blob/b5eaed83c63591b214b30dfcaf87dfd6058efd2b/data/seedling_emergence.csv) · [Authors' first-summer census rule](https://github.com/elequintero/MS_P.lentiscus_demography/blob/b5eaed83c63591b214b30dfcaf87dfd6058efd2b/code/Prob.surv.1st.summer.Rmd)

Within each habitat and sowing period, the reference holds fixed every station's germinant count and the total number surviving. It counts every way to assign the observed number of survivor labels to those germinants without replacement. The chance that a station with g germinants receives none of K surviving labels among G germinants is C(G − g, K) / C(G, K). Summing the complementary probabilities gives the expected number of occupied stations. We calculated the full distribution by counting allocations and combining strata. The lower tail includes the observed count. A small tail probability identifies departure from exchangeability under these margins.

## When did concentration appear?

| Field cohort | Stations with emergence, observed / expected from sown seeds | Stations with survivors, observed / expected from sown seeds | Stations with survivors, observed / expected from actual emergence |
| --- | ---: | ---: | ---: |
| Garrapilos 2014–15 | 45 / 47.57 | 16 / 22.19 | 16 / 22.33 |
| El Puntal 2018–19 | 16 / 21.75 | 6 / 10.63 | 6 / 7.77 |
| El Puntal 2019–20 | 17 / 27.30 | 10 / 13.46 | 10 / 11.17 |

At Garrapilos, accounting for which stations had germinants barely changed expected autumn occupancy. Each sowing period showed fewer occupied stations than expected after emergence, with 5 versus 6.54 early, 6 versus 8.22 in the middle period and 5 versus 7.57 late. At El Puntal, much of the difference between autumn occupancy and a random allocation over all planted seeds was already present when seedlings emerged. Conditioning additionally on emergence within 84 days of sowing versus later gave deficits of 27.4%, 22.9% and 9.9%. Two Garrapilos germinants had unknown timing and formed a separate group.

## Damaged and missing stations

The Garrapilos file contains 71 station-periods. Eighteen were disturbed, and two seed histories were missing at one other station. The primary analysis uses the 52 stations with complete, undisturbed histories. Adding the partly recorded station under all nine possible joint emergence and survival states for its two unknown seeds gave deficits between 26.2% and 27.2%. At El Puntal the October records were censored for all 16 seeds at two of 30 stations in the first cohort and three of 35 in the second. Using only known complete-station counts, the possible numbers occupied across all originally sown stations are 16–35 of 71 at Garrapilos, 6–8 of 30 at El Puntal in 2018–19, and 10–13 of 35 in 2019–20.

The sowing experiments bypassed natural seed arrival and protected the seeds with mesh. Water availability, substrate, pathogens, maternal traits and interactions among seedlings could each change the distribution within habitat. The experiment supplies no randomized density gradient or separate measure of these mechanisms. The result applies to one first-summer transition in these planted cohorts. It cannot establish density-dependent regulation, a disperser effect, or later adult abundance.

## Independent reproduction

The primary implementation enumerates how many seeds from each station could receive a survival label. A second implementation reads both original files anew, matches the censuses in SQLite and counts allocations by subsets of stations. It reproduced all 112 complete station-cohort records, nine stage distributions, three Garrapilos period distributions, all 169 associated occupancy probabilities, the three timing checks and all nine missing-seed completions. Source checksums, licenses and the exact archive versions are in `sources.json`. The inputs preserve the original file bytes.

```sh
python -m pip install -r requirements.txt
python analyze.py input /tmp/lentisc-occupancy
python independent.py input /tmp/lentisc-occupancy /tmp/lentisc-occupancy/independent.json
diff -r results /tmp/lentisc-occupancy
python -B check_prospective.py
```

## Separate future field test

At three or more new Mediterranean woodlands, the prediction is a mean relative deficit of **at least 10%** after accounting for the number of germinants at each station and survivors in each habitat. The protocol specifies a randomized station layout and viable seeds from at least ten donors per woodland. Register at least ten nine-seed stations in each of three habitats per woodland, monitor emergence, and assess survival in the first October after summer. A qualifying field trial with an equally woodland-weighted deficit below 10% falsifies the prediction. The independent woodland trial remains pending.

Use roster columns `woodland,habitat,station,seed,mother` and assessment columns `woodland,habitat,station,seed,emerged,alive_october`. Habitat values are `tree`, `fruiting_shrub` and `other_shrub`. Scores of zero or one represent an observed outcome. Use a blank or `NA` for unresolved outcomes and retain the original roster. Each habitat needs at least eight complete stations and 80% coverage. Each woodland needs at least eight autumn survivors. Run `python prospective.py roster.csv assessments.csv` to score the trial.
