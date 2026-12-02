# Can Tampa Bay’s water-clarity targets forecast which seagrass positions will lose cover?

The modern field archive contained **147 pairs** of initially occupied positions. Only **18 pairs on four transects** had complete revisits and allowed a comparison within the same transect after both failed and attained water-clarity targets. The complete records gave a −50.0 percentage point difference in excess outer-position loss between failed and attained years. Allowing all possible outcomes at missing revisits gave a range of **−90.8 to +24.2 points** across six transects. The archive therefore leaves the direction of this short-term forecast unresolved. [Modern field pairs](results/registered-pairs.csv) · [Analysis by transect](results/transect-effects.csv)

## Field observations and the forecast

The Tampa Bay Interagency Seagrass Monitoring Program surveys fixed transects, recording plant cover at known distances along each line. The monitoring team generally uses 25 m intervals in the upper and middle bays and 50 m in parts of the lower bay. Some crews take extra observations near a meadow edge. For each June–November baseline visit, this analysis selects the outermost confirmed seagrass record on a regular 25 m grid, then requires confirmed seagrass exactly 50 m landward. Either mark can hold any of the five recorded rooted seagrass genera. One year later, each position is classified as still occupied, observed without seagrass, or unknown. A disappearance at a meter mark measures a local change in detection or occupancy. Species turnover, mortality and movement of the continuous meadow boundary require additional observations. [Monitoring program](https://tampabay.wateratlas.usf.edu/seagrass-monitoring) · [Field protocol and earlier analysis](https://hillsborough.wateratlas.usf.edu/upload/documents/TBEP_08_16_2016_Seagrass_Transect_Summary_Report.pdf)

The Environmental Protection Commission of Hillsborough County independently measures water clarity using a Secchi disk. Each transect is paired to the closest monitoring station in the same bay segment within 5 km of the agency-labeled transect start. The coordinate release labels 63 starts. One starts at the −55 m mark. Five additional coordinates are internal points on a line. For each calendar year, the program first averages valid Secchi readings by month and then averages the monthly means. The analysis requires eight sampled months and all four quarters. It uses the program's quality-controlled values, which exclude bottom-limited measurements. [Station calculation](https://github.com/tbep-tech/tbeptools/blob/07cd136e0eb562993e1b6cbc5884b6ca3d2f3501/R/anlz_avedatsite.R) · [Source cleaning](https://github.com/tbep-tech/tbeptools/blob/07cd136e0eb562993e1b6cbc5884b6ca3d2f3501/R/read_formwq.R)

Divide the regional calibration factor by the annual mean Secchi depth in metres to estimate light attenuation. The station meets the management target when its estimate is strictly below the published value. For a baseline seagrass survey in year t, all water measurements come from that calendar year. The comparison looks forward to the survey in year t+1. It evaluates a possible short-term use of a target established to manage habitat over longer periods. No irradiance sensor was placed at these two plant positions for this analysis. [Threshold classification](https://github.com/tbep-tech/tbeptools/blob/07cd136e0eb562993e1b6cbc5884b6ca3d2f3501/R/anlz_attainsite.R) · [Published targets](input/targets.csv)

| Bay segment | Secchi calibration factor | Attenuation target (m⁻¹) |
| --- | ---: | ---: |
| Old Tampa Bay | 1.49 | 0.83 |
| Hillsborough Bay | 1.61 | 1.58 |
| Middle Tampa Bay | 1.49 | 0.83 |
| Lower Tampa Bay | 1.84 | 0.63 |

## Paired comparison and earlier measurements

For each follow-up, subtract the landward loss indicator from the outer loss indicator. At each transect with both water classes, subtract the average of these paired differences in attainment years from the average in failure years. Give each informative transect equal weight. A positive contrast means that the outer marks lost occupancy more often relative to their landward partners after target failures. Matching the two positions on the same visit reduces differences in survey timing and location. The contrast can also depend on local substrate, bathymetry, physical disturbance, the mix of species, and how the crew placed its quadrats. [Design specified before the modern scores](design.md)

| Field quantity | 2016–2025 baselines | 2001–2014 baselines |
| --- | ---: | ---: |
| Eligible baseline pairs | 147 | 255 |
| Both marks observed at follow-up | 114 | 208 |
| Complete pairs on transects represented in both water classes | 18 | 57 |
| Informative transects / assigned water stations | 4 / 4 | 9 / 7 |
| Outer / landward loss after failures, equally weighted by transect | 12.5% / 12.5% | 7.6% / 11.1% |
| Outer / landward loss after target attainment | 50.0% / 0.0% | 7.8% / 3.2% |
| Difference in excess outer loss, points | **−50.0** | **−8.0** |
| Bounds allowing missing outcomes, points | **−90.8 to +24.2** | **−41.8 to +32.7** |

The modern complete-case estimate turns on three outer-only losses during six attainment-year pairs. In twelve failure-year pairs, both marks disappeared twice and both were retained ten times. Two of the four transects contributed a zero contrast. The historical period was added after the limited modern coverage became apparent. It uses different baseline and follow-up years and some of the same sites. Its complete-case contrast was −8.0 points. Moving the landward comparison to 100 m reversed the historical estimate to +7.3 points. This comparison also changes which transects qualify. [Historical addition to the design](earlier-design.md) · [Historical field pairs](results-earlier/registered-pairs.csv) · [Historical scores](results-earlier/scores.json)

In the modern period, requiring all twelve water months left one informative transect and yielded a zero contrast. Requiring a confirmed unoccupied regular mark within the next 50 m seaward left four informative transects and a −50.0-point contrast. Omitting one of the water stations at a time gave modern estimates from −66.7 to −33.3 points and historical estimates from −14.4 to +5.0. Multiple transects can share a water station and environmental conditions within the same year. These estimates describe sensitivity to the recorded sites. [Modern sensitivities](results/scores.json) · [Earlier sensitivities](results-earlier/scores.json)

For a missed revisit, either occupancy outcome is possible. The bounds permit each unknown mark to be present or absent and recompute the equal-transect contrast. This includes every eligible transect with exposure to both water classes, even if one class lacks complete follow-up. The bounded panels therefore contain six modern and ten historical transects. The resulting ranges describe missing observations. Sampling uncertainty, spatial mismatch between station and bed, and indicator error contribute further uncertainty. [Missing-outcome calculation](analyze.py)

![Complete-pair contrasts are plotted on separate rows from the range allowed by missing observations. Both missing-outcome ranges cross zero.](paired-loss.png)

## Relation to published work

Duarte related seagrass's potential depth of growth across sites to underwater light. Tampa Bay's monitoring studies already compared light and depth, documented changes in seagrass extent, and investigated delays. In particular, Johansson's 1997–2015 report fitted contemporaneous, one-year and two-year lag relationships between water quality and segment-wide species frequency. A subsequent spatial analysis combined mapped cover and bathymetry to estimate changes in depth of colonization. The present test asks whether an existing station-level cutoff distinguishes *which of two initially occupied, repeatedly surveyed field positions loses seagrass*. It tracks the exact two metre marks and quantifies how missing visits limit that comparison. [Duarte, 1991](https://doi.org/10.1016/0304-3770(91)90081-F) · [Johansson, Appendix Table 17](https://hillsborough.wateratlas.usf.edu/upload/documents/TBEP_08_16_2016_Seagrass_Transect_Summary_Report.pdf) · [Mapped light requirements](https://doi.org/10.1007/s12237-017-0287-1) · [Literature and upstream audit](prior-art.json)

The field report documents tidal variation in depths measured during visits. Two program releases also assign different units to the separately reported SeagrassEdge field. The calculation uses only the documented transect meter mark, a cover assessment, and its date. Unknown cover, unsurveyed marks, and visits outside 270–460 days are carried forward as missing outcomes. Observation at an outer mark can be intermittent even where seagrass persists nearby. The fixed, present-day coordinate release also limits how accurately historical water stations can represent older survey locations. [Meter-mark documentation](https://tbep-tech.github.io/tbeptools/articles/seagrasstransect.html) · [Alternate metadata](https://tbep-tech.github.io/seagrasstransect/docs/metadata.html)

## Prospective prediction

For 2027–2031 baselines and follow-up through 2032, predict at least a **10-point greater outer-minus-landward loss** in failure years than in attainment years, averaged equally over transects. This operational margin was specified before the modern scoring. At each first visit, record the initially occupied outer mark and its occupied 50 m landward partner. Freeze a dated roster with their coordinates, cover, assigned station and annual water class before the following census. Revisit both positions within the same seasonal window and record absence and incomplete assessment separately. Use the same four targets, coordinate-matching rule and monthly coverage criterion. At least ten transects with both water classes and three water stations must contribute. Water-quality variation and continued field participation determine whether the future comparison can resolve the prediction. [Field design](design.md)

A lower bound of at least 10 points supports the prediction in the registered panel. An upper bound below 10 falsifies it. A range spanning 10 or insufficient exposure coverage leaves it unresolved. The scorer accepts a baseline CSV with columns `transect,baseline_year,outer_mark_m,mean_secchi_m,months,quarters` and a follow-up CSV with `transect,baseline_year,outer_status,inner_status`. Occupancy is `present`, `absent` or `unknown`. Omitted follow-up rows remain unknown for both positions. Keep dated field and water records alongside the roster. [Prospective scorer](prospective.py)

## Reproduction and attribution

TBEP, the participating field agencies, the University of South Florida Water Institute and EPCHC supply the original seagrass and water records. Pinned sources, licenses, field definitions and transformation rules are in the source manifest. The main analysis uses the standard library and the five distributed input tables. The independent verification rebuilds field status from a separate agency CSV release, reads the water file with a second RData reader, performs the spatial and follow-up joins in SQLite, and recalculates paired contrasts with rational arithmetic. It verifies the two historical panels, five analysis variants per period and all station and year omissions. [Sources](sources.json) · [Independent implementation](verify.py) · [Reproducibility manifest](repro.json)

Run these commands from this directory. Both downloads of every pinned source agreed byte for byte. The five extracted tables and six numerical result files also reproduced byte for byte in the pinned environment.

```sh
python -m pip install -r requirements.txt
python fetch.py /tmp/tampa-grass/sources
python extract.py /tmp/tampa-grass/sources /tmp/tampa-grass/input
diff -r input /tmp/tampa-grass/input
python analyze.py --input /tmp/tampa-grass/input --out /tmp/tampa-grass/modern --period modern
python analyze.py --input /tmp/tampa-grass/input --out /tmp/tampa-grass/earlier --period earlier
diff -r results /tmp/tampa-grass/modern
diff -r results-earlier /tmp/tampa-grass/earlier
python verify.py /tmp/tampa-grass/sources --input /tmp/tampa-grass/input --modern /tmp/tampa-grass/modern --earlier /tmp/tampa-grass/earlier
MPLCONFIGDIR=/tmp/tampa-grass/mpl python figure.py --modern /tmp/tampa-grass/modern/scores.json --earlier /tmp/tampa-grass/earlier/scores.json --out /tmp/tampa-grass/paired-loss.png
```

For a registered future panel, run `python prospective.py baseline-roster.csv followup.csv`.
