# A Douglas-fir mortality-volume equation in independent stocking trials

Across 23 three- to five-year intervals in three Oregon and Washington field installations, the published curved equation gave a mean absolute error of **1.226 m³/ha/year**. Its linear component gave **1.741 m³/ha/year** on the same intervals. Both underpredicted the volume of trees that died. A second reading using the reports’ English-unit tables gave errors of **1.209 and 1.684 m³/ha/year**. These are retrospective tests of archived field observations. The independent field prediction below has yet to be tested. [Scores](results/scores.json) · [Source cross-checks](results/source-audit.json)

## Field observations and forecast

Harrington, Harrington and DeBell fitted their equation to 34 Douglas-fir plantation plots at Wind River, Washington. They related stocking at age 21 to the volume of mortality over the next four years. We retained their coefficients and computed the stand density index percentage as `s = 100 × N × (D / 25)^1.605 / 1470`, with starting trees per hectare N and quadratic mean diameter D in centimetres. The full forecast in m³/ha/year is `0.008 × s + 0.004 × max(0, s − 52.1)²`. The comparator keeps the same linear term. It measures what the curve adds without refitting either forecast. [Original study, table 4](https://doi.org/10.1016/j.foreco.2009.03.039)

The external sources are the Levels-of-Growing-Stock field reports for Iron Creek, Rocky Brook, Hoskins and Stampede Creek. We used the stand-development tables for the eight planned thinning regimes and the unthinned control at each installation. The starting tree number and diameter come from the post-thinning columns. The outcome is the next census’s total stem volume inside bark assigned to mortality, divided by elapsed years. The reports track thinning removals and merchantable volumes in different columns. Tree volume is estimated from field dimensions. The published inputs are treatment averages. [Iron Creek, tables 16–24](https://doi.org/10.2737/PNW-RP-580) · [Rocky Brook, tables 21–29](https://doi.org/10.2737/PNW-RP-578) · [Hoskins, tables 18–26](https://doi.org/10.2737/PNW-RP-537) · [Stampede Creek, tables 20–28](https://doi.org/10.2737/PNW-RP-543)

The four reports supplied 306 census rows and 270 consecutive intervals. The primary window was fixed before scoring at three to five years and initial density above 52.1% and at or below 75%. The upper bound lies inside the density range plotted in the original figure. Errors are averaged across intervals within each regime, regimes within each installation, and installations equally. The 23 qualifying intervals came from ten site–regime combinations. Starting ages ranged from 20 to 58 years. Rocky Brook contributed to other panels and had no primary interval. [Design and source-selection rules](design.md) · [All forecasts](results/forecasts.csv)

| Installation | Qualifying intervals | Full equation MAE | Linear MAE |
| --- | ---: | ---: | ---: |
| Hoskins | 10 | 1.338 | 1.485 |
| Iron Creek | 7 | 1.582 | 1.841 |
| Stampede Creek | 6 | 0.756 | 1.896 |
| Three sites weighted equally | 23 | 1.226 | 1.741 |

The primary reduction was 0.515 m³/ha/year (29.6%). Omitting one represented site at a time gave reductions of 12.2% to 38.1%. Stampede Creek contributed only its unthinned control. Across all three sites’ unthinned controls the reduction was 58.0%. Among qualifying managed regimes at two sites it was 8.6%. These panels differ in site coverage. The published full equation forecast a weighted mean of 1.087 against an observed 2.229 m³/ha/year. [Site scores and sensitivity panels](results/scores.json)

Only 21 primary intervals had an observed preceding interval for the same regime. On those rows, repeating the previous mortality rate gave MAE 1.431, compared with 1.362 for the full equation. The previous rate had the smaller root mean squared error (1.802 compared with 2.000). Extending the window to two to seven years supplied 29 intervals at all four installations and a 20.1% MAE reduction against the linear term. Only three primary intervals started at ages 16–30. [Matched benchmarks](results/scores.json)

## Disagreement in the printed tables

An independent reader reconstructed the 306 metric rows from word positions in the source PDFs. Independent calculations reproduced every interval forecast, all nine sensitivity panels and all site omissions. It also read the 306 corresponding English-unit rows. The two sets of tables selected the same 23 primary intervals. Sixteen of their printed mortality volumes disagreed by more than the combined last-digit rounding allowance after unit conversion. The English-unit forecast comparison gave a 28.2% error reduction. Some starting tree counts and diameters also differ between printings. [Independent reader](verify.py) · [Discrepancies by site, regime and year](results/source-audit.json)

The change in cumulative gross yield minus net yield gives a third reading of interval mortality. It differed from the direct metric mortality column by more than 0.25 m³/ha in 75 of the 270 intervals, with a maximum difference of 1.10 m³/ha. As a diagnostic added after finding the discrepancies, we held the metric forecasts fixed and allowed each outcome to range over its nonnegative printed alternatives. The resulting bounds on the paired MAE improvement were 0.478 to 0.516 m³/ha/year. They describe disagreement among the available tables. Sampling and field measurement errors are additional uncertainties. [Source audit](results/source-audit.json)

## Interpretation and overlap

The trials had already published their mortality and yield histories. Curtis had also evaluated DFSIM mortality and growth predictions on LOGS. A later analysis followed the original Wind River spacing trial, and a regional study examined later survival and growth across planting spacings. This contribution compares a specific equation with one published component removed, on separately measured LOGS installation histories. The source data, established density effect and general relationship between stocking and mortality are prior work. The registry, primary literature and contributor searches are recorded with provider failures. [Earlier DFSIM comparison](https://doi.org/10.2737/PNW-RP-376) · [Wind River follow-up](https://doi.org/10.2737/PNW-RP-607) · [Regional spacing study](https://doi.org/10.1016/j.foreco.2025.122724) · [Prior-art record](prior-art.json)

These observations cover selected, repeatedly measured Douglas-fir stands. A nonlinear forecast applied to a treatment mean can differ from a mean of plot-level forecasts. The reports pool mortality causes, use estimated tree volumes and sometimes omit severely damaged plots. Rocky Brook documented root disease and windfall. Iron Creek also dropped a severely damaged plot. The archive does not identify why individual trees died, the effect of thinning on survival, a universal density threshold, or the causes of population regulation. With three installations in the primary comparison, site deletions are more informative here than treating 23 intervals as independent replications.

## Prospective field test

In a newly enrolled panel of at least four independent coast Douglas-fir stands with at least three eligible plots per stand, we predict that the full equation will reduce MAE by **at least 10%** relative to the linear component. Register fixed plot boundaries and areas, complete tag rosters, baseline diameters and a three- to five-year return date in advance. Enroll plots in the same starting density band. Predefine the allometric volume method, track every starting tree and distinguish harvesting from death. Average absolute errors across plots within stands and then across stands. A complete panel with a reduction below 10% falsifies the prediction for that panel. Missing fates, missing volumes or zero baseline error leave the test unresolved. [Scoring rule](prospective.py) · [Controlled decision checks](test_prospective.py)

## Reproduction

Run from this artifact directory with Python 3.12. The archival analyses use the standard library. The source-table replay also requires Poppler pdftotext and the PDF-coordinate check uses PyMuPDF and pandas. The tested Poppler version was 25.03.0. Source versions, table numbers and digests are in the source index. The embedded CSV contains only the selected numerical measurements. [Source index](sources.json) · [Requirements](requirements.txt) · [Reproducibility manifest](repro.json)

```sh
python analyze.py input/history.csv /tmp/logs-score
python fetch.py /tmp/logs-pdfs
python extract.py /tmp/logs-pdfs /tmp/logs-history.csv
cmp input/history.csv /tmp/logs-history.csv
python verify.py /tmp/logs-pdfs /tmp/logs-history.csv /tmp/logs-score /tmp/logs-audit.json
cmp results/source-audit.json /tmp/logs-audit.json
python test_prospective.py
```

For the new field test, `python prospective.py roster.json revisits.json` reads two JSON arrays. A roster row contains stand and plot identifiers, start and end years, area_ha, and trees with tag and dbh_cm. A revisit uses the same stand and plot, year, and one entry per tag with fate alive, harvested or dead. A dead tree needs its volume_m3. Any unresolved fate is recorded explicitly. The controlled examples show the input structure. [Examples](test_prospective.py)
