# Seed traps and later standing seedlings in Coto Brus

A tree species caught in a seed trap in 2012–2013 did not consistently have a higher density of seedlings in that quadrant when the same restoration plot was surveyed in 2015. Twenty-three of 27 matched plot–taxon comparisons had zero seedlings of the matched taxon in all four quadrants. The remaining four comparisons contained six seedlings in total. The data can measure a spatial association in this sample. They contain no seed-to-seedling cohort identities. [Reid et al. seed archive](https://doi.org/10.7291/D18Q3G) · [Holl et al. recruit archive](https://doi.org/10.7291/D1FD49)

## Spatial comparison

Reid et al. monitored seed rain in twelve 0.25 m² traps per plot from 15 February 2012 through 14 February 2013. The three traps at each station were situated along a permanent vegetation transect. Holl et al. surveyed standing seedlings from 20 to under 100 cm tall in June and July 2015. In the natural-regeneration and plantation treatments, each of four quadrants had a transect containing ten 2 m² seedling quadrats. The two field archives identify the site, treatment and permanent sampling replicate. Matching these codes establishes a common quadrant. The trap footprint and seedling census area differ. [Seed-trap design](https://doi.org/10.1890/14-1399.1) · [Seedling survey](https://doi.org/10.1111/1365-2664.12814)

The primary test compares detection and nondetection quadrants **within the same site, treatment and taxon**. A seed nondetection means no catch of that taxon in the archived records for that quadrant. To establish that a quadrant was represented, we required a record of some taxon in each survey and four represented quadrants per standard plot. Both tables record positive abundances. This conservative rule retained all ten plantation plots and five of ten natural-regeneration plots. A genuinely empty sampled quadrant and a missing quadrant cannot be distinguished from the positive records alone. The retained sample can favor plots with more recruits.

We used uniquely matching archive codes for named tree taxa, ignoring the underscore separating genus and species abbreviations in the recruit data. The four originally planted species were excluded. Codes exist somewhere in both inventories, including outside the primary plots. We preserved the seed archive's spellings in the crosswalk. Unresolved or unmatched codes, pooled genus-level juveniles such as Cecropia, and names that would require an inferred synonym are outside the main test. A complete biological inventory could support a larger comparison.

We required that at least one quadrant caught the focal taxon and at least one did not. For each informative comparison we calculated the mean count per 100 m² in each group and subtracted the latter from the former. Each taxon has equal weight within a plot, each informative plot has equal weight within its site, and each informative site has equal weight in the overall mean. The treatment-specific means below use their own eligible sites. All counts, locations and matches appear in the output files.

| Panel | Sites | Plots | Informative strata | Strata with zero seedlings | Difference, seedlings per 100 m² |
| --- | ---: | ---: | ---: | ---: | ---: |
| Natural regeneration and plantation | 8 | 13 | 27 | 23 | −0.0781 |
| Natural regeneration | 5 | 5 | 8 | 7 | +0.6667 |
| Plantation | 8 | 8 | 19 | 16 | −0.6771 |
| Applied nucleation, matched island size | 8 | 8 | 14 | 13 | +3.1250 |

The primary panel covered eight tree taxa. Densities averaged 0.3125 seedlings per 100 m² in seed-detection quadrants and 0.3906 in nondetection quadrants. The difference in the fraction of quadrants containing at least one seedling was +1.56 percentage points. One site had a positive density contrast, two had negative contrasts and five had zero. Omitting one site at a time gave differences from −0.2083 to +0.0298 seedlings per 100 m². These are sensitivity bounds for the observed sites. Equal weighting of the 27 strata gave −0.0617.

Allowing archive-classified shrubs and palms with exact codes added no informative stratum in the standard plots. In island plots we compared A and B within the same medium or large island size, using six or seven 2 m² seedling quadrats per transect, respectively. All seven seedlings contributing to the island difference belonged to one taxon at one site. Omitting that site reduced the difference to zero. The island comparison provides little independent support for a positive spatial association.

## Why this approach ends here

The absence of a consistent positive contrast is an empirical limitation of these two archives. The six seedlings in informative standard-plot strata provide little leverage to distinguish a weak spatial association from loss of a seed-deposition pattern. A seedling present in 2015 might have established before the seed survey, and seeds could arrive after trapping stopped. Traps sampled 0.75 m² at each station. A missed species could still have reached the quadrant. Local fruiting adults, canopy conditions and unmeasured survival can affect both surveys. The effect of density-dependent regulation on establishment remains unidentified.

The original papers report treatment effects and species composition. A separate Coto Brus study used 3.5 years of seed rain and establishment data to investigate the seed-to-seedling transition. Another quantified spatial and temporal variation in seed deposition. Our result concerns a fixed pair of older archives and matched locations within plots. The broader association between seeds and seedlings has also been examined in other forests. [Coto Brus transition study](https://doi.org/10.1002/eap.2139) · [Coto Brus deposition study](https://doi.org/10.1111/1365-2664.13907) · [Independent multiscale study](https://doi.org/10.1111/j.1365-2745.2005.01004.x)

## Reproduction

Use Python 3.12.14. The archive contains the four original CC0 files, including both authors' sampling protocols. Each member is verified against its Dryad SHA-256 digest. NumPy supplies the station-level arithmetic in the main analysis. The independent implementation uses SQLite joins and grouped counts on the original tables.

```sh
python -m pip install -r requirements.txt
python analyze.py --out-dir /tmp/coto-local
python check.py --result-dir /tmp/coto-local
python analyze.py --download --out-dir /tmp/coto-fresh
diff -qr /tmp/coto-local /tmp/coto-fresh
for file in matched_taxa.csv contrasts.csv metrics.json; do cmp "$file" "/tmp/coto-local/$file"; done
```

The second implementation verified all 11 crosswalk entries, 42 informative strata including the separate island comparison, station memberships and the five reported panels. All three outputs reproduced byte for byte from a fresh download. The Graveyard entry uses the project's dead-end schema. Its novelty and impact assessment is preserved in `assessment.json`. [Seed data mirror](https://zenodo.org/records/4731122) · [Recruit data mirror](https://zenodo.org/records/4731098)
