# Do tidal elevation limits forecast next year's transplanted cordgrass biomass?

The upper growth limit proposed by Mariotti and Zapp lowered error by **38.6%** compared with a mean-high-water limit at two Virginia marsh creeks. A simpler forecast gave the lowest overall error. Predicting each group’s 2012 mean at every elevation gave a 2013 root mean squared error of **263 g dry mass/m²**, compared with **310** for the monthly-maximum curve and **505** for the mean-high-water curve. This tests a published regional elevation rule on a separate plant archive, with its biomass scale estimated in the earlier year.

## The held-out field observations

Talia Burns grew smooth cordgrass (*Spartina alterniflora*) from Phillips Creek and Indiantown Creek in stepped arrays of sediment-filled pipes at both creeks. At each receiving creek the two arrays carried both plant sources. New plugs were planted each year, with three plugs per source assigned randomly within each row of each array. All live shoots were clipped in August, dried to constant mass, and weighed. Figures 15–18 give row means, in some cases based on only three to six plugs. We matched their x coordinates (percent of the growing season flooded) to the pipe survey in Appendix A. Each 2012 creek-by-origin combination supplied six calibration means. Each 2013 combination supplied six held-out means, for 24 in each year. The analysis concerns August standing live biomass. [Burns thesis, methods and figures](https://www.vcrlter.virginia.edu/thesis/Burns_Talia_2015.pdf)

Mariotti and Zapp compared the shapes on six US Atlantic and Gulf marsh-organ experiments. Wachapreague was among five further stations used for water-level analysis. Their six plant datasets omitted these Virginia observations. They calibrated the maximum of each parabola to site data and reported 50–60% lower fitted RMSE with a monthly-maximum boundary. Burns already fit local quadratics against flooding duration, compared organs with field transects and reported peaks of those fitted curves. Our comparison transfers the later published regional boundary and the 2012 biomass scale to a different harvest. [Mariotti and Zapp, sections 2.1 and 2.3, Table 2 and Figure 3](https://doi.org/10.1029/2022JF006665) · [Burns, 2015](https://doi.org/10.18130/v3bw9s)

## Forecast and datum

Both profiles use a lower growth boundary of −0.10 m relative to mean sea level (MSL). Between the lower and upper roots, relative biomass is a parabola with value one halfway between them. Outside the roots, projected biomass is zero. The published Wachapreague median of the monthly maximum high waters (MMMHW) is 1.05 m above MSL. The proposed extra 0.10 m gives an upper root of 1.15 m and a peak at 0.525 m. For the published mean-high-tide comparison we used the station's mean high water (MHW) above MSL, 0.577 m, giving a peak at 0.2385 m. Half the published total mean tidal range provides an alternative proxy of 0.595 m. The published climatology used detrended 2000–2020 water levels, including the harvest years. It supplies a fixed retrospective regional input. The plant outcomes from 2013 enter scoring only. [Published curve](https://doi.org/10.1029/2022JF006665) · [NOAA station datums](https://tidesandcurrents.noaa.gov/datums.html?id=8631044)

Burns’s methods identify NAVD88 as the datum for the February 2014 survey. The Figure 13 caption describes heights relative to MSL. For the primary calculation we averaged the six measured pipe positions in each creek and row, three in each array. Wachapreague’s accepted epoch (1983–2001) puts MSL 0.106 m below NAVD88, so we added 0.106 m to convert each reported height to metres above station MSL. The two tidal curves used a separate nonnegative least-squares amplitude for each creek and plant origin, fitted to the 2012 row means. The 2012 unconditional group mean uses the same training outcomes. We evaluated the subsequent shoot harvests with equal weight for each receiving-creek and plant-origin combination and equal weight for rows within each combination. [Pipe survey, Appendix A](https://www.vcrlter.virginia.edu/thesis/Burns_Talia_2015.pdf#page=110) · [NOAA tidal benchmark sheet](https://tidesandcurrents.noaa.gov/benchmarks.html?id=8631044)

## Forecast errors

All errors have units of g dry mass/m². Bias is forecast minus observation. The 16 shared-height observations come from the four heights planted in both years. Eight observations come from the two higher rows added in 2013. Two 2012 heights were omitted after preliminary analysis by the field team.

| Forecast | 2013 RMSE | Mean absolute error | Bias | Shared heights RMSE | Added heights RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Monthly maximum + 0.10 m | 310.19 | 248.58 | −227.13 | 316.59 | 296.98 |
| Mean high water | 504.90 | 444.29 | −419.77 | 451.02 | 598.28 |
| 2012 group mean | 263.25 | 219.93 | −197.12 | 277.49 | 232.19 |

| Receiving creek | Plug origin | Monthly maximum RMSE | Mean high water RMSE | 2012 mean RMSE |
| --- | --- | ---: | ---: | ---: |
| Indiantown | Indiantown | 178.53 | 405.00 | 111.31 |
| Indiantown | Phillips | 323.58 | 591.06 | 246.07 |
| Phillips | Indiantown | 210.23 | 427.75 | 220.07 |
| Phillips | Phillips | 451.78 | 568.64 | 394.76 |

The monthly-maximum curve had lower error than the high-water curve in all four combinations. Its overall RMSE exceeded the constant forecast by 17.8%. The MHW curve assigned zero biomass to 14 of 24 positive row means. The monthly-maximum curve assigned zero to two, both at the lowest Phillips Creek height, where the two plant sources yielded about 313 and 809 g/m². Among the six heights sampled in each panel, the monthly-maximum curve selected the row with highest measured biomass in five of eight panels, including three of four in 2013. MHW selected it in zero. The top two measured means were separated by only 3.3 g/m² in one panel. Within-row uncertainty and spacing between rows limit the interpretation of these ranks.

| Sensitivity | Monthly maximum RMSE | Mean high water RMSE | 2012 mean RMSE |
| --- | ---: | ---: | ---: |
| Interpret Appendix heights directly as MSL | 295.49 | 485.97 | 263.25 |
| Use elevations from the left array | 302.61 | 505.51 | 263.25 |
| Use elevations from the right array | 320.96 | 510.48 | 263.25 |
| Half the published total mean tidal range as the MHT proxy | 310.19 | 503.52 | 263.25 |
| Use each harvest year’s NOAA mean sea level | 290.65 | 488.01 | 263.25 |
| Omit the off-scale 2012 calibration row | 322.40 | 507.57 | 289.53 |

## Independent checks and limits

The primary extraction reads vector error-bar joints, axes and measured flooding durations. A separate implementation reads all 96 surveyed pipe positions from PDF text cells, locates 47 colored biomass marks in Poppler-rendered images and fits the models with NumPy. Burns explains why one 2012 mean lies above the Figure 18a plotting window. The joint of its two error-bar segments gives 1,079.60 g/m². Independently, the published quadratic with an intercept preserves the sum of its six input masses. Subtracting the five raster-read means from the sum implied by that equation gives 1,079.44 g/m². The other 47 means agreed within 1.42 g/m². Recomputed R² values agreed with all eight printed values within 0.00135. Across the primary case and six sensitivities, the two implementations agreed within 0.61 g/m² on all 504 model-by-row forecasts and within 0.83 g/m² on the checked error summaries. These are repeated calculations on 24 test means. [Original off-scale point discussion and figure](https://www.vcrlter.virginia.edu/thesis/Burns_Talia_2015.pdf#page=66)

NOAA’s monthly series contains 197 months with both a verified monthly maximum and mean sea level during 2000–2020, of 252 calendar months. Subtracting a linear trend fitted to the monthly MSL observations from the corresponding highs gives a median of 1.042 m, within 0.009 m of the paper's 1.05 m. The products, coverage and detrending procedures differ. The annual sensitivity uses the mean of 12 monthly MSL observations in each field year. Those annual means are +0.015 m NAVD88 in 2012 and −0.009 m NAVD88 in 2013, and include months after the harvest. [NOAA Wachapreague station](https://tidesandcurrents.noaa.gov/stationhome.html?id=8631044)

There are two receiving creeks, two origins, one August holdout year and four shared arrays. Numbers of plugs differ among row means and individual masses are unavailable here. Starting densities, source sediment, local hydrology and the March 2013 versus May 2012 planting dates can all affect August biomass. The long-record gauge gives regional tidal levels. Absolute local tidal datums at the arrays during both harvest seasons are unknown. The survey was tied to a datum after both harvests and covers a subset of pipe positions. These observations measure the transfer performance of two fixed curves and a constant. They cannot identify a flooding mechanism, an estuary-wide growth boundary, the peak of a continuous natural-marsh curve, or a response to a particular future sea-level rise.

## Prospective field prediction

In a new registered experiment across at least four separate estuaries, predict at least 10% lower second-year biomass RMSE for the monthly-maximum curve than for the mean-high-water curve. Freeze a two-year planting and August harvest schedule, local plug source, plot identities, common survey datum, gauge and pretrial tidal record before measuring biomass. Register at least six common elevations per estuary with at least three planting units per elevation and year. Across the trial, cover both sides of both candidate optima. Clip, dry to constant mass and measure all live shoots consistently in both years. Average biomass per area across units in each row. Estimate the two amplitudes and constant in year one and calculate RMSE with equal estuary weight in year two. A gain below 10% falsifies the registered prediction. Missing registered harvests, insufficient coverage or zero reference RMSE make the result inconclusive. The archived harvests are separate from this future test.

`prospective.py` accepts two CSVs. The preregistration columns are `estuary,level,year,unit,z_m_msl,mmmhw_m_msl,mhw_m_msl`. Give each physical planting unit a unique identifier within estuary and year. Register a fixed row target elevation and station limits relative to the same local MSL. The observation columns are `estuary,level,year,unit,harvest_date,dry_mass_g,area_m2`. Use an ISO harvest date and a positive sampled area. The scorer checks identifiers and coverage. Reviewing field independence, gauge provenance and the timing of registration requires the field records.

## Reproduction

From this artifact directory, the bundled survey, row means, two NOAA responses and cited model parameters support offline historical scoring with the Python standard library. The fresh-source route also needs the Python packages in `requirements.txt` and the `pdftotext` and `pdftoppm` commands from Poppler. Use an empty work directory for a clean replay.

```bash
python analyze.py input /tmp/virginia-marsh-offline
python fetch.py /tmp/virginia-marsh-source
python extract.py /tmp/virginia-marsh-source/burns-vcr.pdf /tmp/virginia-marsh-source
python analyze.py /tmp/virginia-marsh-source /tmp/virginia-marsh-replay
python verify.py /tmp/virginia-marsh-source/burns-vcr.pdf /tmp/virginia-marsh-source /tmp/virginia-marsh-replay
python -m unittest -v test_prospective
```

The field archive’s numerical observations and the fitted and held-out predictions are included. The thesis is available from the Virginia Coast Reserve. `sources.json` gives source versions and SHA-256 digests. `design.md` and `extraction-note.md` preserve the decisions recorded before forecast scoring. `prior-art.json` records the overlap checks and the search services’ coverage limits.
