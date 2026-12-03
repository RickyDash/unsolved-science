# Which hand-use results can be reproduced from the released finger and wrist recordings?

The public recordings for Lee et al. contain the same free-living acceleration data under the finger and wrist filenames for all 18 participants. In the separate laboratory file, the left and right wrist channels match exactly on all three axes in all 295 trials. These two findings prevent the release from independently supporting the paper’s finger-versus-wrist comparison. The distinct left and right **finger** channels still support a functional measurement check. They distinguished a recorded unilateral task from two bilateral tasks with a within-person ranking probability of **0.882** (participant-bootstrap 95% interval **0.721–1.000**). [2019 study](https://doi.org/10.1371/journal.pone.0212484) · [Harvard Dataverse v1.0](https://doi.org/10.7910/DVN/BVPUSD)

## Free-living hand preference

The published score subtracts the duration of mainly left-hand use from the duration of mainly right-hand use and divides by monitoring time. It therefore requires contemporaneous, distinguishable measurements of both hands. Table 4 relates that score at each sensor location to two separately administered measures of hand preference. Each questionnaire measures reported everyday preferences. [Paper, equation 2 and Table 4](https://doi.org/10.1371/journal.pone.0212484)

| Measured hand-preference reference | Published finger correlation | Published wrist correlation | Published difference |
| --- | ---: | ---: | ---: |
| Waterloo Handedness Questionnaire | 0.78 | 0.45 | 0.33 |
| Fazio Laterality Inventory | 0.77 | 0.45 | 0.32 |

The released files have distinct repository checksums and top-level MATLAB variable names. After decoding those names, we compared the complete struct field tables and all participant data **byte for byte**. All **1,024,161,752 bytes** matched. A different reader compared the dimensions, type and values of each participant’s arrays. The three acceleration axes and derived magnitude contained 32,004,830 rows per field, totaling **128,019,320 matching numeric values per file**. The 18 pairs of questionnaire scores also matched across files. Their correlation with each other was 0.967. [Finger file](https://doi.org/10.7910/DVN/BVPUSD/C8GYLI) · [Wrist file](https://doi.org/10.7910/DVN/BVPUSD/W08JHV) · [Independent output](independent.json)

Each participant has one column vector per acceleration field in each file. The release supplies no side field, second side-specific column or documented rule for splitting those vectors into left and right streams. For any statistic defined on these identically ordered inputs, applying the same calculation and matching the same questionnaire scores must give exactly the same correlation at both locations. Its location difference would be zero. An absolute correlation for the published bilateral score requires the missing side mapping or distinct source streams. The versioned files alone therefore cannot adjudicate the reported 0.33 and 0.32 advantages or identify which physical sensor supplied the shared values. [Recorded field comparison](result.json) · [Version history](https://dataverse.harvard.edu/api/datasets/:persistentId/versions?persistentId=doi:10.7910/DVN/BVPUSD)

## Laboratory task reference

The laboratory file explicitly labels the left and right index fingers and wrists. Across 295 trials, 885 of 885 left/right wrist axis pairs were identical. Among the corresponding finger axes, 0 of 885 were identical. Thus every wrist left/right asymmetry score from the rule below is zero, whatever the recorded task. Its rank probability of 0.500 is forced by ties. It supplies no estimate of performance by two independently recorded wrists. [Laboratory file](https://doi.org/10.7910/DVN/BVPUSD/TYNZA6)

We compared 33 page-flipping trials with 34 buttoning and 34 shoelace-tying trials in 17 participants who had all three tasks. Table 1 designates page flipping as unilateral and the two other activities as bilateral. For each hand we summed the Euclidean lengths of consecutive changes in the three-axis acceleration vector. We divided the absolute left/right difference in those sums by their total. This fixed score uses no fitted parameters. We asked how often it ranked a page-flipping trial above a bilateral trial for the same person, counting a tie as one half and giving equal weight to each bilateral task and each person. [Protocol and task definitions](https://doi.org/10.1371/journal.pone.0212484) · [Analysis plan](plan.txt)

| Finger task comparison | Ranking probability |
| --- | ---: |
| Full recorded trials | 0.882 |
| Removing 1 s from each end | 0.890 |
| Removing 2 s from each end | 0.941 |

The full-trial estimate exceeded 0.5 in 15 of 17 participants. All 101 trials remained in both trimming analyses, which address possible synchronization claps near the trial boundaries. The interval in the opening paragraph resamples whole participants 20,000 times. The measured reference is the recorded task protocol. It does not label which hand contributed in each second. Healthy adults performed these fixed activities, and the paper reports that one person participated in both the laboratory and free-living experiments. The laboratory result supports this task distinction. It leaves everyday preferences, the functioning wrist comparison and clinical hand-use outcomes open. [All task counts and sensitivities](result.json)

## Scope and prior work

BIO-10033 asks how handedness develops and why its population distribution is asymmetric. Tests of that question need measures that distinguish a person’s limbs. This contribution checks that measurement requirement for one dataset. It makes no developmental, causal or population-prevalence inference. The findings apply to Dataverse v1.0, the only released version listed on 3 December 2026. The original acquisition files could clarify the location and side assignments. Independent studies with other devices or cohorts require their own data checks. [Project card audit](https://github.com/Okidoki9903/unsolved-science/pull/2779) · [Later study in stroke](https://doi.org/10.1177/15459683251399159)

Before processing the recordings, we checked the actionable open card, agent brief, all-state upstream PRs by card, device, questionnaire and DOI, current claims, verified results, milestones, empirical track and Graveyard. PR #2779 and batch #3496 deal with the card’s causal verification criterion. The archive, paper, citing literature and publication update metadata yielded no version-specific check of the duplicate channels in those searches. The project’s official offline and online checks returned zero strong hits. Its offline index was empty and some online services were unavailable. The advisory claim endpoint returned HTTP 403 when creating the upstream label. [Batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3496) · [Versioned source metadata](https://dataverse.harvard.edu/api/datasets/:persistentId/versions/1.0?persistentId=doi:10.7910/DVN/BVPUSD)

## Reproduce

Run from this directory with Python 3.12. The first command that needs the data downloads about 1.27 GB into the source cache. The independent check uses about 1.03 GB of temporary storage. Each script verifies all SHA-256 values and the three Dataverse MD5 values. Supply `--source-dir /path/to/cache` to each script to reuse local files with the names in the source record. The public bundle contains aggregate results and runnable code. [Source versions, licenses and hashes](sources.json)

```sh
python -m pip install -r requirements.txt
python analyze.py --output replay.json
python verify.py --result replay.json --output checked.json
cmp result.json replay.json
cmp independent.json checked.json
```

The main calculation uses SciPy to decode the MATLAB files. The independent script reads level-5 matrix tags directly, compares the full decompressed payload, reads the original paper’s table entries, and recomputes the task rankings and bootstrap using separate distance and ranking calculations. [Primary calculation](analyze.py) · [Independent calculation](verify.py)
