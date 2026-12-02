# Does Yellowstone’s early density breakpoint distinguish stem losses a decade later?

The two lodgepole pine stands above the published breakpoint at age 25 lost about **12,675 stems/ha/year** over the following decade. The other twelve lost about **173 stems/ha/year** on average. Carrying the earlier two-slope relationship forward predicted a high-minus-low difference of **−10,584 stems/ha/year**. The observed difference was approximately **−12,501**. The sample contains no starting densities between about 64,000 and 281,000 stems/ha, so it offers little information on the precise location of the breakpoint.

![Annual change in lodgepole stem density across 14 plots. Two very dense plots account for the largest losses. The earlier breakpoint lies in a broad gap in starting density.](density-change.png)

## Field comparison

Turner et al. measured live lodgepole pine in stands that regenerated after the 1988 Yellowstone fires. Their 1999–2012 model used 69 pairs and found a change in the slope of net stem-density change at **72,177 initial stems/ha**. Keller et al. later revisited 14 stands chosen to span early stand densities. Their study reports nitrogen pools, structural changes and a paired test of overall stem density. Here each stand's density at nominal age 25 sets its group. The outcome is its signed net change in stems/ha divided by the nominal 10 years to age 35. The later surveys share the fire history and part of the plot network used in the earlier work. Only the later period is held out. [Historical density model, Table 2](https://doi.org/10.1890/15-1585.1) · [Original 35-year study](https://doi.org/10.1002/ecy.70546) · [Field project report documenting the overlapping plots](https://nrfirescience.org/sites/default/files/LandscapeVariabilityAfter1988YellowstoneFires.pdf)

The later study counted lodgepole pine along three belt transects in each 0.25-ha study plot. The earlier codebook records narrower belts and an area correction at eight particularly dense sites. The reported stand densities are estimates expanded from the sampled area. The EDI archive required sign-in in this environment. We measured the centers of all 14 paired points in the open supplement's density panel and calibrated each linear axis from four printed ticks. This also recovers circles overplotted at low density. The plot IDs in this contribution order those points by starting density. [Later field-data deposit](https://doi.org/10.6073/pasta/5728a1743dcb34e3c9d2e2c053eda63c) · [Paired observations in Appendix S1, page 5](https://pmc-oa-opendata.s3.amazonaws.com/PMC13640499.1/ECY-107-e70546-s001.pdf) · [Earlier field data and codebook](https://doi.org/10.5061/dryad.1pr7k)

## Magnitude and sensitivity

| Measure | Above 72,177 stems/ha | At or below 72,177 stems/ha |
| --- | ---: | ---: |
| Measured plots | 2 | 12 |
| Mean annual net change (stems/ha/year) | −12,675 | −173 |
| Mean change as a percentage of starting density over the decade | −40.6% | −5.1% |

The contrast stayed between −13,440 and −11,563 stems/ha/year after omitting each stand in turn. Moving the grouping threshold to the lower limit of the original breakpoint estimate (59,087 stems/ha) placed three stands above it and gave a contrast of −8,809. At the upper limit (88,165 stems/ha), the same two stands were above the threshold. Many cutoffs would give exactly the same grouping. [Threshold sensitivity](results/thresholds.csv) · [Stand deletions](results/omit_one.csv)

The two independent graphical extractions differed by at most 6 stems/ha across the 28 coordinates. Their primary extraction gave mean densities of 58,594 and 39,001 stems/ha, within 29 stems/ha of the paper's respective means. Varying each coordinate independently by ±0.25 PDF points gave a contrast from −12,795 to −12,208 stems/ha/year. At ±1.5 points, approximately one marker radius, it ranged from −14,180 to −10,836. Neither tolerance changed the primary group membership. Small individual losses in the lower group can change sign within these reading tolerances. The bounds cover graphical precision. They exclude field sampling uncertainty. [Extracted measurements](results/pairs.csv) · [Sensitivity bounds](results/results.json)

## What the earlier model forecast

