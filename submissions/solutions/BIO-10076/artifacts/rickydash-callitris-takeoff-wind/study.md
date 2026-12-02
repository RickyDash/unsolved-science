# Does measuring wind at each seed’s takeoff improve predictions of where it first lands?

For 719 later-season *Callitris verrucosa* releases in South Australia, a simple flight calculation gave a root mean squared error (RMSE) of **1.012 m** using the wind at each seed’s takeoff and **1.063 m** using the mean wind for the other seeds released at the same location, height and date. The improvement was **0.051 m, or 4.77%**. The individual readings reduced RMSE by 10.83% in summer and increased it by 2.06% in autumn. Using 55.48% of the individual wind adjustment, a fraction estimated solely from the earlier spring campaign, gave the lowest RMSE of the five models in both later seasons.

![Prediction error for each seed’s wind reading, the mean of other nearby releases and the adjustment estimated in spring](results/landing-errors.png)

## Field measurements and prior work

Bianca Dunker and colleagues placed marked mallee-pine seeds on small platforms at 1, 2 and 3 m, allowed wind to carry them off, measured horizontal wind at takeoff with a Kestrel 3000 and followed seeds by eye. They taped the straight-line distance from release to first landing to the nearest centimetre. The six numbered locations were on two transects about 6 km apart in previously burned mallee at Hincks Wilderness Protection Area. Each transect had three locations. In October 2011, January–February 2012 and April 2012 they recorded 20 releases per location and height. The data come from these authors’ field observations. [Bianca Dunker, TERN data, CC BY 4.0](https://doi.org/10.4227/05/589007bda7528) · [Dunker 2015, chapters 2 and 5](https://flex.flinders.edu.au/file/a305ae18-2a16-4f20-93c6-feb30800293e/1/THESISDunker2015.pdf)

Dunker, Bull, Keith and Driscoll showed that primary dispersal was greater in summer at comparable horizontal winds. The thesis examined wind, height and season and compared field distributions with PAPPUS trajectory simulations based on a separate sonic anemometer. Those results establish substantial overlap in species, data and subject. The narrower question here concerns the change in landing-distance prediction error when the same transport equation receives an individual wind reading or a local mean. The spring-only adjustment examines whether that difference carries over to later releases. The earlier experimental observations and the positive wind association belong to the original investigators. [Published field study](https://doi.org/10.1007/s11258-019-00923-2) · [Prior-art record](prior-art.json)

## Predictions and weighting

We used the fixed horizontal flight estimate *h × u / v*, where *h* is platform height, *u* horizontal wind and *v* the fall rate. We set *v* to 3.0 m/s, the measured mean from separately timing a 10 m indoor drop of 100 marked seeds in calm air. The source reports 3.0 ± 0.6 m/s. A takeoff reading proxies the wind over the flight and a species-level fall speed approximates the individual seed’s descent. Individual fall rates, launch times, paths and vertical winds along the paths are unavailable. [Thesis, pp. 37 and 132–133](https://flex.flinders.edu.au/file/a305ae18-2a16-4f20-93c6-feb30800293e/1/THESISDunker2015.pdf) · [Review of wind-dispersal models](https://doi.org/10.1016/j.tplants.2006.04.006)

The primary reference gives each seed the mean takeoff wind of all **other** launches on its date at its numbered location and height. Computing that reference requires the wind measurements through the end of the group. The individual estimate uses the seed’s own wind. Another reference assigns the **inclusive** mean to each seed, removing the slight inverse dependence of a leave-one-out mean on the individual reading. A final reference uses the earlier **spring mean** at the same location and height and could be calculated before the later campaign. None of these four predictions uses a landing distance.

For the fifth model, write *b* for the peer-wind prediction and *d* for the individual prediction minus *b*. We fit the coefficient of *d* in *b + βd* by minimizing squared error on spring alone. The 360 spring records yielded β = 0.554813. We froze that value for both later seasons. Within each analysis, seasons have equal weight, then locations within season, heights within location, dates within location and height, and releases within date group. The pooled RMSE is the square root of the weighted mean squared error. The primary comparison, comparator definitions, sensitivity analyses and future decision margin were recorded locally before scoring. [Filed design](design.md) · [Analysis](analyze.py)

## Archived field result

| Field period | Landings | Eligible date–location–height groups | Individual RMSE (m) | Other seeds’ mean RMSE (m) | Spring-fitted adjustment RMSE (m) | Individual RMSE reduction |
|---|---:|---:|---:|---:|---:|---:|
| Spring 2011, calibration | 360 | 36 | 0.923 | 0.945 | 0.882 | 2.32% |
| Summer 2012 | 360 | 27 | 0.991 | 1.111 | 0.970 | 10.83% |
| Autumn 2012 | 359 | 21 | 1.033 | 1.012 | 0.962 | −2.06% |
| Summer and autumn, equal weight | 719 | 48 | 1.012 | 1.063 | 0.966 | 4.77% |

The individual reading lowered squared error in 25 of the 48 later groups. Across both seasons the mean absolute error fell from 0.765 to 0.722 m. In autumn the absolute error still fell from 0.753 to 0.731 m, although RMSE rose. Both fixed predictions overestimated landing distance by a weighted mean of 0.218 m across both seasons. They have the same mean bias by construction because the mean of everybody’s peer winds equals the group wind mean. On the later panel the single inclusive group mean gave 1.043 m RMSE, which makes the individual improvement 2.92% against that comparator. The earlier spring mean alone gave 1.095 m. [All release predictions](results/predictions.csv) · [Group scores](results/groups.csv) · [Full scores](results/scores.json)

A numerical check explains the seasonal sign change. For weighted mean over releases E, define the diagnostic coefficient β* as E[d(y − b)] / E[d²], where *y* is observed first-landing distance. Expanding the difference between the two fixed models’ squared errors gives E[(y − b)²] − E[(y − b − d)²] = E[d²] × (2β* − 1). The fixed adjustment improves squared error when β* exceeds 0.5. The later diagnostic was 0.594 overall, 0.705 in summer and 0.457 in autumn. These values use the outcomes to describe the errors. Only the spring coefficient entered the adjusted predictions.

## Sensitivity and limits

- The source describes releases in 8–25 km/h winds. The archived takeoff readings span 0.3–7.5 m/s, and 534 of 1,080 fall inside that interval. The records do not resolve the difference between the reported window and the handheld readings. Restricting the data to the documented band and recalculating peer winds and calibration left 372 eligible later seeds in 43 groups and a 4.53% reduction in RMSE.
- The assumed fall rate matters. At 2.4 m/s the individual reading increased later RMSE by 0.47%. At 3.6 m/s it reduced RMSE by 8.41%. Requiring five releases per group gave a 5.25% reduction, weighting releases equally gave 5.46%, and pooling dates within a location, height and season gave 5.59%. Omitting one location at a time gave 3.67–5.99% reductions. Omitting one later date at a time gave 2.77–6.84%. These ranges express sensitivity to specific omissions.
- The 1,080 archived landings span five spring, six summer and eight autumn dates. The April 21 record at location 4, height 2 m, was the only singleton under the primary grouping. It stays in the preserved input and enters the date-pooled analysis. Historical maximum distances were 7.45, 10.60 and 6.58 m across the three seasons, consistent with the rounded maxima in the thesis. The nine archived mean winds by season and height differ by at most 0.068 m/s from those in thesis Table 5.2. Workbook dates and readings determine the estimates here.
- Selected winds had to carry seeds off the platform and permit visual recovery. All 1,080 workbook observations have distances. The record cannot quantify unseen long flights under stronger winds. A single reserve, two burned areas and one campaign per season limit inference about other years or regions. The six locations represent two burns. Seasonal differences in prediction error leave causal effects of turbulence, fire timing and vegetation unidentified. Natural cone release, secondary ground movement, germination and recruitment require different measurements.

## Independent field prediction

In a separate field campaign on *C. verrucosa*, using each seed’s takeoff wind at a fixed fall rate of 3.0 m/s will reduce first-landing RMSE by **at least 10%** relative to the other seeds’ mean wind in its location, height and date group. The historical two-season improvement was below this margin. The proposed independent field test is outstanding.

Register at least four independent locations with at least two release dates per location, all three heights (1, 2 and 3 m) on each date and at least five launches per height. Freeze the design and identifiers before release. Record wind for each enrolled launch at takeoff and first-landing distance separately, documenting the tracking boundary and all censored or missing landings. The scorer gives equal weight to locations, dates within location, heights within date and launches within height. A registered complete panel supports the prediction at or above 10% and falsifies it below 10%. An incomplete design, unmatched or missing outcome, censored flight or zero reference RMSE gives an unresolved result. The rule is for this panel. [Prospective scorer](prospective.py) · [Decision-rule controls](test_prospective.py)

## Reproduce the evidence

The normalized observations are attributed to Bianca Dunker (2017), *Seasonal seed dispersal of Callitris verrucosa*, TERN, and are redistributed under CC BY 4.0. The conversion preserves the original spreadsheet row, units and every observed launch, and changes dates to ISO format. Original files, versions, rights and SHA-256 checksums are in the source lock. [Original dataset](https://doi.org/10.4227/05/589007bda7528) · [License](https://creativecommons.org/licenses/by/4.0/) · [Source lock](sources.json) · [Reproducibility manifest](repro.json)

From this artifact directory, with Python 3.12 and the pinned dependencies available, run the following commands. The primary calculation itself uses the Python standard library.

```sh
python fetch.py /tmp/callitris-replay/sources
python extract.py /tmp/callitris-replay/sources /tmp/callitris-replay/input
python analyze.py --input /tmp/callitris-replay/input/releases.csv --out /tmp/callitris-replay/results
MPLCONFIGDIR=/tmp/callitris-mpl python plot.py /tmp/callitris-replay/results/scores.json /tmp/callitris-replay/results/landing-errors.png
diff -r input /tmp/callitris-replay/input
diff -r results /tmp/callitris-replay/results
python verify.py /tmp/callitris-replay/sources /tmp/callitris-replay/input /tmp/callitris-replay/results
python test_prospective.py
```

The second implementation decodes the XLSX spreadsheet XML directly, checks all 1,080 rows against the preserved input and forms each peer mean by explicitly removing the target seed. It averages errors from the bottom of the design upward using pandas and independently recomputes the coefficient, forecast columns, 84 group scores, every sensitivity panel and each omitted-location/date result. Fresh downloads reproduced the canonical table, three numerical outputs and figure byte for byte in the recorded environment.

For new field data, provide two CSV files with the shared key columns `location,date,height_m,seed_id`. The pre-enrolled roster adds `wind_ms`. The separate follow-up file adds `status,landing_m`, using `observed` for complete first landings. Keep censored or unmeasured launches on the roster and document their status. Dates use ISO format and heights are 1, 2 or 3 in metres.

```sh
python prospective.py registered-launches.csv observed-landings.csv
```
