# How much spring shade has developed when the Harvard Forest canopy camera reaches 75% green-up?

At the Harvard Forest Environmental Measurement Site (EMS), the crown camera reached 75% of its spring greenness rise while a median **26.1% of the spring-to-summer decline in transmitted light remained**. This is the median of nine annual medians. None of the 48 eligible sensor–spring observations had reached the study's 10% remaining-decline tolerance. The smallest remaining fraction was 10.22%, close to the cutoff. The camera threshold typically preceded sustained near-summer shade by **five days**. The comparison measures the light environment 1 m above the ground in one forest. [Sensor-level results](results/sensor_year.csv) · [Summary and sensitivity checks](results/results.json)

![Two plots of the 2015–2023 results. Remaining spring light decline exceeded 10% for every eligible sensor. The first sustained near-summer reading came between one and nineteen days after the camera date.](canopy-light.png)

## Field question

Gamhewa and colleagues identified spring canopy closure in Québec using the 75% point of a fitted greenness trajectory from upward-facing cameras. Their direct-light illustration shows 2018 measurements near the two lowest-elevation transect cameras. At Harvard, Keenan and colleagues had already shown that above-canopy greenness led leaf expansion and leaf-area development in 2008–2012. The present comparison asks how much measured light decline still remains at a transferred 75% green-up date across Harvard understory positions in nine later springs. It also measures how far that fraction varies between positions and between years. [Québec study, §2.4 and Appendix S2](https://doi.org/10.1111/1365-2745.70111) · [Earlier Harvard field comparison](https://doi.org/10.1890/13-0652.1)

## A camera, an above-canopy reference and six receiving positions

The Harvard EMS camera looks north from 30 m. Its DB_0001 mask covers foreground deciduous crowns. Independent instruments measured photosynthetically active radiation (PAR) at 29 m on the tower and at 1 m in plots B2, C2, C3, E3, F2 and F3 in the tower footprint. The locations are linked at the tower-footprint scale. Individual sensors can lie under other crowns and the archives do not map each receiving sensor to a pixel. The years 2015–2023 follow the earlier Harvard comparison and end with the last complete spring in the frozen above-canopy product. [Camera and orientation](https://harvardforest1.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF158) · [PhenoCam deciduous foreground](https://phenocam.nau.edu/webcam/roi/harvard/DB_0001/) · [Above-canopy archive](https://doi.org/10.6073/pasta/56c6fe02a07e8a8aaff44a43a9d9a6a5) · [Understory plots](https://doi.org/10.6073/pasta/43f37233c7c9ee1513d674ea2a0510c7)

For each spring, we located the first sustained crossing of 75% of the rise in a three-day-smoothed green chromatic coordinate (green divided by the sum of red, green and blue). For each plot and day, we divided summed understory PAR by summed above-canopy PAR over the same six or seven qualifying hourly labels from 09:00 to 15:00 EST. We took median transmission over a pre-leaf reference, a mature-canopy reference and a five-day window around the camera event. The fraction of the seasonal decline remaining equals (event transmission − summer transmission) divided by (pre-leaf transmission − summer transmission). A value of 0.26 means 26% of that plot's measured seasonal decline still lay between the camera event and the summer reference. Absolute transmission at the camera event is reported separately below. [Calendar windows, flags, thresholds and missingness rules](design.md)

## Magnitude and variation

| Quantity | Field estimate |
| --- | ---: |
| Supported sensor–spring observations | 48 of 54 |
| Median annual remaining fraction | 26.07% |
| Range of annual medians | 15.83–37.18% |
| Median transmission at the camera date | 9.65% of above-canopy PAR |
| Median summer transmission | 1.80% of above-canopy PAR |
| Median paired event-minus-summer difference | 8.39 percentage points of above-canopy PAR |
| Median absolute difference between positions in the same spring | 6.41 percentage points of seasonal decline |
| Median absolute difference between years at the same position | 10.46 percentage points of seasonal decline |
| Median lag from camera event to sustained near-summer transmission | 5 days over nine annual medians, 47 supported lags |

The levels and paired difference each use an equal-weight median of annual medians. For the spatial and temporal comparisons, we first summarized absolute pairwise differences within each year or position, then took the median across those groups. On a complete panel of five positions in 2016–2022, the corresponding differences were 6.79 and 10.69 percentage points, and the median remaining decline was 26.56%. Both comparisons include any changes in instruments, weather and crowns at the measured positions. They describe variation at these sampling scales without identifying its mechanism.

Three 2015 records and the F2 records in 2021 and 2022 lacked enough observations in a reference window. The 2023 C2 record had too little contrast between reference periods to support normalization. F2 in 2019 supported the primary fraction but had no qualifying three-day run of near-summer light in the date search. Individual observed lags spanned 1–19 days. [All observations, including exclusions](results/sensor_year.csv)

## Dependence on the event definition

| Change from the primary rule | Median annual remaining decline | Sensor–springs at or below 10% |
| --- | ---: | ---: |
| 50% optical green-up | 51.46% | 0/48 |
| 75% optical green-up | 26.07% | 0/48 |
| 90% optical green-up | 14.16% | 12/48 |
| Two days after the 75% date | 15.84% | 7/48 |
| Shift both light reference windows by five days as specified | 27.85% | 0/48 |
| Pair hourly above-canopy means with both understory half hours | 26.28% | 0/48 |

With the camera date fixed, 7 of 48 records met a 15% remaining-decline tolerance and 15 met a 20% tolerance. The median remaining fraction ranged from 22.80% to 26.98% when one year was removed. The empirical estimate concerns a particular view, clock window, reference period and optical threshold. The fraction represents light available to the understory at sensor height. Individual herbs' emergence dates, realized photon dose, carbon gain and reproduction were unmeasured. Elevation effects, warming effects and the performance of Québec's upward-camera rule at its own sites require different observations. [Full sensitivity results](results/results.json)

## Prospective test for domain review

Before leaf emergence, select three independent deciduous forest sites in the region, each with at least two springs of simultaneous observations planned. At each site, use a fixed above-canopy deciduous-crown camera, an above-canopy PAR reference and six systematically distributed, documented 1 m PAR sensors. Position paired upward-facing cameras at those sensors to quantify the effect of viewing geometry separately. Record PAR in synchronized intervals, retain all sensors and archive instrument changes and canopy views. Apply the same optical amplitude, calendar windows, support rules and 10% remaining-light-decline tolerance. Report all eligible and ineligible records and require at least four eligible sensors per spring in two complete springs per site.

The prediction is that at least two of the three sites will show both more than 15% of the seasonal light decline remaining at the overhead camera date and a lag of at least three days to near-summer transmission. Compute both site summaries as medians of the annual sensor medians. When all three sites meet the coverage rule, the prediction is falsified if fewer than two meet both effect thresholds. Insufficient coverage leaves the prospective test unresolved. This is a proposed additional field measurement. The Harvard estimates above are retrospective.

## Reproduction and data credit

Run the following from this artifact directory. The archived excerpts retain the original source values for the variables and dates used, including observations excluded by the analysis. The main analysis uses Python's standard library. The independent reconstruction uses pandas and NumPy and reads either complete source downloads or the archived extracts.

```bash
python analyze.py --input input --out /tmp/harvard-canopy-results
python verify.py --source input --results /tmp/harvard-canopy-results
python fetch.py --raw /tmp/harvard-canopy-raw --out /tmp/harvard-canopy-input
python verify.py --source /tmp/harvard-canopy-raw --results /tmp/harvard-canopy-results
python figure.py --table /tmp/harvard-canopy-results/sensor_year.csv --out /tmp/harvard-canopy-light.png
```

Two full downloads matched at all three SHA-256 digests and reproduced every selected source byte. The independent pandas reconstruction matched all 486 rows including exclusions, event dates, light contrasts, lags, all nine scenario summaries, the balanced panel and the additional tolerance calculations. Numeric comparisons used an absolute tolerance of 10⁻¹⁰. This check establishes computational reproducibility. The archive provides one forest for the field comparison. [Source versions and digests](sources.json) · [Prior-art search and scope](prior-art.json)

W. Munger and S. Wofsy released the HF004 v36 hourly data. W. Munger and J. Hadley released HF206 v30. Harvard Forest lists CC0 for both products. The PhenoCam Network releases its data under CC BY 4.0. The camera excerpt selects dates and fields from the daily product updated 2 December 2026. Harvard EMS is supported by the AmeriFlux Management Project with U.S. Department of Energy Office of Science funding, and by Harvard Forest LTER with U.S. National Science Foundation support. [Harvard archive](https://harvardforest1.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF206) · [PhenoCam site credit](https://phenocam.nau.edu/webcam/sites/harvard/) · [PhenoCam data policy](https://phenocam.nau.edu/webcam/fairuse_statement/) · [Camera methods](https://doi.org/10.1038/sdata.2018.28)
