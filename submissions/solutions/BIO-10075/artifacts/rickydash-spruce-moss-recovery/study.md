# Did depleted moss cover recover when summer water levels rose at SPRUCE?

Fifteen enclosure-years at the Minnesota SPRUCE field experiment met two conditions. The previous October’s identified *Sphagnum* cover was below 50%, and the July–August water surface had risen at least 10 cm compared with the preceding summer. In **zero of 15** did moss cover gain 10 percentage points by October. Four showed smaller gains of 2.4 to 3.6 points. One enclosure rose from 5.6% cover before the event to 4.4% that October and 23.4% the next. A one-autumn recovery criterion would miss that delayed gain. The observations come from seven enclosures at one bog during three summers. [Field episodes](results/episodes.csv) · [Moss survey](https://doi.org/10.25581/spruce.049/1426474) · [Well measurements](https://doi.org/10.25581/spruce.079/1608615)

## What was compared

The original experiment exposed a northern Minnesota bog to five levels of warming and two atmospheric CO₂ treatments. Norby and colleagues described an early loss of moss cover and saw no recovery during cooler, wetter spring conditions in the first three treatment years. Later publications and the project’s 2024 report document continued cover or productivity losses with warming. This test asks a narrower question about the subsequent field record. After an already depleted enclosure experienced a measured rise in summer water level, how much did cover change one and two autumns later? [Original field paper](https://doi.org/10.1002/ece3.5722) · [Subsequent shading study](https://doi.org/10.1002/ece3.10542) · [2024 report, Figure 5](https://mnspruce.ornl.gov/sites/default/files/application/pdf/2024-09/TESSFA%20Annual%20Report%202024.pdf) · [Eight-year community study](https://doi.org/10.1029/2024JG008511)

The field team visually estimated ground cover in 25 permanently marked 5 × 5 cm spots per enclosure each October. The response sums three groups in the public plot averages. They are *S. angustifolium/fallax* in hollows, *S. angustifolium/fallax* on hummocks and *S. magellanicum* on hummocks. A separate category can contain other *Sphagnum* or lichen. The field team assessed each spot to the nearest 10%. The analysis uses the plot averages as released. Spot-level observations and observer uncertainty are unavailable in these files. [Cover observations](input/cover.csv) · [Field documentation and source versions](sources.json)

Consider all eight enclosures assigned positive warming, under ambient or elevated CO₂. For each target year from 2019 through 2024, register the enclosure if its previous October cover was below 50%. Average available daily water elevations in July and August, requiring at least 25 observed days in each month in both summers. Use the change in absolute water-surface elevation above sea level at the same gauge. Annual normalization to the local hollow can use a reference date after August. The separately published environmental summaries round water level to 0.1 m. The original daily gauge release records elevations to 0.001 m. [Design fixed before scoring](design.md) · [Summer water totals](input/water-months.csv) · [Environmental summary release](https://doi.org/10.15485/3018646)

Compare the October in the target year and the following October with the same pre-event cover. A gain of at least 10 points in the first autumn is an immediate recovery. Reaching that margin in both autumns is a sustained recovery. The 10 cm exposure and 10-point response are operational thresholds. The first comparison year follows the original 2016–2018 discovery period. The final October observation is in 2025. [Registered comparisons and scores](results/scores.json)

## Result

Of 48 candidate enclosure-years, 36 qualified on previous cover. All 36 had sufficient daily gauge measurements and two later cover observations in the main releases. Fifteen had a water-level rise of at least 10 cm. They occurred in 2020, 2022 and 2024. The other 21 cover-depleted enclosure-years included one immediate and sustained recovery. It occurred in 2021 at plot 13, where cover rose from 36.7% to 47.5% and then to 50.0%, despite a lower mean summer water level in 2021. [All 36 records](results/episodes.csv)

| Year of qualifying rise | Enclosures | Mean change that autumn (points) | Mean change the following autumn (points) | Sustained recoveries |
| --- | ---: | ---: | ---: | ---: |
| 2020 | 2 | −14.20 | −14.80 | 0 |
| 2022 | 7 | −3.31 | −7.11 | 0 |
| 2024 | 6 | −2.29 | −1.83 | 0 |

Giving each of the three event years equal weight, mean cover change relative to the baseline was **−6.60 points** in the first autumn and **−7.91** in the following autumn. Corresponding changes for the other 21 episodes were −2.48 and −5.22, with equal weight across their five years. All seven contributing enclosures occurred in both water classes. The within-enclosure rise-minus-other contrast was −2.88 points in first-autumn change and −7.14 percentage points in the frequency of sustained recovery. Water levels varied with shared weather, and the class frequencies changed over time. These contrasts describe the field panel. [Year and enclosure comparisons](results/scores.json)

![The dot shows first-autumn change and the triangle shows the following autumn for each qualifying water rise. All first-autumn changes were below the 10-point line. Plot 17 exceeded it the following year after the 2024 rise.](october-cover.png)

There were zero immediate 10-point gains using either a 5 cm rise cutoff (19 episodes) or a 15 cm cutoff (12). Reducing the recovery margin to 5 points also gave zero immediate recoveries at the primary water cutoff. Requiring a 10 cm increase in the hollow-referenced level retained 12 events, each also qualifying under the absolute criterion. All had gains below 10. The subset with newly released 2022–2024 event-year observations contained 13 rises and had a mean first-autumn change of −2.80 points when each event year received equal weight. Dropping one event year at a time from the full panel gave means from −8.76 to −2.80. [Sensitivity analyses](results/scores.json)

## Measurement and inference limits

The half-hourly gauge release allowed a separate reconstruction of the absolute water-level classification for 34 of 36 episodes. All 34 classifications agreed with the daily release. Fourteen were water rises, and all fourteen still fell below the immediate recovery margin. In plot 10, July 2022 contained only 14 days with half-hourly readings, although the daily release reported all 31. Its 2022 and 2023 changes could not be checked with the 25-day rule. For the hollow-normalized sensitivity, three of the 34 classifications differed between the two releases. Across all twelve monitored locations, individual daily values could differ appreciably between products. Sensor calibration, data processing and local surface references are documented by the field team. The release comparison cannot assign the source of every discrepancy. [Gauge audit](results/gauge-audit.json) · [Primary water-level release](https://doi.org/10.25581/spruce.079/1608615)

A higher gauge reading relative to the preceding summer can still occur below the moss surface. Conditions at the capitula also depend on precipitation, shading and atmospheric demand. One enclosure occupied each temperature-by-CO₂ combination. The seven contributing enclosures shared a bog, and several years reuse the same locations. Selection on low baseline cover, treatment duration and plot-specific differences further limit comparisons. A loss of plot-average cover cannot identify death or regrowth of an individual plant. Annual observations can miss a transient spring recovery. This field record establishes neither irreversibility nor the causal effect of raising water levels. [Hydrology and physiological mechanisms](https://doi.org/10.1002/ece3.5722) · [Shading experiment](https://doi.org/10.1002/ece3.10542)

The project already publishes whole-enclosure warming trends. A 2026 synthesis also related growing-season water drawdown to annual *Sphagnum* **productivity** under elevated CO₂. The contribution here is the number, magnitude and timing of **cover gains at the same depleted plots after measured water rebounds**, with a two-autumn reference and a check against the half-hourly observations. The 2021 extreme drought paper addressed ecosystem carbon balance. A separate Canadian fen study examined species-specific cover change under warming. [2026 synthesis](https://doi.org/10.1126/sciadv.aek1491) · [2021 drought analysis](https://doi.org/10.1126/science.adv7104) · [Canadian fen](https://doi.org/10.1111/jvs.70100) · [Prior-art record](prior-art.json)

## Prospective field test

In an independent panel of chronically warmed boreal bog field plots, predict that **at most 25%** of first qualifying water rises will produce a 10-point gain in identified moss cover in both subsequent October comparisons, with equal weight per bog. The one-quarter margin is a new, falsifiable forecast. SPRUCE’s treatments ended in 2025. The test requires new independent sites. [Prospective design](design.md) · [SPRUCE project status](https://mnspruce.ornl.gov/content/opportunities)

Enroll plots before the first follow-up. Preserve the complete list of candidate plots and their dates, raw well records and marked-quadrat measurements. Keep one dated roster row for each plot at its first qualifying summer rise, before the October cover is known. Use the same 50% prior cover limit, summer windows, positive warming assignment, fixed gauge datum and minimum coverage. Resurvey the same spots that October and the next. At least three bogs, twelve qualifying plots and two plots per enrolled bog must contribute. With bounds over missing cover observations, an upper bound at or below 25% supports the forecast in the registered panel. A lower bound above 25% falsifies it. A range spanning the threshold or inadequate coverage leaves it unresolved. [Prospective scorer](prospective.py)

The roster header is `bog,plot,year,warming_c,baseline_cover,prior_summer_m,current_summer_m,prior_jul_days,prior_aug_days,jul_days,aug_days`. Water levels are day-weighted July–August means in metres above the same fixed gauge datum. The follow-up header is `bog,plot,year,autumn_cover,next_autumn_cover`. An absent follow-up row or empty cover value records an unknown outcome. Use a stable site and plot identifier, and record why observations were missed.

## Reproduction

Norby, Childs, Basalyga and Weston archived the October observations. Hanson, Phillips, Nettles, Pearson and Hook produced the underlying water-level records. Salmon and colleagues documented the separate environmental summaries. The sources file gives persistent identifiers, attribution, release versions and SHA-256 checksums. The main numerical analysis uses the Python standard library. A separate SQLite implementation rebuilds both source tables and recomputes every episode and sensitivity result. The gauge audit starts from the separately released half-hourly table. On a fresh download the two inputs, three result files and figure reproduced byte for byte. [Sources](sources.json) · [Manifest](repro.json) · [Independent analysis](verify.py)

```sh
python fetch.py /tmp/spruce-cover/sources
python extract.py /tmp/spruce-cover/sources /tmp/spruce-cover/input
diff -r input /tmp/spruce-cover/input
python analyze.py --input /tmp/spruce-cover/input --out /tmp/spruce-cover/results
python verify.py /tmp/spruce-cover/sources --input /tmp/spruce-cover/input --results /tmp/spruce-cover/results
python check_gauges.py /tmp/spruce-cover/sources/original-water-download /tmp/spruce-cover/results/episodes.csv /tmp/spruce-cover/results/gauge-audit.json
diff -r results /tmp/spruce-cover/results
python -m pip install -r requirements.txt
MPLCONFIGDIR=/tmp/spruce-cover/mpl python figure.py /tmp/spruce-cover/results/episodes.csv /tmp/spruce-cover/october-cover.png
```

Run `python prospective.py roster.csv followup.csv` on the independently registered future observations.
