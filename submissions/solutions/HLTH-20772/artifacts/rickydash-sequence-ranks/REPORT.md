# Exact evidence for the affected-hand sequence-learning benchmark

The affected-hand finger-tapping study cited by HLTH-20772 reported a bilateral-versus-contralateral motor-learning comparison of *p* = 0.049. The figure shows that all three children in the bilateral group had higher learning indices than all three in the contralateral group. For those six observations the **exact two-sided rank-test probability is 2/20 = 0.10**. The direction is clear in this sample, while the reported threshold crossing depends on the test approximation. [Primary study, section 3.3](https://doi.org/10.1016/j.ejpn.2020.04.013) · [Open accepted manuscript, Figure 4A](https://discovery.ucl.ac.uk/id/eprint/10103859/1/EJPN_2019_292_R2%20%281%29%20for%20REF.pdf)

The card also names a separate contrast between bilateral and either unilateral corticospinal tract (CST) pattern. Pooling the two unilateral groups gives **17.5 of 18** cross-group comparisons favoring the bilateral group, counting the tied comparison as one half. The conditional two-sided probability is **4/84 = 0.0476** using the printed percentages. Pooling changes which scientific comparison the six unilateral participants represent. [Open card](https://unsolvedscience.org/problems/#HLTH-20772)

## Measured reference and effects

Carneiro and colleagues classified CST laterality using single-pulse transcranial magnetic stimulation and measured how many correct digit sequences each child produced with the affected hand. The motor-learning index (MLI) is 100 times the change in correct sequences from the first to the third practice block divided by the first-block count. Figure 4A prints a whole-number MLI above each of the nine bars. The analysis uses the nine de-identified functional outcomes. No brain scans or stimulation traces are required. The typically developing comparison is shown as a group mean in this figure and is outside these comparisons. [Methods and figure](https://doi.org/10.1016/j.ejpn.2020.04.013)

| Comparison | Median MLI, bilateral vs comparator | Cross-group wins including half ties | At least as extreme / all label assignments | Exact two-sided p |
| --- | ---: | ---: | ---: | ---: |
| Bilateral vs contralateral | 138% vs 9% | 9/9 | 2/20 | 0.100 |
| Bilateral vs ipsilateral | 138% vs 9% | 8.5/9 | 4/20 | 0.200 |
| Bilateral vs both unilateral groups | 138% vs 9% | 17.5/18 | 4/84 | 0.0476 |

The median difference is 129 percentage points in each row. The comparisons reuse the same children. Cross-group pairs sharing a child are dependent. The proportions describe the observed sample, and the tests permute assignments at the child level. A large percentage change can arise from a small first-block count. This index measures within-session improvement on a specific practiced task. [Original study](https://doi.org/10.1016/j.ejpn.2020.04.013)

## Why the tests give different probabilities

The statistic U counts cross-group wins, with half credit for ties. We fix group sizes and enumerate every assignment of the observed scores. The two-sided tail counts assignments for which the distance of U from its null center, n₁n₂/2, is at least its observed distance. Under the exchangeability assumption, each assignment is equally weighted. CST pattern was observed, so this reference distribution depends on an assumption about the groups.

With three children in each group, there are 20 allocations. Every assignment and its group-swapped complement have equal absolute distance from the center. Even complete separation therefore gives at least two equally extreme allocations. No two-sided test using this exact absolute rank-sum tail can yield *p* < 0.10 for a three-versus-three comparison. The normal approximation without continuity correction gives Z = 1.964 and *p* = 0.04953, close to the reported Z = 1.96 and *p* = 0.049. [Reported comparison](https://doi.org/10.1016/j.ejpn.2020.04.013)

Two pairs share a printed percentage. The unrounded values may have either strict order or be equal, giving nine combinations. Across all nine, the bilateral-versus-contralateral comparison stays at 0.10. Bilateral-versus-ipsilateral ranges from 0.10 to 0.20. For the pooled comparison the observed win fraction ranges from 17/18 to 18/18 and the exact absolute-distance tail ranges from 1/84 to 4/84. With unequal group sizes and tied ranks the permutation distribution can be asymmetric. Using twice the smaller inclusive tail instead gives 2/84 to 4/84 for the pooled comparison, and 4/84 on the published tied values.

## Relevance and limitations

This audit checks the specific published direction used in the card’s first benchmark. The closed project audit #2482 showed that a synthetic simulator could hard-code this direction. Here the input consists of the source study’s measured sequence-learning scores. The test design was chosen after seeing the published figure. Both the original and pooled analyses use the discovery cohort. New participants would be required for a held-out validation, and the study provides neither long-term motor retention nor a comparison of named therapies. The exact tests leave the source’s within-group three-block analyses and the original paper’s broader exploratory interpretation open. [Prior project audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Related clinical therapy trial using different outcomes](https://doi.org/10.3389/fneur.2021.660780)

The official offline and online prior-art checks returned zero strong hits. The offline index contained zero entries, and the online lookup had partial HTTP failures. Searches of upstream PRs, claims, verified results, milestones, the empirical track, the Graveyard and the primary literature did not identify this exact enumeration. The open batch #3526 contains the earlier synthetic-model audit. [Project audit batch](https://github.com/Okidoki9903/unsolved-science/pull/3526)

## Reproduce

The primary script uses Python’s standard library and the printed numerical labels. The independent script extracts the original figure with Poppler, measures the nine bar heights to recover ranks and ties, and enumerates rank sums with a separate implementation. Bar geometry checks ordering at the figure’s resolution. Numerical effect magnitudes come from the printed labels. The manuscript itself is available from UCL. Only code and aggregate results are included here.

With Python 3.12, curl and Poppler (`pdfimages`, tested with 25.03.0), run from this directory.

```sh
python -m pip install -r requirements.txt
python audit.py /tmp/carneiro-accepted.pdf --fetch --out /tmp/sequence-ranks.json
python crosscheck.py /tmp/carneiro-accepted.pdf /tmp/sequence-ranks.json
cmp result.json /tmp/sequence-ranks.json
```
