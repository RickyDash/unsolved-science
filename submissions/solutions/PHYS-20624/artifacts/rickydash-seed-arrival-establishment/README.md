# Seed arrival and first-year establishment in Costa Rican restoration plots

At six sites in southern Costa Rica, a species could produce a surviving seedling after sowing even when two years of seed trapping recorded none of its seeds. This occurred in 23 of 42 species-by-site combinations in plots planted with tree islands and in 30 of 42 under natural regeneration. A seed trap and a seed-addition trial measure different stages of recruitment. The comparison quantifies their disagreement in the same plots and for the same taxa.

## Question and relation to existing work

The audit of PHYS-20624 proposed a field comparison between applied nucleation (tree islands) and passive regeneration with explicit recruitment and survival outcomes. San-José et al. measured seed deposition. Joyce et al. independently measured emergence and survival from supplied seeds at overlapping sites. Their papers already document differences among restoration treatments. Here we link the two sets of observations by site, treatment and species and ask how often two years of trap non-detection coexist with first-year survival after sowing. The field campaigns share the restoration experiment and some investigators. The two archives are complementary measurements within the same system. [Restoration agenda](https://doi.org/10.3389/fenvs.2023.1353829) · [Audit, PR #1355](https://github.com/Okidoki9903/unsolved-science/pull/1355) · [Seed rain study](https://doi.org/10.1002/oik.11914) · [Seed addition study](https://doi.org/10.1111/1365-2664.70116)

## Field design and join

Seed traps were monitored from March 2021 through February 2023, roughly two decades after restoration began. Each 0.25 ha plot had 16 traps of 0.5 m², giving 8 m² of nominal catch area per plot. The seed-addition experiment sowed eight animal-dispersed, later-successional tree species during 2021–2022. Four stations per plot received 7–11 seeds per species per station. Seedlings were monitored for approximately 12–15 months. [Seed rain archive, version 436925](https://doi.org/10.5061/dryad.cc2fqz6mt) · [Seed addition archive, version 371187](https://doi.org/10.5061/dryad.cfxpnvxjp)

The six common site codes are EC, JG, LL, MM, OM and SG. BB occurs only in the trap archive and SC only in the sowing archive. The primary analysis uses the seven experimental species whose codes also occur in the complete seed-rain file. Erythroxylum macrophyllum (ERY_MAC) is treated separately because its code is absent throughout that file. Every retained species had all four experimental stations in both treatments at all six sites. The trap-location roster confirms traps 1–16 for every included plot. A missing species in the corresponding plot's seed-count table is a zero recorded catch.

We first reconcile emergence and survival at the station level. Every missing survival row has zero emerged seedlings in the emergence file. Every observed survival denominator equals the emergence count for that station and species. A cell scores positive for establishment if any added individual survived to the final census. We then compare that indicator with any seed captured in the 16 traps. The treatment contrast is the difference between the fractions of all seven species in each state of interest, paired by site. Each site has equal weight.

## Joint observations

| Treatment, 42 species-site cells each | Seed caught, survivor | Seed caught, no survivor | No seed caught, survivor | No seed caught, no survivor |
| --- | ---: | ---: | ---: | ---: |
| Applied nucleation | 13 | 3 | 23 | 3 |
| Natural regeneration | 9 | 0 | 30 | 3 |

For the “no seed caught, survivor” combination the contrast was −16.7 percentage points (54.8% versus 71.4%). Four sites had a negative difference and two tied. Omitting one site at a time gave differences from −20.0 to −8.6 points. Among combinations with a surviving added seedling, 23 of 36 (63.9%) in tree islands and 30 of 39 (76.9%) in passive regeneration had no recorded seed catch. These percentages have different denominators from the primary treatment contrast.

Requiring a survivor at two or more stations gave 21 of 42 versus 26 of 42 with no trap catch (−11.9 points). Including the eighth sown species as undetected everywhere gave 29 of 48 versus 36 of 48 (−14.6 points). Species tables and the six individual site contrasts are in `results.json`.

## Limits

A zero expresses non-detection in 8 m² over the sampled period. Seeds may have arrived elsewhere, arrived outside the trapping window, or come from local fruiting trees. The two field methods sample different locations within plots. The seed-addition team screened seeds for viability, removed pulp and placed seeds at known positions. A surviving sown seed measures establishment under those conditions. The ratio of sown survivors to trapped seeds would have no cohort interpretation. This analysis estimates neither natural recruitment per hectare nor the dispersal vector, seed limitation rate, long-term survival, or treatment-wide restoration success. The paired contrasts describe six sites and seven selected taxa. Uncertainty beyond them remains substantial.

## Reproduction

From this directory with Python 3.12, run the following commands. The version endpoints are public. Dryad regenerates ZIP timestamps at download, so `analyze.py` checks each CSV member against Dryad's SHA-256 digest. Two separate archive downloads produced identical results. The four member digests are embedded at the top of the script. Both datasets are released under CC0 1.0. The analysis uses only the Python standard library.

```sh
curl -fLsS 'https://datadryad.org/api/v2/versions/436925/download' -o rain.zip
curl -fLsS 'https://datadryad.org/api/v2/versions/371187/download' -o addition.zip
python analyze.py rain.zip addition.zip > rerun.json
diff -u results.json rerun.json
```

## Standing stems at the same plots

A third field campaign mapped established stems across the same 12 restoration plots in June–July 2022, during the trap study. We tested whether a taxon with no seed captured but at least one surviving sown seedling was also recorded as a standing sapling or tree. The match uses the same seven named taxa and the same 84 site-by-treatment-by-species combinations as the primary comparison. All seven binomials in Joyce et al.'s documentation agree with the census species dictionary. [Schubert et al. field study](https://doi.org/10.1002/eap.3053) · [Census data, Dryad version 414438](https://doi.org/10.5061/dryad.s7h44j1gc)

| Among trap-zero combinations with a surviving sown seedling | Tree islands | Natural regeneration |
| --- | ---: | ---: |
| Qualifying species-by-site combinations | 23 | 30 |
| At least one census sapling or tree, ≥1 cm diameter at breast height | **9/23** | **7/30** |
| At least one census tree, ≥5 cm diameter at breast height | 1/23 | 1/30 |
| At least one census individual, including seedlings ≥20 cm tall | 19/23 | 19/30 |

The census surveyed 2,142–2,304 m² per plot. Each trap array sampled 8 m². Summing the reported number of individuals, we included only observations classified by the authors as empirical and of recruit origin. Every surveyed plot and all seven taxon names are checked before filling an unrepresented species-size combination with a zero. The archive has one zero-count tree row for *Trophis mexicana* with a recorded diameter of 13.3 cm in tree islands at MM. We use its reported count of zero. Counting it as one would add a sapling-or-tree detection and a tree detection to a trap-positive combination. Every result in the table above would be unchanged. [Cell-level results and site breakdown](standing_results.json)

This comparison establishes standing presence on the census date at the specified size thresholds. Stem ages and parentage are unknown. The census was taken during the seed-addition campaign, and identifiers cannot link its individual stems to the sowing stations. The small-seedling sensitivity is particularly open to overlap. Trap zeros indicate local non-detection during the two-year collection period. A standing stem may have arrived years earlier. The three outcomes describe different samples and cannot yield a cohort recruitment rate.

With the two ZIPs downloaded above, run the following additional check in the same directory. It uses the same standard-library implementation of the seed panel and verifies the digests of the three census files.

```sh
curl -fLsS 'https://datadryad.org/api/v2/versions/414438/download' -o census.zip
python standing.py rain.zip addition.zip census.zip > census-rerun.json
cmp census-rerun.json standing_results.json
```
