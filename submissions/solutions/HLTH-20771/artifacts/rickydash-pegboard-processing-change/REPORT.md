# Does change in pegboard dexterity track change in oral processing speed?

In a randomized pilot trial of 20 people with progressive multiple sclerosis, the original association between Purdue Pegboard assembly and oral processing speed reproduced. Among the ten people assigned bilateral exercise, the correlation between their intervention-period scores was **0.697**. The correlation between their individual changes from baseline was **0.012**. Across both trial arms, adding a person's pegboard change to their arm's expected change increased held-out error for the oral score from **1.105 to 1.260 points**. The estimated gain was −0.155 points (95% participant-bootstrap interval −0.658 to +0.177). [Trial report](https://doi.org/10.3390/brainsci16020191) · [Versioned data](https://doi.org/10.6084/m9.figshare.26953714.v1)

## Two measures at six visits

Ten participants were assigned to a bilateral upper-limb exercise program three times a week and ten to active control exercise once a week. Both arms completed three weekly baseline assessments and assessments at intervention weeks 4, 8 and 12. The study used six alternate forms of a two-minute oral Symbol Digit Modalities Test (SDMT). Participants spoke the number associated with each symbol. The score was the number completed less errors. All 120 separate mistake fields in the released table were zero. The motor measure was the observed score on the assembly subtest of the Purdue Pegboard. The authors singled out this subtest in their analysis of the relation between cognition and dexterity. [Registration NCT06436131](https://clinicaltrials.gov/study/NCT06436131) · [Journal Tables S1 and S7](https://pmc-oa-opendata.s3.amazonaws.com/PMC12938636.1/brainsci-16-00191-s001.zip)

For each person and each measure we averaged the three assessments within each phase before taking their difference. The arm and participant number linked the two workbooks. An independent PDF extraction agreed with the workbooks on all 120 assembly scores, all 120 oral scores and all 120 mistake counts. The two sources describe the same 20 people. [Source hashes](sources.json) · [Pre-analysis plan](plan.txt)

| Trial arm | Mean oral score, baseline → intervention | Mean assembly score, baseline → intervention | Correlation of intervention averages | Correlation of individual changes |
| --- | ---: | ---: | ---: | ---: |
| Bilateral exercise, 10 people | 55.10 → 61.37 | 17.63 → 22.23 | 0.697 | 0.012 |
| Active control, 10 people | 55.03 → 57.23 | 14.77 → 15.10 | 0.181 | −0.165 |

The bilateral exercise arm's unadjusted two-sided Pearson test for intervention averages gives **p = 0.02498**. The paper reports r = 0.7 and p = 0.02 and describes the association as significant. The same results section specifies a five-test Bonferroni cutoff of 0.01. The reproduced p-value exceeds that cutoff. The observed arm mean improvements and the question of which individuals improved together are distinct results. [Trial Tables 3 and 4](https://doi.org/10.3390/brainsci16020191) · [Aggregate calculations](result.json)

## Held-out comparisons

For each held-out participant the reference prediction was the mean oral change of the other people in their arm. A second model added their pegboard change, using a common regression slope estimated after centering both measures within each training arm. Both models excluded the held-out person from fitting. This adjustment gives each arm its own expected oral change and tests what the pegboard adds within the trial arms.

The error comparison reduces to a paired calculation. If $e$ is a person's observed oral change minus the arm-only prediction and $c$ is the increment to that prediction from assembly, the squared-error gain is $e^2-(e-c)^2=2ec-c^2$. Averaging across people gives the squared-error gain. Dividing by the sum of the two RMSEs gives the reported gain in oral-test points.

| Measured oral outcome | Arm-only RMSE | RMSE with assembly | Reduction in RMSE, 95% interval |
| --- | ---: | ---: | ---: |
| Change between the two three-visit phase means | 1.105 | 1.260 | −0.155 (−0.658 to +0.177) |
| Week 8 to week 12 change | 1.227 | 1.343 | −0.116 (−0.545 to +0.196) |

All errors are in study SDMT points. The first row tests concurrent tracking. The second uses assembly measured through week 8 and the previous oral score to predict the final oral score. In the primary comparison, mean absolute error rose from 0.919 to 1.012. Deleting each participant in turn and refitting all the remaining folds gave RMSE gains from −0.216 to −0.017 points. Both bootstrap intervals include a small improvement as well as a loss in accuracy. [Analysis](analysis.py) · [Aggregate results](result.json)

To estimate uncertainty we drew ten participant identities with replacement within each arm 10,000 times. Every copy of a held-out identity was removed from its training fold. All draws supported both fitted models. The intervals are percentiles of the resulting refitted gains. With ten participants per arm, the size of an association remains imprecise, and leave-one-person-out validation evaluates new people only within the sampled trial setting.

## Relevance to HLTH-20771

For a longitudinal disability model, using one functional measure as a proxy for another requires evidence about change within people. This study measures gains during an exercise trial in people with progressive MS. It provides a check on that proxy assumption. The clinical reference is the recorded oral test. The card's OPERA source defined confirmed disability accumulation using EDSS, timed walking or the **nine-hole** peg test, with relapse timing and 3- or 6-month confirmation. The Purdue assembly task is a different procedure. The exercise workbooks contain no adjudicated PIRA or RAW outcomes, so the present gain cannot estimate disease progression, a mechanism or a treatment effect. A separate five-person relapsing-remitting MS archive records the oral test with other clinical arm measures. Testing this assembly model in an independent cohort requires both of the same measurements. [Card source](https://doi.org/10.1001/jamaneurol.2020.1568) · [Cognitive progression study](https://doi.org/10.1177/13524585241256540) · [Related archive](https://doi.org/10.6084/m9.figshare.26527351.v1)

On 2 December 2026 the project listed HLTH-20771 as open with a substantive statement. The previous upstream audit concerns label leakage in a synthetic disability model. The fork's earlier video study compares buttoning with a clinical nine-hole peg test. All-state PR searches for the data identifier, paper identifier, author, test name and subtest returned no matching analysis. The verified results, Graveyard, milestones and empirical track had no matching entry. Both project prior-art checks returned zero strong matches before fitting. The offline index was empty, and four online services returned errors. No advisory lease was listed. GitHub returned HTTP 403 during advisory label creation. [Earlier upstream audit](https://github.com/Okidoki9903/unsolved-science/pull/2481) · [Open card](https://unsolvedscience.org/problems/#HLTH-20771)

## Reproduce

Use Python 3.12.14 and run from this directory. The two scored workbooks and the journal supplement are pinned by SHA-256 and licensed under CC BY 4.0. The scripts publish aggregates and keep the downloaded records in the optional local cache.

```sh
python -m pip install -r requirements.txt
python analysis.py --cache .data
python verify.py --cache .data
```

Two fresh workbook downloads produced byte-identical aggregate output. The verifier independently reads the source cell XML and the printed tables. It checks literal least-squares fits, derives the two correlation p-values in each arm from the ten-person null distribution, and recomputes the bootstrap intervals by deleting repeated identities from resampled design matrices. [Independent verifier](verify.py) · [Journal table reader](journal.py) · [Reproducibility manifest](repro.json)
