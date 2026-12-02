# Do two timed hand assessments identify the same children as improving after HABIT?

Of 21 unambiguously numbered records with complete affected-hand measures before and after hand–arm bimanual intensive therapy (HABIT), 12 children completed both tests faster, one completed both slower, and **eight showed opposite directions of change**. Three improved only on the seven-task Jebsen Hand Function Test (JHFT) and five only on the two-trial Nine-Hole Peg Test (NHPT). The discordance proportion was 38.1% (exact binomial 95% interval 18.1%–61.6%). The rank correlation between changes in seconds was 0.330 (paired percentile bootstrap 95% interval −0.095 to 0.667). Retaining either candidate row for a repeated identifier gave eight discordant records out of 22. [Primary study](https://doi.org/10.1371/journal.pone.0313018) · [Public S1 workbook](https://doi.org/10.1371/journal.pone.0313018.s001)

## Published result and reconstructed scores

The authors reported that children were 14.3% faster on JHFT and 18.7% faster on NHPT after 30 hours of HABIT. They analyzed each outcome separately. The released worksheet permits an additional check of which children changed in the same direction on both tests. We also compared two different meanings of percentage improvement. For each person, let b and a be the before and after times in seconds. The average individual percentage is the mean of 100(b−a)/b. The reduction in the group mean is 100 times the sum of the time differences divided by the sum of baseline times. Children with long baseline times receive more weight in the latter measure.

| Primary scoring, affected hand | Complete unambiguous records | Mean before → after, seconds | Mean reduction, seconds | Mean individual reduction | Reduction in group mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| JHFT, same seven tasks at both visits | 22 | 272.22 → 224.84 | 47.38 | 13.51% | 17.40% |
| NHPT, two trials at each visit | 21 | 145.72 → 112.14 | 33.58 | 18.70% | 23.04% |

The NHPT subject-average percentage reproduces the reported 18.7% under this scoring rule. The published 14.3% JHFT is close to the 14.23% obtained from the 25 highlighted numeric cached-total pairs including both duplicated serial rows. Across those same 25 rows, the reduction in the group mean is 18.31%. These comparisons show which choices approximate the report. The workbook does not uniquely identify the authors’ scoring and aggregation decisions. [Article, results and Fig. 5](https://doi.org/10.1371/journal.pone.0313018)

## Reconstructing the reference

The study’s flow diagram reports 30 children completing therapy, 29 included in the immediate post-HABIT analysis and 23 in the final longitudinal analysis. The `Behavioral` worksheet has 33 numbered rows and 32 distinct serial numbers. The authors' note in B40 says highlighted rows were included in the analysis. Every numbered identifier cell carries the colored fill. Only **25** rows have the colored fill on the JHFT and NHPT outcome cells themselves. We read the actual fill on P, Q, T and W, which agrees across all four columns. Reading values alone discards this participation metadata. The separate accelerometer worksheet has 33 distinct serial numbers. Cross-sheet linkage would require an explicit participant crosswalk. All paired directions here use scores on the same behavioral row.

Two highlighted records share a serial number and have different measurements. The primary analysis omits both. Sensitivities retain either one or include both as worksheet rows. We sum all seven JHFT times only when all seven tasks have numeric values at each visit. For NHPT we require both numeric trials at each visit and average the two times. Cached totals can reflect a different task set, available trials or error cells. The results also give totals using the six non-writing tasks, each record's common numeric tasks, and the original cached totals. Missing cells, text codes and Excel error values are retained as missing. No completion time is imputed.

The common 21 records had positive or negative changes on both tests with no exact ties. The 95% interval on the proportion is Clopper–Pearson. The rank-correlation interval uses 4,999 paired participant resamples, recomputing average ranks in each draw. Direction uses unrounded times and any nonzero difference. Neither interval adjusts for selection into the complete, highlighted data. A clinically important change threshold and repeatability under no intervention were unavailable. These directional counts are not clinical responder classifications.

## Relevance and limits

HLTH-20772 asks for individual prediction of measured motor change under a named intervention. This check calibrates a concrete choice of target in such a model. Individual improvement in timed dexterity depends on which measured task is chosen, even when both group averages improve. The observations concern immediate change in a single treated cohort. Task specificity, measurement noise, regression to the mean and practice can all contribute. No untreated comparison, individualized CST or lesion measurements, coded clinical AHA scores or longitudinal clinical-test follow-ups were available in these two worksheet tabs. The analysis cannot attribute a change to HABIT, distinguish mechanisms, or establish an individual's response to an alternative therapy. [Parent card](https://unsolvedscience.org/problems/#HLTH-20772) · [Previous synthetic audit](https://github.com/Okidoki9903/unsolved-science/pull/2482)

The primary paper, its S1 data, related studies and project feeds were searched for the specific paired direction and scoring question. PR #2482, duplicated in #3526, audited a synthetic therapy model. The earlier ActiGraph/AHA check examined a single clinical visit in a different cohort. The project’s offline and online prior-art runs had no strong hits. Several online services returned HTTP errors. [Audit batch](https://github.com/Okidoki9903/unsolved-science/pull/3526) · [Separate ActiGraph check](https://github.com/RickyDash/unsolved-science/tree/research/hlth-20772-actigraph-aha)

## Reproduce

Use Python 3.12 with curl. From this directory run

```sh
python -m pip install -r requirements.txt
python audit.py /tmp/habit-measures.xlsx --fetch --out /tmp/habit-scores.json
python crosscheck.py /tmp/habit-measures.xlsx /tmp/habit-scores.json
cmp result.json /tmp/habit-scores.json
```

The input SHA-256 and package versions are pinned. The cross-check independently decodes Excel styles, strings and cached numbers from the raw OOXML, groups records by identifier policy, and checks paired changes, both percentage denominators and rank correlations. Only aggregate outputs are included. Source data are provided by the original authors under CC BY 4.0. [Data](https://doi.org/10.1371/journal.pone.0313018.s001)
