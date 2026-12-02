# Temporal transfer of honeybee pollen-deposition measurements in watermelon

This plan was recorded after reading the source studies, running the project prior-art checks, inspecting the archive dictionary, checking site/year/protocol support and counting missing endpoints. No archived pollen values, calibration medians or forecast errors were inspected for this analysis. The published treatment direction and the external median were already known.

## Question and comparison

A northern California field study used the median number of pollen grains deposited on a watermelon stigma during a single honeybee visit to estimate pollinator contributions. Kremen et al. (2004) explicitly report 21 grains per visit. The earlier measurements used protected, newly opened flowers. The later southern California experiments of Cecala, Lau and Leong show that bagging can alter nectar volume and therefore the result of a single-visit assay. Their Supplementary Table S4 already compares values across studies, including Kremen's. The distinct question here is how well estimates fixed using only an initial southern field season transfer to two other seasons, and what knowing the flower's nectar protocol adds to that forecast.

Use all female Apis records in the published Apis worksheet, retaining the original year, farm, flower number and nectar protocol. The recipient endpoint is the number of pollen grains on the stigma following a single visit. The control is a bagged flower without nectar extraction. The second protocol is a bagged flower with nectar extracted to approximate standing crop in open flowers. Both are field measurement protocols. Neither is an observation on a naturally open, repeatedly visited stigma. Do not infer viable grains, fruit set, total daily pollination or yield.

## Fixed forecasts and scores

Freeze three predictions before evaluating the later years.

1. Use the external median of 21 grains per visit for each later flower. Report the bagged control separately because its protocol most closely resembles the earlier measurement.
2. Use the ordinary median of all 2011 southern observations with a known pollen count, with equal weight per flower. This model uses the initial local field season but ignores nectar treatment.
3. Use the 2011 control median for later controls and the 2011 extracted median for later extracted flowers. Preserve halves when an even-sized sample has different middle counts.

Hold out **all** of 2012 and 2013. The 2011 and 2013 Apis records are from farm A, and the 2012 records are from farm C. Farm and year effects cannot be separated in the 2012 comparison. The native-bee sheet covers other taxa, mixed sexes, different farm patterns and changing community composition. It plays no part in the honeybee forecast.

The primary effect is the difference in mean absolute error (MAE, grains per visited stigma) for the protocol-specific forecast minus the pooled local forecast. Average absolute errors over observed flowers within a year and protocol, then give the two protocols and the two years equal weights. Also score each forecast in each cell, each year and each protocol, and record the alternative flower-weighted average over all measured later visits. Report the external benchmark alongside both local estimates. Within cells report observed median and fraction of counts strictly below, equal to and above each frozen estimate. Compare the actual error with the retrospective minimum MAE achievable by a constant equal to that cell's own median. This last quantity describes headroom using later outcomes and is never treated as a forecast.

## Robustness, sampling and missingness

Report each of the two years and their distinct farms; no precision interval for a population of years is claimed. Quantify how the primary comparison changes after omitting each training date in turn. Omit the four undated 2011 rows together in a separate sensitivity and additionally train on the dated 2011 records from dates with both protocols. In 2013, report a check averaging over the dates represented in each protocol. The 2012 sheet has no calendar dates or visit times, so no day or time-of-day matching is possible across both holdout years. Do not use post-visit handling time as a predictor.

A missing pollen count remains missing. For the full set of later flowers, bound the *difference* between two forecasts' absolute errors. For a missing nonnegative count the possible difference ranges from minus to plus the absolute distance between the two estimates. These bounds are attainable at zero and at an integer at least as large as both estimates. Apply the original full-cohort year and protocol weights. Without a finite upper bound on a pollen count, the individual model MAEs do not have a finite upper missingness bound. Identify all missing cells and provide the absolute-error difference bounds for protocol-specific versus pooled and versus the external median. Do not treat flowers as independent farm or year replicates, and do not assume visitor identity across records.

## Separate prospective field test

Register the fixed 2011 pooled and protocol-specific forecasts before visiting three additional southern California watermelon farms, each in a different season. Predict that the protocol-specific forecast lowers equal-protocol MAE by at least five pollen grains per single visit in at least two of the three farm-years. The five-grain margin is a measurement prediction, without a yield interpretation. Set a minimum of 25 flowers per protocol per farm-year, pair the two protocol observations by sampling date and time block, and publish all missing counts. Use the same missingness bounds as above. An incomplete farm-year could still qualify. Two confirmed lower bounds on improvement at or above five support the prediction. At most one potentially qualifying farm-year refutes it. Otherwise the field outcome remains unresolved.
