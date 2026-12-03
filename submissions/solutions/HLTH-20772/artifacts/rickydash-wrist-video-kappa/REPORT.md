# Wrist movement against video in children with hemiplegic cerebral palsy

Dawe and colleagues reported 81.8% agreement between the affected-wrist accelerometer and video, with a prevalence-adjusted, bias-adjusted kappa (PABAK) of 0.81. Under their stated binary method, the agreement implies **0.636**. The full rounding range is 0.635–0.637. Both wrists in the cerebral palsy group fall in the authors’ **good** range. At most **one of the 11 children** could individually have reached the excellent cutoff on the affected side, conditional on the published agreement mean and standard deviation. [Journal article, pp. 724–725](https://doi.org/10.1093/ptj/pzz022)

## What was measured

The study included 11 children and adolescents with hemiplegic cerebral palsy (HCP), Manual Ability Classification System levels I–II, and 27 typically developing participants. They wore an ActiGraph wGT3X-BT on each wrist during about 20 minutes of seated play, including shaking and still periods. The devices sampled at 10 Hz. A two-second epoch counted as movement when vector magnitude exceeded 2.0 counts. A researcher blinded to the accelerometer output scored each arm on video for movement present or absent in the corresponding epoch. The article gives each arm’s mean and SD across children. Two video raters also evaluated a subset for interrater reliability. The values below come from the **criterion validity** comparison between device and video. [Methods and results](https://reltoronto.ca/wp-content/uploads/2019-Dawe-10_1093_ptj.pdf)

## Arm-specific agreement

| Group and arm | Agreement, mean (SD) | Published PABAK, mean (SD) | Implied PABAK, mean (SD) | Implied mean allowing for rounding |
|---|---:|---:|---:|---:|
| HCP, affected | 81.8% (3.8%) | 0.81 (0.04) | **0.636 (0.076)** | 0.635–0.637 |
| HCP, unaffected | 89.5% (4.1%) | 0.89 (0.04) | **0.790 (0.082)** | 0.789–0.791 |
| Typically developing, nondominant | 84.2% (4.3%) | 0.69 (0.09) | 0.684 (0.086) | 0.683–0.685 |
| Typically developing, dominant | 87.9% (4.3%) | 0.76 (0.09) | 0.758 (0.086) | 0.757–0.759 |

The last column reflects display rounding. The reported HCP coefficients would require **90.5%** agreement for the affected wrist and **94.5%** for the unaffected wrist. The mean and SD discrepancies exceed printing precision for both arms. For the typically developing nondominant arm the mean rounding envelopes touch only at 0.685. The descriptive affected-minus-typically-developing-nondominant difference changes from **+0.120** using the printed coefficients to **−0.048** using agreement (rounding envelope −0.050 to −0.046). This comparison describes the two samples. [Published results](https://doi.org/10.1093/ptj/pzz022)

For binary movement versus rest, PABAK equals $2p-1$, where $p$ is the fraction of matching epochs. The adjustment balances the two marginal prevalences at one half. It preserves observed agreement and sets expected agreement to 0.5. The identity holds after averaging children using the same weights in both calculations. The SD doubles. The paper’s **both-arm** HCP agreement of 85.6% gives 0.712. The typically developing both-arm value is 0.722 from 86.1%. Both group-wide means clear 0.70. The discrepancy concerns the arm-specific coefficients and their grading. [Chen et al., definition cited by the study](https://doi.org/10.1186/1471-2288-9-5) · [Byrt, Bishop and Carlin](https://pubmed.ncbi.nlm.nih.gov/8501467/)

## What the moments allow for individual affected wrists

The authors hypothesized PABAK above 0.70 for both groups and labeled 0.81–1.00 excellent. To put the group mean in context, we applied these cutoffs to *unrounded individual values*.

| Individual PABAK | Required video agreement | Possible number reaching the cutoff among 11 | Minimum number missing the cutoff |
|---|---:|---:|---:|
| Above 0.70 | Above 85.0% | 0–6 | 5 |
| At least 0.81 | At least 90.5% | 0–1 | 10 |

Let $n=11$, $m$ be mean agreement, $s$ its SD, and $t>m$ a cutoff. If $k$ children reach $t$, their mean is at least $t-m$ above the overall mean. The other $n-k$ children must average at least $k(t-m)/(n-k)$ below it. Squaring the two group deviations gives a lower bound on the total squared deviation of $nk(t-m)^2/(n-k)$. The available total is $(n-1)s^2$ for sample SD or $ns^2$ for population SD. We allowed the most permissive rounded inputs, $m=0.8185$ and $s=0.0385$. Both conventions rule out seven above 85% or two at 90.5%.

The extrema are attainable for continuous proportions. For example, six proportions of about 0.851075 and five of about 0.778310 attain the first maximum at the central printed mean and sample SD. The independent calculation constructs an example for every integer count in each range under both SD conventions. The saved output gives the examples at each endpoint. These examples illustrate what the summary permits. The underlying paired epoch labels and denominators were unavailable to this check, so the actual counts remain unknown. Integer epoch counts could narrow the possible ranges. [Calculations](result.json) · [Independent calculation and examples](independent.json)

## Earlier work and scope

The first author’s 2017 thesis already described good agreement. Its criterion-validity analysis included 13 participants with hemiparesis. The journal analysis included 11. At the 2.0-count threshold, thesis Figures 9 and 10 give 88.75% and 0.775 for the dominant arm, and 81.03% and 0.621 for the hemiparetic arm. Both pairs match the binary identity at their printed precision. The thesis is an earlier analysis from the same research program. The contribution here is the discrepancy in the journal estimates, the change in the descriptive contrast, and the bounds on how many of the 11 affected wrists could attain each cutoff. [Dawe MSc thesis, section 4.1.2 and Figures 9–10](https://hdl.handle.net/1807/79436)

This is an independent calculation on published, de-identified aggregates. It assumes the same children, weights, binary comparisons and epochs underlie the journal’s mean agreement and mean PABAK, as its methods describe. A change of denominator or weights would need the underlying observations or analysis code to resolve. The reference measures visible wrist movement during supervised play. Purposeful hand use, performance at home, change across visits, corticospinal organization and therapy response were outside this comparison.

For HLTH-20772 this checks one candidate component of a motor outcome. The four upstream PRs covered the card source, the closed synthetic-model audit, the bundled audit and the open Actigraph/AHA analysis. The earlier fork study used a different cohort and therapist-rated duration ratios. Searches of project claims, verified results, milestones, the empirical track, the Graveyard, upstream PRs, the journal, thesis and indexed correction records located no prior report of these bounds in the journal cohort. The project’s initial offline index was empty. Its initial online pass had zero strong hits and returned errors from arXiv, Semantic Scholar and Grokipedia. The final online check also found zero strong hits, with only Grokipedia unavailable. [Card](https://unsolvedscience.org/problems/#HLTH-20772) · [Closed audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Actigraph/AHA PR](https://github.com/Okidoki9903/unsolved-science/pull/3956) · [Quebec wrist-ratio study](https://doi.org/10.3390/s24041100)

## Reproduction

Use Python 3.12 with Poppler’s pdftotext on the path. From this artifact directory run

~~~sh
python -m pip install -r requirements.txt
python analyze.py --output replay.json
python verify.py --result replay.json --output checked.json
cmp replay.json result.json
cmp checked.json independent.json
~~~

Both scripts fetch the source PDFs and check their SHA-256 digests. Each accepts `--journal path/to/article.pdf --thesis path/to/thesis.pdf` for offline use. The first extracts the printed numbers with Poppler and uses decimal arithmetic. The second uses pypdf, computes ordinary kappa from balanced two-by-two tables, reads group sizes from paired-test degrees of freedom, and checks the equivalent order-statistic bound. The repository validator and reproducibility manifest check the submission and file hashes. The locked universal runner passes triage, then returns FAIL with “Unrecognized bio/health payload format (expected depmap, flusight, or cell_response_prediction).” The card’s clinical verifier remains pending and the result is available for scientific review. [Source versions](sources.json) · [Analysis plan written after source screening](plan.txt)
