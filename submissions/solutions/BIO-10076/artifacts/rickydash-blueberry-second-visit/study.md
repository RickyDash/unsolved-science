# Can one honeybee visit predict blueberry fruit set after two visits?

Kendall and colleagues tracked flower visits and fruit set on Australian blueberry farms in 2017 and 2018. We used 751 unvisited flowers and 168 flowers with one honeybee visit to predict fruit set on 127 *different* flowers that received exactly two honeybee visits. Eighty-one of those 127 flowers set fruit. A forecast allowing the second visit to add to the first had a cultivar-balanced Brier score of **0.1990**, compared with **0.2256** for carrying the one-visit rate forward. Lower scores indicate better probability forecasts. Leaving out the block-year represented by a single two-visit flower reduced the advantage from **0.0266 to 0.0024**. [Field study](https://doi.org/10.1111/1365-2664.13751) · [Data and original analyses](https://doi.org/10.5061/dryad.tmpg4f4wj)

## What was tested

The published study compared blueberry types, visitor identities, pollination treatments and fruit set across the full range of visit counts. Its original R script calculates fitted predictions at two visits using that full range. Here, two-visit outcomes enter only at scoring. Each cultivar, block and year supplies its own zero- and one-visit calibration. This answers a narrow part of BIO-10076 about how forecast performance varies across the sampled scales. [Open problem](https://unsolvedscience.org/problems/#BIO-10076) · [Protocol pinned before scoring](https://github.com/RickyDash/unsolved-science/blob/30f04ef30ad6802684b598101d77c8a277ce9f2f/research-handoff/checks/blueberry-second-visit-plan.md)

Let p0 and p1 be the control and single-visit fruit-set rates. One forecast assigns p1 to a two-visit flower. The other estimates the share of flowers still without set that a visit could bring to fruit set. That share is q = max(0, (p1 − p0)/(1 − p0)). It gives a two-visit forecast of p1 + (1 − p1)q. When p0 equals one, q is set to zero. The assumption that opportunities repeat at this rate is testable by its forecasts. Which flowers a particular visit rescued is unobserved.

The primary analysis required agreement between the visit count, each recorded visitor position, and the unpollinated (UP) or honeybee (HB) composition label. It used unique flower keys and observed binary fruit set. Two block-years lacked matched UP controls and were excluded. Five field blocks remained. Within a block-year, the Brier score is the average squared difference between forecast and binary outcome. The primary mean gives equal weight first to block-years within a cultivar and then to the three cultivars.

## Block-year results

Each count is fruiting flowers over total flowers. The forecast column gives the repeated-opportunity probability. Gain is the one-visit persistence Brier score minus the repeated-opportunity Brier score.

| Cultivar | Block and year | Zero visits | One visit | Two visits | Forecast | Brier gain |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Blue Rose | Jilly 2018 | 30/160 | 58/72 | 62/67 | 0.953 | +0.0136 |
| Powder Blue | B81 2017 | 8/90 | 2/30 | 3/19 | 0.067 | 0.0000 |
| Powder Blue | B81 2018 | 3/80 | 1/4 | 5/8 | 0.416 | +0.0968 |
| Powder Blue | S3R 2017 | 0/16 | 3/30 | 1/17 | 0.190 | −0.0155 |
| Powder Blue | S3R 2018 | 31/90 | 2/2 | 1/2 | 1.000 | 0.0000 |
| Snowchaser | GR12 2017 | 27/71 | 6/15 | 5/8 | 0.419 | +0.0082 |
| Snowchaser | S1S 2017 | 13/180 | 9/10 | 3/5 | 0.989 | −0.0615 |
| Snowchaser | S1S 2018 | 8/64 | 2/5 | 1/1 | 0.589 | +0.1907 |

The gain averaged 0.0136 for Blue Rose, 0.0203 for Powder Blue and 0.0458 for Snowchaser. Mean absolute error of the predicted block-year fruit-set proportions fell from 24.89 to 19.89 percentage points. The repeated-opportunity forecast improved four block-years, tied in two and performed worse in two. Weighting each test flower equally gave a smaller gain of 0.0108. Blue Rose supplied 67 of the 127 test flowers from a single block-year. Snowchaser supplied 14 test flowers across three block-years.

## Uncertainty and sensitivity

Adding half a success and half a failure to each calibration group reduced the balanced gain to 0.0163. Following the logged honeybee sequence even for four conflicting HB/other composition labels gave 0.0266. Separately including identifiable zero-visit flowers recorded with an NA composition label added one block-year and gave 0.0243. One such zero-visit row had no flower tag and remained excluded. Each sensitivity changes only its stated rule.

Dropping each of the 166 sampled block/plant labels in turn gave gains from 0.0185 to 0.0333 for 165 deletions that retained all eight comparisons. The remaining deletion removed the only two-visit flower in Snowchaser S1S 2018. We therefore added an exploratory omission of *every* block-year in turn. Among the seven omissions retaining all three cultivars, gains ranged from 0.0024 to 0.0445. Dropping the only Blue Rose block-year prevented a three-cultivar estimate. These ranges describe influence on this archive. The small number of blocks and uneven flower counts limit inference about other farms.

The original observers watched all tagged flowers in an inflorescence until a flower reached a visit target, then rebagged them. The number of visits an individual flower received can therefore reflect accessibility or attractiveness, local conditions and observation time. A returning honeybee could supply both visits. The control and visited flowers can differ by bush and flowering date within a block-year. The outcome records fruit set, with no measure here of pollen compatibility, individual fertilization, fruit weight or grower yield. The data establish forecast errors on these measured flowers. The cultivar and site contrasts cannot isolate a mating-system mechanism or the causal effect of adding a visit.

## Reproduction

The compressed input preserves the authors' CSV bytes. File hashes, versions and attribution are in `sources.json`. A second download and a separate NumPy reader, SQLite selection and flower-level scoring recovered every block-year score, sensitivity and deletion. The primary calculation uses exact rational arithmetic. From this artifact directory, run the following commands.

```sh
python -m pip install -r requirements.txt
python analyze.py input/fruit_set_multiple_visits_experiments_JAPPL-2020-00197.csv.gz /tmp/blueberry-scores
python independent.py input/fruit_set_multiple_visits_experiments_JAPPL-2020-00197.csv.gz /tmp/blueberry-scores /tmp/blueberry-scores/independent.json
diff -r results /tmp/blueberry-scores
python -B check_prospective.py
```

## Separate new-farm test

The prospective prediction is a reduction of **at least 0.010 Brier units** in a new trial using the same three named cultivars, with at least two independent farms per cultivar. Register blocks and bushes before treatment. Randomly assign at least two newly opened flowers per visit target on each of at least twelve bushes per block. Observe and verify the assigned visit counts and assess all assigned flowers at local commercial maturity. Keep the two-visit outcomes concealed until the block forecasts are fixed. A complete trial with a gain below 0.010 falsifies the quantitative prediction. A trial with incomplete assignments or outcomes is inconclusive. The threshold was fixed before the historical scores were calculated. The new field test is pending.

The preregistered roster CSV uses `cultivar,farm,block,plant,flower,assigned_visits`. The assessment CSV uses the same first five fields followed by `observed_visits,visitor_sequence,fruit_set`. Use an empty sequence for zero, H for one honeybee visit, and HH for two. Record a binary outcome even when no fruit develops. Preserve every registered identity in both files and use stable farm and block IDs. The command `python prospective.py roster.csv assessments.csv` scores the complete trial. The field team documents random assignment, visit behavior, assessment timing and masking in its registered protocol.
