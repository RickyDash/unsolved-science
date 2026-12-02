# How repeatable is the direction and size of a pulse-referenced perceptual threshold?

Among **179 participants** who returned for the heart-rate discrimination task, the correlation between visits was **0.515**, reproducing the published result. The median absolute within-person difference was **6.71 beats per minute (bpm)**. Conventional 95% limits of agreement for the second minus the first threshold were **−24.33 to +20.20 bpm**. **39 of 179** people crossed zero between visits (21.8%, exact 95% interval 16.0%–28.6%). Individual direction therefore proved less stable than a group-level tendency to underestimate pulse rate. [Primary study, Fig. 6](https://doi.org/10.1016/j.biopsycho.2021.108239) · [Archived measurements and analysis](https://github.com/embodied-computation-group/CardioceptionPaper/tree/2dc7db717612259b332fa3ef15e1630bb9f6aa0b)

## What the threshold measures

Legrand and colleagues used a Nonin 3012LP Xpod with an 8000SM fingertip pulse sensor. On a cardiac trial the participant attended to their heart for five seconds. The measured rate determined the reference for a sequence of tones. The participant judged whether the tones were faster or slower than their heart. The fitted threshold is the tone-rate offset, in bpm relative to measured pulse, at which the person is equally likely to give either answer. A negative threshold indicates underestimation and a positive one indicates overestimation. This check uses the authors’ post-hoc Bayesian threshold estimates for the cardiac condition. [Task, methods and physiological recordings](https://pure.au.dk/ws/files/339865609/1-s2.0-S0301051121002325-main.pdf)

The authors assessed test–retest reliability by correlation. Their notebook gives Pearson r = 0.51533 in 179 paired cases. Here, the target is the size and direction of an individual’s visit-to-visit difference. The primary tables provide 206 finite first-visit cardiac estimates and 191 second-visit estimates. Joining by participant and modality gives 179 complete pairs. We used every finite pair, including outlying values. The study reports visits separated by approximately 47 days, with a range of 10–97 days. The task also changed from 80 cardiac trials on the first visit to 60 on the second, including a change to the staircase procedure. [Source tables and original analysis](https://github.com/embodied-computation-group/CardioceptionPaper/blob/2dc7db717612259b332fa3ef15e1630bb9f6aa0b/code/5-Correlations.ipynb)

## Absolute agreement in bpm

| Within-person quantity | Result |
| --- | ---: |
| Mean difference, visit 2 minus visit 1 | −2.06 bpm |
| Standard deviation of the difference | 11.36 bpm |
| Median absolute difference | 6.71 bpm |
| Lower limit of agreement, mean − 1.96 SD | −24.33 bpm (95% bootstrap interval −28.47 to −20.48) |
| Upper limit of agreement, mean + 1.96 SD | +20.20 bpm (95% bootstrap interval +17.12 to +23.08) |
| Empirical 2.5th and 97.5th percentiles of the differences | −25.36 to +17.98 bpm |

The conventional limits describe the spread of paired differences under an approximately normal difference distribution. The empirical percentiles give a distribution-free descriptive comparison. The bootstrap intervals estimate uncertainty in the two limit locations. They resample whole participants with both of their visits, using 9,999 draws. The observations combine possible changes in perception, protocol differences and estimation noise. Separating these sources of variation requires additional repeated measurements.

## Can the first visit predict underestimation or overestimation?

| First-visit threshold | Second visit below measured pulse | Second visit above measured pulse |
| --- | ---: | ---: |
| Below measured pulse | 118 | 13 |
| Above measured pulse | 26 | 22 |

All 179 paired thresholds were nonzero. Among the 48 people who first overestimated their pulse, **22** overestimated it again. Among the 131 who first underestimated it, **118** did so again. Carrying each person’s own sign forward classified **140/179 (78.2%)** second visits correctly. A rule that used only the majority sign from the other participants’ first visits classified **144/179 (80.4%)** correctly. At visit one, 150 of the 206 participants had negative estimates, so the majority rule predicted underestimation for every held-out person. The personal rule’s accuracy difference was **−2.23 percentage points** (paired bootstrap 95% interval **−10.06 to +5.59**). Only the personal rule was right on 22 people, and only the majority rule was right on 26 (exact two-sided McNemar p = 0.6655).

The two rules answer different practical needs. The personal rule identified **22 of the 35** people who overestimated at visit two, giving information about the minority direction. The majority rule identified zero of those 35. Overall accuracy gives equal weight to every person, so the more common direction contributes more to that comparison. The data support moderate ordering of individuals across visits, with substantial variation in the bpm value and considerable uncertainty about personal direction near zero.

## Scope and prior work

BIO-10054 asks about the relationship between subjective experience and the physical world. These estimates concern perceived heart rate relative to an optically measured pulse in one cohort. The first-visit classification rules used no second-visit answers. The sign analysis classifies published point estimates and does not propagate each person’s posterior uncertainty across zero. Re-fitting the psychophysical model, independently validating the pulse sensor, and assessing performance in a different cohort remain separate questions. The available returnees may differ from other participants. The analysis cannot assign a clinically meaningful change threshold to an individual. [Problem card](https://unsolvedscience.org/problems/#BIO-10054) · [Primary study](https://doi.org/10.1016/j.biopsycho.2021.108239)

The project’s offline and online prior-art checks returned zero strong hits. The offline index was empty and several online APIs returned errors. The manual check covered upstream PRs, active claims, verified and empirical results, milestones, the Graveyard, the original article and notebooks, and related cardiac-belief modelling. PRs #3149 and #3496 contain the same formal counterexample about sensory cue fusion. The heart-rate paper and subsequent computational work already evaluate test–retest correlations. The contribution here is absolute agreement in bpm and the held-out sign comparison with a first-visit majority rule. [Batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3496) · [Related cardiac-belief models](https://doi.org/10.64898/2026.09.04.749527)

## Reproduce

Use Python 3.12 and curl from this directory.

```sh
python -m pip install -r requirements.txt
python agreement.py /tmp/hrd-sources --fetch --out /tmp/hrd-result.json
cmp result.json /tmp/hrd-result.json
python crosscheck.py /tmp/hrd-git-blobs /tmp/hrd-result.json --fetch
```

The primary script checks the two source-table SHA-256 digests and reproduces the paired results. The second script retrieves the Git blobs independently, uses an SQL join, reproduces the published notebook’s n and r, and verifies matched scores for 177 of the 179 pairs in a second table assembled by the authors. It independently recomputes the agreement limits, direction counts, exact tests and bootstrap bounds to within 10⁻⁸. Both calculations use the same cohort. Published results contain aggregate values. [Pinned source repository](https://github.com/embodied-computation-group/CardioceptionPaper/tree/2dc7db717612259b332fa3ef15e1630bb9f6aa0b)