The earlier model measures change over 13 years. We applied its printed slopes to log10(initial stems/ha + 1), with a continuous join at 4.8584. Taking the difference of group means removes the unreported intercept. Dividing that prediction by 13 and the later observed change by 10 assumes the earlier average annual relationship can transfer to an older decade. The comparison below assigns all plots equal weight within group. An alternative reading of the upper coefficient as a change in slope gives −10,697 stems/ha/year.

| Forecast of the high-minus-low annual change | Predicted contrast (stems/ha/year) | Absolute error (stems/ha/year) |
| --- | ---: | ---: |
| Carry forward the published two-slope relationship | −10,584 | 1,917 |
| Use a constant fractional change estimated from 64 earlier pairs | −8,280 | 4,222 |
| Retain each starting density | 0 | 12,501 |

For the smooth comparison, we fitted a single fraction of initial density to the older net changes using the 64 common sites without a new-GPS flag. It estimated a 36.3% decline over the historical 13-year interval. The historical stand densities alone determine this parameter. It allows a dense stand to lose more stems even when its proportional loss is the same as a sparse stand's. [Earlier calibration pairs](results/training.csv)

Individual forecasts also require an intercept. The historical paper omitted three plots because their 1999 location could not be recovered precisely. The workbooks contain 72 shared names and flag eight corrected GPS locations. Conditional on equal-weight least squares and the published rounded slopes, we evaluated every way to omit three of the 72. Across those 59,640 assignments, the later per-plot mean absolute decade error ranged from about **4,087 to 5,486 stems/ha**, versus **8,042** under the smooth comparator and **19,768** under persistence. Keeping the 13-year change unscaled gave a range of 3,008 to 6,229 over the later decade. Each range describes alternative reconstructions. Separate left/right line fits using the archived summaries did not reproduce all three printed coefficients at their reported precision for any omission set. The between-group comparison uses the published coefficients directly. [Calibration audit and forecast ranges](results/results.json)

## What these observations identify

The earlier relationship anticipated the scale of the group difference in these 14 selected stands. The two high-density plots supply all the observations above the breakpoint. Both came from the same regional fire year. Initial density also enters the change score, so error in the initial count can generate an apparent density–change association. The high-minus-low contrast and its proportional counterpart describe net change. They cannot separate mortality from establishment or attribute losses to competition. Neither a population confidence interval nor a new tipping-point estimate is supported by this sample.

## Prospective field prediction

In three independent, preselected high-severity lodgepole pine fires, predict that the average high-minus-low annual change from age 25 to 35 will be negative and that the published shape will reduce mean absolute error in the **fire-level contrast** by at least 20% relative to a zero contrast. A nonnegative average contrast or an error above 80% of the zero-forecast error refutes the joint prediction.

Register two stands per fire in each of four initial-density bands (below 50,000, 50,000 through 72,177, above 72,177 through 100,000, and above 100,000 stems/ha). This gives eight stands per fire and deliberately samples the interval poorly represented at Yellowstone. At age 25, use separate, randomly positioned belt arrays for classifying density and for setting the baseline of the change measurement. Remeasure the change array at age 35. Record effort, recruits, losses and unresolved fates. Use equal stand weights within density group and equal fire weights for the final comparison. Report incomplete coverage if any planned band lacks its two stands. This independent test has yet to be run.

## Reproduce

Use Python 3.12, the versions in `requirements.txt`, and Poppler's `pdftocairo` (tested with 25.03.0). Run from this directory.

```sh
python analyze.py inputs /tmp/yellowstone-later
python verify.py inputs /tmp/yellowstone-later
python figure.py /tmp/yellowstone-later/pairs.csv /tmp/yellowstone-density-change.png
```

The primary implementation reads the PDF with MuPDF and the spreadsheets with openpyxl. The verifier interprets Poppler's separate SVG representation, reads the original spreadsheet XML, and enumerates the forecast scores independently. For a fresh download, run `python fetch.py /tmp/yellowstone-inputs` and use that directory as the input. The PDF supplement is by Keller, Cleveland, Heumann, Link, McGuire and Turner (2026), distributed unchanged under CC BY 4.0. The 1999 and 2012 workbooks and their codebook are by Turner, Whitby, Tinker and Romme, distributed unchanged under CC0. The chart here is newly drawn from the published points. [Source versions and licenses](sources.json)
