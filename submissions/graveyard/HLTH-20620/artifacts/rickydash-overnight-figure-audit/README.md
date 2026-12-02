# How much of two nights of four-sensor glucose monitoring can be recovered from the published figures?

Mensh and colleagues recorded four abdominal Dexcom Seven sensors in each of four adults without diabetes. Figures 2 and 3 show two author-selected nights, one with downward excursions and one with an upward excursion. They are a potential independent source for the monitor agreement question in PR #3853. The authors studied posture, excursions and correlations. Here the endpoint is the smallest mean absolute gap achievable by changing which left and right sensor readings are paired. [Original paper and captions](https://pmc.ncbi.nlm.nih.gov/articles/PMC3879750/) · [Original retiming analysis](https://github.com/Okidoki9903/unsolved-science/pull/3853)

**Only 12 of 178 nominal five-minute epochs met the four-trace reading rule.** The complete epochs support the following sample-level results. The figures omit the underlying monitor export. Most of the nominal times have overlapping strokes, gaps or an inset. The author selection and the additional selection for visibly separated sensors prevent inference about the full nights or the four-person cohort. Record this as a failed route to a second whole-night human analysis.

| Human example | Nominal epochs after zero | Outside inset | Four traces resolved | Concurrent mean gap¹ | Optimally reassigned mean gap¹ | Certified fraction retained² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Figure 2, subject 2, night 1 | 82 | 64 | 5 | 14.80 mg/dL | 14.45 mg/dL | ≥88.09% |
| Figure 3, subject 3, night 2 | 96 | 76 | 7 | 17.66 mg/dL | 17.22 mg/dL | ≥94.48% |

¹ Mean gaps use midpoints of the four glucose intervals at each retained time. The concurrent comparator first pairs the two readings on each side in glucose order at that time. The full reassignment permits any one-to-one pairing across both sensors and all retained times of the same night. The available timestamps are elapsed minutes on the figure. There are no native clock times. Absolute discrepancy between sides gives no indication of which sensor is closer to blood glucose.

² The two lower bounds hold for any choices of values in the extracted intervals under the documented reading rule. They describe uncertainty from reading the chart. The corresponding midpoint fractions are 97.64% and 97.53%. Enlarging the vertical allowance from two to five pixels gives certified bounds of 82.18% and 92.71%. Changing the horizontal window from five to seven columns leaves only one epoch in Figure 2 and six in Figure 3. With a single epoch, allowing a different time cannot improve the cost. All retained elapsed minutes, intervals and sensitivity runs are in `results.json`.

## Why the interval bounds work

Write $R_i,B_i$ for a fixed contemporaneous pairing of the two red and two blue intervals at every retained minute, in the vertical order of their strokes. Let $D$ be the minimum mean absolute cost of a contemporaneous assignment, and $W$ the minimum mean absolute cost after also permitting reassignment across time. Sorting achieves both minima, separately within each minute for $D$ and over the entire retained set for $W$. The uncrossing inequality for $a\le b$ and $c\le d$ is $|a-c|+|b-d|\le |a-d|+|b-c|$. The same ordered assignment minimizes the maximum gap because both order-matched gaps are bounded by the larger crossed gap.

Any function $f$ with slopes of magnitude at most one satisfies $kW\ge\sum_i(f(R_i)-f(B_i))$ for $k$ readings per side, under every permitted assignment. The particular pairing also gives $kD\le\sum_i|R_i-B_i|$. Consequently a nonnegative sum of the individual interval minima of $f(r)-f(b)-q|r-b|$ certifies $W\ge qD$ uniformly. Construct $f$ piecewise linearly at the interval endpoints and midpoints. On each segment choose the sign of the difference between the numbers of red and blue midpoints above it. Test the three constant choices −1, 0 and +1 on tied segments. Each function qualifies regardless of how it was selected. The negative absolute-value term is the minimum of two affine functions. For each sign the two interval coordinates separate, so testing knots and endpoints is sufficient. The check uses integer arithmetic in units of 1/200 mg/dL with $q$ on a 1/10,000 grid. These are certified lower bounds, and tighter bounds may exist.

## Why the complete epochs do not certify either whole night

For each retained minute, put its two blue values on the red side and its red values on the blue side at one unused minute. Fill any further unused minutes with identical values on both sides. This preserves every retained reading and gives identical complete-night marginal multisets, so the optimal reassigned cost of this mathematical completion is zero. The concurrent discrepancy remains positive. This construction describes information lost when retaining complete epochs. It makes no assertion about the actual missing readings or the partially visible strokes. A claim about those readings would need additional constraints or raw monitor exports.

## Reproduction

Use Python 3.12 and the versions in `requirements.txt`. The commands download the source paper, verify its SHA-256 digest, extract the two source rasters and repeat the checks. The paper and its figures remain available from the authors' publication. This branch contains numerical readings and code. [Europe PMC source PDF](https://europepmc.org/articles/PMC3879750?pdf=render)

```sh
python -m pip install -r requirements.txt
python analyze.py > replay.json
cmp results.json replay.json
python verify.py --results replay.json
```

Both programs accept `--pdf path/to/paper.pdf`. The verifier independently decodes the raw PDF image streams in MuPDF, checks the printed tick marks, reconstructs the selected intervals with rational coordinates and verifies all 12 rows. It checks the midpoint mean and bottleneck costs by solving assignment problems, checks the dual certificates by exhaustive pairs of interval knots, and constructs the zero-cost completion for each chart. See `protocol.md` for the visibility rule and every planned sensitivity check.
