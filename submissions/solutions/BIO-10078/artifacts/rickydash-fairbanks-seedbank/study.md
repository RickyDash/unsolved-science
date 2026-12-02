# Forecasting the Fairbanks seed bank five years beyond a published decline curve

Curves published after 19.7 years of burial missed a subsequent field census by **1.196 viable seeds per 100** on average across 17 species. Carrying the last measured count forward gave 1.321, and updating each curve from the last measurement gave 1.190. Omitting American dragonhead reversed the published curve's advantage over the last census. This later recovery measures the survival component of seed-bank density in a known starting cohort. [Frozen forecasts and observed counts](results/predictions.csv)

## Field measurements and forecast date

On 2 October 1984, researchers at Fairbanks, Alaska, buried mesh bags containing 100 seeds of a single species. The design allocated four blocks at each of two depths (2 and 15 cm) to each recovery. Conn, Beattie and Blanchard used recoveries through May 2004 to fit B × R^t, where B is fitted initial viability, R is the annual fraction remaining and t is years since burial. They published B and R for each species and combined depths when their test supported a common curve. Bluejoint reedgrass, marsh yellowcress, prostrate knotweed and wild oat had separate curves by depth. [2006 study, Tables 1 and 2](https://doi.org/10.1614/WS-05-161R.1)

Conn and Werdin-Pfisterer then assayed separate bags from the same burial, recovered from 26 May to 3 June 2009. Their total includes seeds germinating before or after scarification and ungerminated seeds whose embryos stained as viable. In 12 of 17 species, at least one later depth group still yielded viable seeds. The authors published the later means, the comparison with 2004, evidence of clustering among bags and a discussion of microsites. They also described rapid early losses followed by slow decline in some species. Those observations and interpretations precede this forecast test. [2010 field study, Table 1 and Figure 1](https://doi.org/10.1614/WS-D-09-00084.1)

The 21 published groups represent 136 planned 100-seed bags per census. The data available for scoring are 21 group means. The same bags cannot be followed through both assessments. Mesh bags, the fixed initial density and one shared field limit transfer to naturally replenished soil seed banks. The data do not identify density dependence, the cause of mortality, adult plant density or the number of seedlings that will emerge. [Field-table extract](input/field-tables.csv) · [Source versions](sources.json)

## Out-of-time scores

Define V as the 19.7-year group mean printed in 2006. The four forecast rules use only information published by 2006. No coefficient was estimated from the 24.7-year response. Calculate the absolute difference between the forecast and the observed **group mean**. For species with separate depths, average the two errors first, then give every species one vote. Equal weight per table row gives the four split-depth species twice the weight of a pooled species. The signed column reports forecast minus observed. [Prescore design](design.md)

| Forecast at 24.7 years | Mean absolute error, equal species | Mean signed error, equal species | Root mean squared error, equal species | Mean absolute error, equal table rows |
| --- | ---: | ---: | ---: | ---: |
| Published curve, B × R^24.7 | 1.196 | −0.844 | 2.052 | 1.330 |
| Last census, V | 1.321 | +0.521 | 2.738 | 1.267 |
| Updated curve, V × R^5 | 1.190 | −0.634 | 1.997 | 1.283 |
| Zero viable seeds | 4.300 | −4.300 | 12.811 | 3.900 |

For American dragonhead, the 2006 curve predicted 54.34 and the last census predicted 62.3. The later field mean was 51.9. Removing this species changes curve minus last-census absolute error from −0.125 to **+0.365**. For shallow marsh yellowcress, the same curve predicted 2.22 and the last census predicted 8.5, against 10.8 observed. Removing marsh yellowcress changes the overall contrast to −0.333. The small species-balanced advantage of the original curve depends on which of these taxa the comparison includes. [All species-deletion scores](results/scores.json)

![Five-year forecast error by weighting scheme, species omission and printed precision](forecast-errors.png)

Four 19.7-year means changed between the 2006 and 2010 tables. Flixweed changed from 0.3 to 0.5, Pennsylvania smartweed from 3.3 to 2.4, rough cinquefoil from 1.4 to 1.6 and shepherd's-purse from 1.9 to 1.3. Using the later retabulation puts the updated curve at 1.216 and the last census at 1.303. The published curve remains at 1.196. This switches the order of the two curve forecasts. The source tables do not explain the revisions. [Both versions of the early counts](input/field-tables.csv)

The annual survival multiplier was printed to two decimal places. Allowing half of the last displayed digit for B, R and the census means gives a conservative enclosure of **−0.420 to +0.457** for published curve minus last-census mean absolute error. This measures sensitivity to numeric precision. Sampling variation across bags is additional. In a follow-up calculation, changing only American dragonhead's R from 0.980 to 0.984, which also prints as 0.98, changes that contrast from −0.125 to +0.214. Holding the printed coefficients fixed and reconstructing means from integer seed counts under the planned bag denominators gives −0.127. Without the bag-level harvest data or unrounded coefficients, the paper-specific scores and their sensitivity are the identifiable results. [Rounding bounds, integer-count check and coefficient examples](results/scores.json)

## Prospective field prediction

For a new five-year pair in the original long-term cohort, predict that a late field census will lower the updated curve's species-balanced mean absolute error by **at least 0.25 viable seed per 100** relative to projection from the 1984 burial. Specify the 44.7- and 49.7-year recoveries, corresponding to spring 2029 and spring 2034. At 49.7 years use the published B × R^49.7 and, separately, the measured V44.7 × R^5. Keep all 17 species and the four original split-depth groups. The margin is a prospective performance requirement. The historical update improved mean absolute error by just 0.006.

This field test requires confirmation that the original trial has unopened packets allocated to both dates. The source documents the 50-year design. Its current inventory and future field schedule are unverified. Register the two forecasts and sampling positions before excavation, preserve the block identifiers and count viable seeds as in the original trial. If the inventory is unavailable, the prospective test remains unperformed. [Protocol](design.md)

Subtract the updated forecast's mean absolute error from the original curve's error. An improvement at or above 0.25 supports the prediction on the new census. An improvement below 0.25 refutes it. With missing packets, each missing original 100-seed packet can contain 0 to 100 viable seeds. The scorer propagates the corresponding count intervals through both forecasts and the later observed mean. A lower bound at or above the margin supports the prediction, an upper bound below it refutes the prediction, and a bound spanning the margin leaves it unresolved. Input columns are `species`, `depth_cm` (2 or 15), `block` (1 through 4), `count_44_7` and `count_49_7`. A missing count is blank. A missing row denotes both counts missing for that position. Pairing by block identifies matched *positions* at two recovery dates, each supplying a separate bag. [Prospective scorer](prospective.py)

## Reproduction and attribution

Python 3.12, Poppler pdftotext and the packages in requirements.txt reproduce the analysis. The input CSV contains numeric facts from the papers. The dated PDF versions are identified by their public university archive URLs and SHA-256 digests. These commands fetch the sources, rebuild the input, rerun every historical score and check the outputs from two separate PDF readers.

```sh
python -m pip install -r requirements.txt
python fetch.py --out /tmp/fairbanks-seeds/pdfs
python extract.py --source /tmp/fairbanks-seeds/pdfs --out /tmp/fairbanks-seeds/field-tables.csv
cmp input/field-tables.csv /tmp/fairbanks-seeds/field-tables.csv
python analyze.py --input /tmp/fairbanks-seeds/field-tables.csv --out /tmp/fairbanks-seeds/results
diff -r results /tmp/fairbanks-seeds/results
python verify.py --source /tmp/fairbanks-seeds/pdfs --table /tmp/fairbanks-seeds/field-tables.csv --results /tmp/fairbanks-seeds/results
MPLCONFIGDIR=/tmp/fairbanks-mpl python figure.py --scores /tmp/fairbanks-seeds/results/scores.json --out /tmp/fairbanks-seeds/forecast-errors.png
```

The independent implementation extracts the 21 rows by word positions using MuPDF and calculates the forecasts with 40-digit decimal arithmetic. It checks all 84 primary forecasts, all species and weighting schemes, three input versions, the rounding bounds and two alternative printed-precision examples. Once field counts exist, the prospective command is `python prospective.py --table input/field-tables.csv --packets future-packets.csv`. [Reproducibility manifest](repro.json) · [Literature and registry checks](prior-art.json)

Field measurements and fitted curves come from Jeffery S. Conn, Katherine L. Beattie and Arny Blanchard (2006), and Jeffery S. Conn and Nancy R. Werdin-Pfisterer (2010), in *Weed Science*. These authors retain credit for the field design, sampled plants, measured viability, fitted curves and published ecological interpretations. [Calibration study](https://doi.org/10.1614/WS-05-161R.1) · [Later retrieval](https://doi.org/10.1614/WS-D-09-00084.1)
