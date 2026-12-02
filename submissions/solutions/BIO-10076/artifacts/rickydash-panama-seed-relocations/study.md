# Can the first move of a tagged palm seed predict its next recorded location?

For **174 seeds from 29 starting coordinates**, a model using the first observed movement had an origin-balanced root-mean-square (RMS) location error of **24.260 m**. A model using only the average second movement from earlier tracks had an RMS error of **24.249 m**. The difference was **+0.011 m**. Leaving out one starting location and fitting the models again gave differences from **−0.064 to +0.096 m**. The data show little change in positional accuracy from this linear first-movement term. They do not establish that successive dispersal events are independent.

## Observations

Jansen and colleagues tracked *Astrocaryum standleyanum* palm seeds carried by scatter-hoarding rodents in tropical forest on Barro Colorado Island, Panama. Their larger experiment offered 589 seeds at 52 stations. The published Movebank trajectories cover the 224 seeds followed over successive relocations. The authors reported initial and ultimate dispersal distances, repeated caching and survival. A second study compared the density of adult palms around observed and simulated cache locations. Here the target is the geographic location of one further recorded move. [Field study](https://doi.org/10.1073/pnas.1205184109) · [Directed dispersal study](https://doi.org/10.1111/ele.12000) · [Tracking method](https://doi.org/10.1007/s11258-012-0054-0)

The event table contains 1,649 fixes with matching individual and transmitter records, dates, and UTM zone 17N coordinates recorded to the metre. All 224 first UTC dates matched the deployment table. We excluded five tracks that assigned different coordinates to the same timestamp and nine without two successive changes of location. This left 210 chains from 34 distinct recorded starting coordinates. The archive has no per-fix burial or fate field and no separate station identifier. Seeds were deployed from May 16 to July 16, 2010. Relocations could be recorded later. [Movebank record](https://doi.org/10.5441/001/1.9t0m888q)

## Forecast

Use one sequence per seed, from its deployment-day point P0 to the first distinct observed position P1 and the next distinct position P2. Consecutive repeats of one recorded position contribute a single location. The first departure vector is P1−P0. The forecast is made at the recorded date of P1. Its target is P2, conditional on a second recorded move.

For each target, train on other seeds whose P2 was already recorded on an earlier UTC calendar day and whose initial coordinate was more than 50 m from the target’s origin. Each training origin receives the same total weight. Score a target only with at least twelve training seeds at five origins. Of the 210 chains, 174 met these criteria. The actual training sets ranged from 21 to 172 seeds and from five to 31 origins. All models used the same targets. Re-use of earlier training seeds across forecasts creates dependence.

The drift model adds the weighted mean of earlier second moves to P1. The vector model adds a term proportional to the target’s first move minus the weighted training mean first move. A single signed coefficient acts on east and north components, with separate east and north intercepts. Weighted least squares estimates the coefficient from past seeds. Its value varied from −0.156 to +0.0013 across the main fits. The two fixed forecasts either retain P1 or repeat the first displacement once in full. To summarize RMS error, average squared Euclidean errors within each target origin, average origins equally, then take the square root. Mean Euclidean error uses the same weights.

| Next-position forecast | Origin-balanced RMS error, m | Origin-balanced mean error, m |
|---|---:|---:|
| Earlier mean displacement | 24.249 | 16.737 |
| Earlier mean plus fitted first-move term | 24.260 | 16.639 |
| Keep last recorded position | 23.858 | 16.012 |
| Repeat first move in full | 38.887 | 28.059 |

Repeating the full first move produced **1.63 times** the RMS error of retaining P1. The fitted term gave a smaller mean Euclidean error than drift by 0.097 m, while RMS error increased by 0.011 m. These small differences describe the aggregate scores at this site. They are well below the precision of any individual field fix. The recorded directions need not be biologically uninformative for other targets, including the density of adult trees at a destination.

## Sensitivity

| Training and target rule | Scored seeds | Test origins | Vector minus drift RMS error, m |
|---|---:|---:|---:|
| 50 m buffer, UTC dates | 174 | 29 | +0.011 |
| Exclude only the identical origin | 174 | 29 | +0.029 |
| 100 m buffer | 172 | 29 | +0.098 |
| First move at least 10 m, 50 m buffer | 90 | 24 | −0.373 |
| Local calendar dates, 50 m buffer | 166 | 28 | +0.009 |

The 10 m panel restricts both training and target seeds using information available at P1. Eight tracks change deployment-day eligibility when converting to the local calendar. In a diagnostic restricted to the 139 targets with a further distinct fix after P2, the original forecasts gave a vector-minus-drift difference of +0.032 m across 27 origins. That diagnostic selects on later follow-up. Deleting each main test origin from both training and evaluation and repeating the procedure left 152–173 targets at 27–28 origins. The deletion range is a robustness calculation. An independent-island sampling interval would require data from additional places.

## Limits

The published locations describe a selected subset of the original release experiment. The number, timing and positions of moves between recorded fixes are unknown. A terminal record can represent several fates. Neither the carrier nor seed burial is known from these two CSVs at each step. Tape-and-compass measurements for shorter displacements and GPS fixes at longer distances have different errors. Adjacent displacement vectors share P1, so error in that position can induce apparent retracing. A spatial buffer at the starting coordinates cannot rule out overlapping later paths or shared rodents. These results apply to forecasting observed positions at this island, with one linear term and a specified loss function. They do not identify disperser decisions, ultimate dispersal distance or a recruitment effect.

## Prospective field test

In an independent tracking cohort of the same palm in comparable forest, predict that repeating the first movement in full will have **at least 1.20 times** the origin-balanced RMS error of holding the first observed relocation fixed. Preselect at least 15 release locations and obtain at least 100 eligible seeds with two documented relocations across those locations. Register the tracking schedule, criteria for a confirmed location and treatment of ties in advance. Obtain two independent position fixes at each recorded location, retain timestamps and record burial, detached tags and other observed fates separately. Issue both point forecasts at P1 before observing P2. Report tracking losses and compute the ratio using the same equal-origin weighting. A ratio below 1.20 refutes the prediction in a complete cohort. This threshold was chosen using the archived result. The prospective cohort has yet to be observed.

## Reproduction and credit

Jansen PA, Hirsch BT, Emsens W-J, Zamora-Gutierrez V, Wikelski M and Kays RW (2012). *Data from: Thieving rodents as substitute dispersers of megafaunal seeds*. Movebank Data Repository. Three checksum-pinned files are provided under CC0, including the archive’s original readme. The compressed CSVs expand to the original bytes. The plan and exact search record accompany the study. [Data package](https://doi.org/10.5441/001/1.9t0m888q) · [CC0](https://creativecommons.org/publicdomain/zero/1.0/)

From this directory, run the commands below with the pinned NumPy version. The independent reconstruction orders and filters the fixes in SQLite and fits both coordinate components using a stacked least-squares design. It checks the 210 eligible chains, 776 panel-specific forecasts, 139 origin-level summaries, and all 29 refits that omit one starting location. A second source download reproduced all three inputs and all five result files byte for byte.

```sh
python analyze.py inputs /tmp/palm-seed-replay
python verify.py inputs /tmp/palm-seed-replay
```

To replay from the repository, run `python fetch.py /tmp/palm-seed-inputs`, then pass that directory as the first argument to both commands.
