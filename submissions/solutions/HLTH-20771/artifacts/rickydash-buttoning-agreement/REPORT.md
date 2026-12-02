# How often did a six-month buttoning-video change coincide with a clinical peg-test change?

In a multiple-sclerosis study, 37 participants completed six months of follow-up. Figure 6 reports how often a smartphone video metric and the clinical Nine-Hole Peg Test (9HPT) flagged change in the same hand. Across eight categorical comparisons, **at most 25% of the video flags coincided with a peg-test flag**, allowing each plotted cell to differ by up to 2.5 percentage points from its label. This bound holds with or without a known participant count. With a wider allowance of five percentage points per cell, the upper bound among denominators up to 37 is **30%**. These are bounds on the observations in the figure. [Published Figure 6](https://pmc.ncbi.nlm.nih.gov/articles/PMC10723247/#acn351928-fig-0006) · [Journal article](https://doi.org/10.1002/acn3.51928)

## The measured comparison

The study compared changes in wrist and index-finger motion while buttoning clothing on home videos with changes in time to complete the 9HPT. It selected buttoning for longitudinal analysis after examining cross-sectional correlations. The abstract contrasts about 70% worsening on video metrics with 15% on the 9HPT. The present check asks how often both flags actually fell on the same hand in the same person. The article describes a 20% peg-test change and a video threshold based on the smallest real difference. Figure 6’s caption also refers to categorical 20% change. We used the event classifications as printed in panels A and B. Panels C and D concern numeric changes under a different rule. [Methods and longitudinal results](https://pmc.ncbi.nlm.nih.gov/articles/PMC10723247/)

The cells for each bar are video only, peg test only, both, and neither. The fraction of video flags with a clinical flag is **both / (both + video only)**. Each percentage in the categorical panels is a multiple of five. We allowed half a five-point unit on either side of every printed cell, including ties, and required the four counts to sum to the denominator. The publication leaves the rounding convention and per-bar denominators unspecified.

| Video metric | Dominant hand | Nondominant hand |
| --- | ---: | ---: |
| Wrist position path length | 11.1–14.3% | 11.1–14.3% |
| Wrist position peaks | 13.6–18.2% | 5.0–10.0% |
| Index-finger position path length | 16.7–22.2% | 5.6–11.1% |
| Index-finger position peaks | 11.5–15.4% | 4.0–7.7% |

The table gives the full compatible range for **each bar considered separately** under a 37-person denominator. For dominant wrist path length, 27–28 of 37 people could have been video-positive and 3–4 positive on both measurements. For dominant index path length, 18–19 could have been video-positive and 3–4 positive on both. The ranges describe rounding uncertainty. Sampling uncertainty is larger. For the latter metric, the union of the exact 95% binomial intervals over compatible tables runs from **3.6% to 47.6%**. The smallest attainable one-sided Fisher exact p-value for a positive association across the eight separate 37-person comparisons is **0.187**. The metrics share participants and the intervals are per comparison. [Figure and caption](https://pmc-oa-opendata.s3.amazonaws.com/PMC10723247.1/ACN3-10-2394-g006.jpg)

The denominator-free upper bound occurs for dominant index path length. Its labels are 10% both and 40% video only. Moving 2.5 points from video only to both gives 12.5 / (12.5 + 37.5) = 25%. The other two cells can remain at their labels, so this upper bound is attainable. An integer table with a smaller denominator can also attain it. Enumerating all denominators from 1 through 37 gave the same maximum. Exact results for every metric, the conditional difference in clinical flag rates, and wider-rounding checks accompany the code.

## Reconciling the clinical counts

The text reports six people crossing the clinical threshold in the dominant hand and four in the nondominant hand. A common set of 37 people can reproduce the six dominant-hand flags across all four bars. For the nondominant hand, the wrist path-length bar requires **five or six** clinical flags at that denominator. Each of the other three bars requires **three or four**. One common 37-person table population therefore cannot explain all four nondominant bars under the stated rounding assumption.

As a follow-up to this discrepancy, we allowed a smaller common denominator. Both **32 and 36** admit internally consistent same-hand clinical totals across all eight bars. Only **36** also permits the separately printed counts of six and four. This establishes compatibility. Recovering the actual denominators would require the underlying classifications or per-bar counts. The authors reported some videos that could not be analyzed. [Study flow and results](https://pmc.ncbi.nlm.nih.gov/articles/PMC10723247/)

## Relevance and limitations

Some composite progression-independent-of-relapse-activity (PIRA) definitions use a 20% slowing on the 9HPT, confirmed after 24 weeks and adjudicated against relapses. The video study provides a six-month comparison with one measured functional component. The peg test is a clinical reference with its own measurement variability. A person could change on buttoning before, or independently of, peg placement. More video flags alone therefore establish neither earlier disease progression nor false alarms. Individual trajectories, relapse timing and subsequent confirmation are unavailable in the paired figure. [Composite PIRA endpoint definition](https://doi.org/10.1002/acn3.70111) · [Study code repository](https://github.com/UCSF-MSLAB/self_care_selfies)

The original paper and preprint reported flag frequencies and cross-sectional correlations. This check derives the range of within-person reference overlap and tests whether the rounded cells admit a shared clinical total. Searches of upstream PRs and claims, the verified list, Graveyard, milestones, empirical feed, primary sources and citing papers yielded no matching analysis. The earlier same-card audit tests leakage in a predictive specification. The existing fork result checks EDSS-6 denominators in a different registry. The official local index was empty and the online search returned errors from four services. [Earlier audit](https://github.com/Okidoki9903/unsolved-science/pull/2481) · [Registry check](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20771-pira-edss-denominators) · [Preprint](https://doi.org/10.1101/2023.08.21.23294268)

## Reproduce

Use Python 3.12 and Poppler’s `pdfimages` (tested with 25.03.0) in a fresh environment. Run from this directory.

```sh
python -m pip install -r requirements.txt
python agreement.py /tmp/button-peg-source --fetch --out /tmp/button-peg-result.json
cmp result.json /tmp/button-peg-result.json
python crosscheck.py /tmp/button-peg-source /tmp/button-peg-result.json
```

The primary script checks the SHA-256 values of the published XML, Figure 6 and PDF and uses the eight bars transcribed in `labels.csv`. The independent script recovers all 32 cell labels from color-segment heights in the repository figure and the higher-resolution image extracted from the journal PDF. It enumerates video and clinical margins directly, checks Fisher tails with integer combinations, inverts binomial tails for exact intervals, and verifies the denominator-free bounds at vertices of the feasible set of cell percentages. The two images are renderings of the same study. [Source PDF](https://pmc-oa-opendata.s3.amazonaws.com/PMC10723247.1/PMC10723247.1.pdf)
