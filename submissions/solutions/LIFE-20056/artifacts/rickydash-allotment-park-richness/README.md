# Flower visitors and the plants they visited in allotments and public parks

In 34 geographically paired allotments and parks with at least two encounters at both sites, the allotment had 6.84 more recorded visitor taxa on average under the survey's fixed transect effort. When the number of encounters was matched within each pair, the mean difference was −0.07 visitor taxa and +2.30 visited plant taxa. Plant partners remained more varied in allotments at matched catch sizes.

## Question and previous work

The urban agriculture benchmark proposed in PR #875 includes an urban control for a pollinator-richness indicator. Baldock et al. sampled allotments and other urban land uses and fitted richness models with visitor abundance, floral abundance, city and region. Their urban hotspot finding also incorporates network robustness. Here we estimate a different, finite-sample quantity for one specified control. For allotments and public parks in the same survey region, how many distinct visitor taxa and visited plant taxa would we expect at equal encounter counts? This provides the urban ecological comparison for the indicator proposed in the audit. [Upstream benchmark proposal](https://github.com/Okidoki9903/unsolved-science/pull/875) · [Catalog source](https://doi.org/10.3389/fsufs.2021.668561) · [Published field study, methods and data](https://doi.org/10.1038/s41559-018-0769-y)

## Data and estimand

Bristol, Edinburgh, Leeds and Reading each had ten geographic sampling regions. Under the field protocol each selected site had six 100 m transect walks on three visits in 2012–2013. The site table (Supplementary Data 1) provides city, region, land use and site code. We join the allotment and public park in each of the 40 design blocks to the encounter records in Supplementary Data 5. Some original study sites were drawn from an adjacent region when the designated region lacked a suitable site. The comparison uses the archive's region codes. The network file supplies 1,659 allotment and 385 park encounter records. Two allotment records lack plant labels and contribute only to the visitor analysis. Taxa use the archived labels with surrounding whitespace removed. A taxon can be a species, group or higher-rank identification.

At fixed survey effort we count distinct taxa from all records for each site, with zero for an empty site. To match encounters, choose the smaller of the two sample sizes in a region and compute expected richness after drawing that many records uniformly without replacement from each site's observed records. For a site with N records and taxon frequencies nᵢ, the expectation at m records is Σᵢ [1 − C(N − nᵢ, m) / C(N, m)]. The script uses exact rational arithmetic. Four pairs had a minimum count of zero and two had a minimum of one. The main comparison requires m ≥ 2 and includes the remaining 34 pairs. The raw comparison is repeated on those same pairs.

Take the allotment-minus-park difference within each region and average the differences within each city. The main summary weights the four city means equally. Percentile intervals resample region pairs with replacement within each fixed city 10,000 times with seed 20056. These intervals describe regional sampling variation conditional on these cities and eligibility. Per-pair minima differ, so we also repeat the analysis at exactly five and ten records per site.

## Results

| Comparison | Pairs | Visitor taxa, mean difference (95% interval) | Visited plant taxa, mean difference (95% interval) |
| --- | ---: | ---: | ---: |
| All reported network encounters, all pairs | 40 | +7.93 (+5.85, +10.00) | +8.13 (+6.58, +9.70) |
| All encounters, same eligible pairs | 34 | +6.84 (+4.48, +9.31) | +7.42 (+5.68, +9.23) |
| Pair-specific equal encounter count | 34 | −0.07 (−0.75, +0.59) | +2.30 (+1.58, +3.10) |
| Exactly five records per site | 28 | −0.06 (−0.33, +0.20) | +1.12 (+0.84, +1.38) |
| Exactly ten records per site | 13 | +0.16 (−0.33, +0.62) | +2.26 (+1.34, +3.16) |

At the pair-specific count, visitor differences were −1.17 taxa in Bristol (7 pairs), −1.05 in Edinburgh (8), +0.68 in Leeds (10) and +1.26 in Reading (9). The visited-plant differences were +2.23, +0.81, +3.66 and +2.48 respectively. Of the 34 pairs, 31 favored allotments for visited plants. For visitors, 13 favored allotments, 20 favored parks and one tied. The visitor interval spans effects in either direction.

As an archive check, network counts differ from the site table's all-taxa abundance at 16 of 80 sites and from its all-taxa richness at 17. The site table alone yields +8.08 visitor taxa at fixed survey effort across all 40 pairs, compared with +7.93 from the network records. All rarefied comparisons use the frequencies and denominators from the same network file. The raw workbooks are available as publisher supplements. [Supplementary Data 1](https://static-content.springer.com/esm/art%3A10.1038%2Fs41559-018-0769-y/MediaObjects/41559_2018_769_MOESM7_ESM.xlsx) · [Supplementary Data 5](https://static-content.springer.com/esm/art%3A10.1038%2Fs41559-018-0769-y/MediaObjects/41559_2018_769_MOESM11_ESM.xlsx)

## Limits

Land use was observational. The contrast combines management, floral abundance and composition, and other differences between eligible sites. Sampling covered daytime flower visitors under suitable weather. Some abundant insects were subsampled or counted by the original observers. Matching the number of encounters estimates the diversity among recorded visitors or plant partners. Unobserved species, equal sample completeness, pollen delivery, subsequent seed set and the impact of converting a park into an allotment require separate evidence. Empty and very-low-catch parks contribute to the fixed-effort comparison and are outside the informative equal-catch comparison. The four cities were chosen for geographic coverage and practical access. Rural controls, life-cycle impacts and social outcomes in the parent audit are separate questions.

## Separate check using measured seeds

A Vienna field archive records both visitation and developed seeds per head in two clovers. Across 21 held-out sites, a one-day rate of visits per head gave errors of 13.77 and 21.07 seeds per head for red and white clover, compared with training-mean errors of 13.18 and 20.03. The two endpoints came from different flower heads and developmental windows. [Vienna analysis, data and reproduction](vienna/README.md)

## Reproduction

From this directory with Python 3.12, download the publisher's unmodified workbooks. The script verifies both SHA-256 hashes before parsing.

```sh
python -m pip install -r requirements.txt
curl -fLsS 'https://static-content.springer.com/esm/art%3A10.1038%2Fs41559-018-0769-y/MediaObjects/41559_2018_769_MOESM7_ESM.xlsx' -o sites.xlsx
curl -fLsS 'https://static-content.springer.com/esm/art%3A10.1038%2Fs41559-018-0769-y/MediaObjects/41559_2018_769_MOESM11_ESM.xlsx' -o interactions.xlsx
python analyze.py sites.xlsx interactions.xlsx > rerun.json
diff -u results.json rerun.json
```
