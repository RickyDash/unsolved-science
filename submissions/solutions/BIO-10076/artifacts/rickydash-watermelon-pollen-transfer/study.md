# Can a watermelon pollen count from one field season predict a later honeybee visit?

A local median of **22 grains per stigma**, measured in 2011, gave a mean absolute error of **60.24 grains** in the 2012 and 2013 field seasons. Using separate 2011 medians for flowers with nectar retained or extracted reduced that error to **57.26 grains**, an improvement of **2.97 grains per stigma**. The comparison gives the two nectar protocols and the two later years equal weight. The gain came from the bagged flowers that retained nectar. Accounting for the protocol slightly increased error on nectar-extracted flowers. The analysis concerns pollen counted after one worker honeybee visit to a female watermelon flower.

## Field comparison

Kremen and colleagues estimated watermelon pollination in northern California by combining observed visits with typical pollen counts for particular bees. They reported a median of **21 grains per honeybee visit**. Their field method protected female flowers until their first visit. They did not establish a universal single-flower value or a fruit-setting threshold of 21 grains. [Original field methods](https://doi.org/10.1073/pnas.262413599) · [Published median, p. 1111](https://doi.org/10.1111/j.1461-0248.2004.00662.x)

Cecala, Lau and Leong subsequently recorded single visits to watermelon flowers in southern California. They bagged flowers before exposure to a visitor and either retained their accumulated nectar (the control) or extracted nectar to approximate the standing crop of open flowers. Their paper already reports that nectar accumulated in bags, that honeybee handling and deposition changed with the protocol, and that native bees responded differently. Supplementary Table S4 compares pollen counts from six published datasets, including Kremen's, with those in this study. The new calculation asks how much an initial local calibration improves *subsequent flower-level prediction* and whether its value differs by protocol. The earlier direction of the treatment effect was known before the forecast was scored. [Field experiment and supplementary tables](https://doi.org/10.1111/een.12890) · [Dryad version 5](https://doi.org/10.6086/D1NH38)

We used the workbook's `Apis` sheet. All 173 records are female honeybee visits, each assigned a flower identifier unique within its farm-year. In 2011, farm A supplied 23 control and 25 extracted flowers, all with observed pollen counts. Their medians were 38 and 8 grains, respectively. Pooling all 48 flowers gave 22 grains. We fixed these medians before using the two later years. Each of the 125 subsequent flowers received three forecasts: 21, 22 and the 2011 median for its nectar protocol. The archive's separate native-bee worksheet mixes genera and sexes and has a different farm schedule. [Analysis plan](design.md) · [Source workbook and field definitions](sources.json)

## Results

Each error in the table is the mean absolute distance between a frozen forecast and the recorded number of grains on the same stigma. Counts in the denominator are measured flowers. All four missing counts were at farm C, two under each protocol.

| Later field sample | Measured / recorded | Observed median | MAE, published 21 | MAE, local 22 | MAE, local by protocol | Change from local 22 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2012 · farm C · nectar retained | 38 / 40 | 58 | 69.58 | 69.05 | 62.42 | −6.63 |
| 2012 · farm C · nectar extracted | 38 / 40 | 14.5 | 31.95 | 32.11 | 32.89 | +0.79 |
| 2013 · farm A · nectar retained | 22 / 22 | 96 | 90.64 | 90.18 | 82.91 | −7.27 |
| 2013 · farm A · nectar extracted | 23 / 23 | 20 | 49.57 | 49.61 | 50.83 | +1.22 |
| Equal weight for four samples | 121 / 125 |  | **60.43** | **60.24** | **57.26** | **−2.97** |

The 2011 protocol-specific forecasts reduced error by 2.92 grains in 2012 and 3.03 in 2013, averaging the protocols equally within year. Across the two years they reduced error by 6.95 grains on retained-nectar flowers and increased error by 1.00 on extracted flowers. The published median and the local pooled median differed by just one grain. Of 60 measured later retained-nectar flowers, 45 had counts above 21. Of 61 extracted flowers, 27 were above it and one equaled it. In both years even the 38-grain forecast for retained nectar fell below the observed median.

![Observed and predicted median pollen counts in the four field samples, with the corresponding change in mean absolute error](pollen-transfer.png)

The improvement remains between **2.53 and 3.28 grains** for the full 125-flower comparison under every nonnegative value of the four missing counts. A single missing absolute error can be arbitrarily large. Its *difference* between two forecasts is bounded by their separation. Weighting every measured flower equally gave a 2.93-grain improvement. Removing one known training date at a time gave improvements from 2.35 to 4.00 grains. Excluding the four undated training flowers gave 3.82. Using only the three dates that contained both protocols retained 25 training flowers and gave 2.33. Under equal date weights within each protocol in 2013 the gain was 3.15 grains. [All scores, calibration counts and sensitivity runs](results/scores.json) · [Individual forecasts](results/visits.csv)

## Scope

The study transferred a fixed forecast to two later years, one at a different farm and one at the calibration farm. Farm and year are confounded for 2012. That year has no individual visit dates or times in the released sheet. Records distinguish flowers, with no separate bee, colony or source-plant identifier for estimating dependence between visits. The two farm-years provide no regional precision interval. The sizes of the forecast errors also show that an individual visit can depart substantially from the applicable median.

Both later protocols used bagged flowers. Open flowers, repeated visits over a flower's life, viable pollen, ovule fertilization and fruit production entail additional measurements. The archive supports a comparison of measurement-specific forecast errors. It cannot attribute the external median's error to a particular difference in geography, cultivar, weather or assay.

## Prospective field prediction

Before scoring these archival years we specified a future test. The paired 2011 medians (38 grains for retained nectar and 8 for extracted nectar) will improve equal-protocol MAE over the pooled 22-grain forecast by at least **five grains per stigma** in at least two of three new southern California farm-years. Five grains is an operational threshold for forecast error. The improvement in each of the two archived years was smaller.

Register three independent farms and three separate growing seasons. At each farm-year, use at least 25 female watermelon flowers per protocol and observe a single worker honeybee visit per flower. Pair sampling by date and time block, allocate the nectar protocol within each block, and blind the grain counter to the protocol. Record every eligible flower, missing stigma or count, and the observed number of grains. Calculate the paired forecast-error difference for each visit and give the protocols equal weight. Do not refit the medians. Bounds for missing counts use the full sample weights. With fewer than 25 recorded flowers per arm, a farm-year remains unresolved and could still qualify. Two farm-years with lower bounds of at least five grains' improvement support the prediction. At most one farm-year able to reach five refutes it. Other incomplete outcomes remain unresolved.

## Reproduction

Run the following from this artifact directory with Python 3.12.14 and the pinned packages. The public CC0 workbook is preserved in its original form and verified against the Dryad SHA-256 and Zenodo MD5. The primary analysis uses openpyxl to read the workbook. An independent implementation parses its underlying XML directly, computes medians and errors with NumPy, and verifies each field prediction, all four cells, missing-count bounds and training-date omissions. Three numerical files reproduced byte for byte from a second download. [Pinned workbook release](https://zenodo.org/records/5005636) · [Prior-art searches and overlap](prior-art.json)

```sh
python -m pip install -r requirements.txt
python analyze.py --input input/watermelon.data.xlsx --out /tmp/watermelon-pollen-results
diff -r results /tmp/watermelon-pollen-results
python fetch.py --out /tmp/watermelon-fresh.xlsx
python verify.py --input /tmp/watermelon-fresh.xlsx --results /tmp/watermelon-pollen-results
python figure.py --input /tmp/watermelon-pollen-results/cells.csv --out /tmp/watermelon-pollen.png
```
