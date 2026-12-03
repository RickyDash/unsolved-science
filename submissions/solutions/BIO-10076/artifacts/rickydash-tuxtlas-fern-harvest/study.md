# Paired absence of two sown tree species at the Los Tuxtlas field harvest

Three of 20 paired ten-seed lots had no harvest specimen of either species in their shared physical subplot (15%). Re-pairing the very same lots between different fenced plots under the same fern treatment gave a mean of 7.5%. The observed excess was **7.5 percentage points**. Omitting parent plot 8 reduced it to zero. This is a finite comparison of terminal harvest records from a single Mexican restoration experiment. [Experimental study](https://doi.org/10.1111/1365-2664.70091) · [Pinned data release](https://doi.org/10.5281/zenodo.15564794)

## What the field team measured

Beltrán and colleagues sowed *Sapindus saponaria* and *Cymbopetalum baillonii* on 16 June 2019 in fern-dense, open-canopy restoration plots. Each analytical block had ten seeds of each species in each combination of frond cover (covered or exposed) and root competition (protected or unprotected). The researchers used separate marked positions for each seed and harvested seedlings on 28 May 2021, 712 days later. Both wet- and dry-mass files identify the same 55 tagged field specimens. The other 23 records in each file came from the shade house. The files overlap in biological observations. They provide two ways to check the harvest ledger.

The authors' notebook pools 60 seeds in subplot 10.2 and 20 in 10.3 to form one analytical block. The allocation of these seeds to species and treatments within each of the two physical subplots is unavailable. The primary test therefore used physical subplots 6.3, 8.2, 15.3, 15.4 and 24.2 in four parent fenced plots. They contain 400 sown seeds by design. The archive identifies 28 field specimens of *Sapindus* and 16 of *Cymbopetalum* there. An empty lot means zero tagged specimens in the archived terminal harvest. The public Fern.csv contains a vegetation survey. The weekly seed-fate file named in the notebook is absent from the release. Earlier emergence, the cause of subsequent losses and completeness of terminal recovery for each individual cannot be reconstructed. [Analytical notebook](https://zenodo.org/records/15564794/files/FernInterference2024.6.html?download=1)

## Size and spatial scale of the association

Each pair contains one ten-seed lot per species at the same fern treatment. Each of the five subplots and four treatments receives equal weight. For the reference, keep the *Sapindus* lots in place and map the five *Cymbopetalum* subplots bijectively to different parent plots. Carry all four treatment labels together. All 24 admissible assignments preserve each species' observed treatment totals. The two subplots in parent plot 15 cannot be each other's cross-plot match.

| Fern treatment | Same subplot, jointly empty | Different parent plots, mean | Difference |
| --- | ---: | ---: | ---: |
| Fronds covered, roots protected | 1/5 (20%) | 6.67% | +13.33 pp |
| Fronds covered, roots unprotected | 1/5 (20%) | 6.67% | +13.33 pp |
| Fronds exposed, roots protected | 1/5 (20%) | 16.67% | +3.33 pp |
| Fronds exposed, roots unprotected | 0/5 (0%) | 0.00% | 0.00 pp |
| All four | 3/20 (15%) | 7.50% | +7.50 pp |

All three empty *Sapindus* lots coincided with empty *Cymbopetalum* lots. The latter species was absent from thirteen lots. The admissible cross-plot assignments ranged from 0% to 15% jointly empty, so an admissible assignment also attained the observed value. This range describes a finite reference distribution. It has no population confidence interpretation.

| Sensitivity check | Observed | Reference | Difference |
| --- | ---: | ---: | ---: |
| Omit parent 6 | 12.50% | 0.00% | +12.50 pp |
| Omit parent 8 | 6.25% | 6.25% | 0.00 pp |
| Omit parent 15 and both its subplots | 25.00% | 20.83% | +4.17 pp |
| Omit parent 24 | 18.75% | 6.25% | +12.50 pp |
| Include pooled block 10 | 16.67% | 8.33% | +8.33 pp |
| Omit the five numeric tags flagged for netting breaches in the authors' code | 15.00% | 7.50% | +7.50 pp |

At the individual-seed scale, taking one random seed from each ten-seed lot gives 79.60% with neither represented at harvest in the same subplot and 78.88% across parent plots, a 0.72 percentage point difference. These are products of two observed specimen-absence fractions. They describe two distinct seeds and do not require pairing their exact planting positions.

The recorded endpoint combines multiple demographic and measurement stages. Species were planted at distinct positions. These were selected fern-dense plots and any spatial association may include common environmental conditions, seed-source composition, sampling variation and recovery effort. The comparison cannot identify a benefit from physically separating sowings, a cause of seed loss, or a general fern-treatment effect. Four parent plots at one site offer little information about how the result transfers.

## Reproduction

The primary and prospective scorers use Python 3.12 and its standard library. Install the pinned NumPy release for the independent parser. Run these commands in this directory with a new output directory. The two gzip files decompress to the original CC BY 4.0 archive bytes, including the publisher’s line endings. Source authors, publisher MD5 values, SHA-256 values and file URLs are in sources.json.

```sh
python -m pip install -r requirements.txt
python analyze.py input /tmp/tuxtlas-scores
python verify.py input/InterFerWetMass.csv.gz /tmp/tuxtlas-scores
diff -r results /tmp/tuxtlas-scores
python -B -m unittest -v test_prospective
```

The primary implementation matches identities across the two files and enumerates admissible permutations with exact fractions. The independent implementation reads the wet ledger with NumPy and rebuilds all 48 lot counts in SQLite. It computes assignment weights and extrema by recursive counting over a used-plot mask. It checks 198 numeric fields in 11 comparisons and both source totals. Fresh downloads reproduced the three result files byte for byte. [Results](results/scores.json) · [Lot counts](results/lot_counts.csv) · [Independent checks](results/independent.json)

## A separate test at new sites

The registered prediction is an excess of at least five percentage points in joint terminal absence across at least two new tropical restoration sites. Each site must have at least eight distinct fenced parent plots, one physical subplot per parent, the same four fern conditions and ten individually tagged seeds per species and condition. Designate all sites, lots, tags and random planting positions before sowing. Check every registered position at day 712 within a 14-day window and record all recovered specimens. A completely observed trial scoring below the five-point margin falsifies the prediction. Insufficient coverage or unresolved terminal observations make it inconclusive. No new-site trial has yet been performed. [Registered design](https://github.com/RickyDash/unsolved-science/blob/3bd63e92e810d48110f67d84e1cdab6d45a2cd74/research-handoff/checks/tuxtlas-fern-harvest-plan.md)

To use prospective.py, seal the registration CSV before sowing with one row per seed and columns `site,parent,subplot,aboveground,belowground,species,tag,sown_date`. Use the full species binomials, the aboveground values `Covered` or `Exposed`, the belowground values `Protected` or `Unprotected`, an ISO calendar date and a tag unique within each site. Keep the dated allocation and field records with the trial. Supply a second CSV with `site,tag,survey_date,status`. Record `recovered` when a specimen was recovered or `checked_empty` when the marked position was examined and none was recovered. An untraceable tag or skipped survey is unresolved. Run `python prospective.py registration.csv census.csv`. The program scores sites equally and retains every registered lot. [Scorer](prospective.py) · [Scope of previous work](prior-art.json)
