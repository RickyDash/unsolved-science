# Does the choice of shoulder coordinates change chair-rise timing in Parkinson’s disease?

Correcting the shoulder columns in the public REMAP camera example changed the measured duration of **127 of 195** paired chair rises from 12 people with Parkinson’s disease. Against a clinician’s independently timed final attempt, the average absolute error was **0.667 s** with the literal columns and **0.661 s** with the columns named in the file. The reduction was **0.006 s** (95% participant-bootstrap interval **−0.054 to +0.060 s**). The coordinate choice mattered for particular rises, but this sample leaves the change in average accuracy uncertain. [Open archive](https://doi.org/10.5523/bris.21h9f9e30v9cl2fapjggz4q1x7) · [Data descriptor](https://doi.org/10.1038/s41597-023-02663-5)

## What the example reads

The released CSV header starts with frame number and elapsed seconds. Next come horizontal and vertical coordinates for each of 25 OpenPose joints. In zero-based indexing, vertical coordinate $y_j$ is in column $2j+3$. The example requests joints 2, 1 and 5 and chooses the first one with the fewest missing values. Its public CSV loop instead reads `data[:, head_joint * 2 + 1]`. On the released header this gives the following candidates. [Archived example](https://data.bris.ac.uk/datasets/21h9f9e30v9cl2fapjggz4q1x7/SitToStand/Code/use_case_STS_code/sts_analysis.py) · [Data dictionary](https://data.bris.ac.uk/datasets/21h9f9e30v9cl2fapjggz4q1x7/readme.txt) · [OpenPose body keypoints](https://github.com/CMU-Perceptual-Computing-Lab/openpose/blob/master/doc/02_output.md)

| Requested joint | Literal column and signal | Header-defined column and signal |
| --- | --- | --- |
| 2, right shoulder | 5, neck height | 7, right shoulder height |
| 1, neck | 3, nose height | 5, neck height |
| 5, left shoulder | 11, right wrist height | 13, left shoulder height |

The clinical study reported a correlation of 0.419 between automatic and manual duration **averaged per participant**, and a bias of 0.10 s. Its methods describe averaging eight head and shoulder joints. The archived example defaults to selecting one of three candidates and calls `sphere_utils.speed_of_ascent`. The release omits that helper, including its implementation of the supplied zero-crossing parameter of 0.94. The comparison below holds an explicitly defined timer fixed and changes the coordinates under that timer. The original study’s internal predictions remain unavailable for an exact replay. [Clinical study and Figure 2](https://doi.org/10.1159/000530953) · [Released code directory](https://data.bris.ac.uk/datasets/21h9f9e30v9cl2fapjggz4q1x7/SitToStand/Code/use_case_STS_code/)

## Measured reference and timer

The archive contains 233 chair rises from 12 people with Parkinson’s disease and 170 from 12 controls. Every camera file matched exactly one clinician annotation by episode, participant and diagnosis. The reference was the clinician’s time from the lowest head position of the **final** rising attempt to full upright posture. The full episode can also include preparation and failed attempts. The clinical paper reports 813 manually observed rises and 200 control automatic durations in its main group comparison. The open release has a different denominator and its coordinates were perturbed for privacy. [Scored workbook](https://data.bris.ac.uk/datasets/21h9f9e30v9cl2fapjggz4q1x7/SitToStand/Data/STS_human_labels/SitToStand_human_labels.xls) · [Clinical study](https://doi.org/10.1159/000530953)

We interpolated the selected vertical trace onto a 30 Hz grid, treated zeros as missing, and used the example’s limit of 84.86% missing samples. We applied a 25-sample median filter with repeated edge values and estimated upward speed by a centered 11-sample straight-line fit. We selected the fastest ascent between seconds 2 and 6. The archive specifies a two-second start offset. The estimate is the length of the uninterrupted positive-slope run containing that peak, provided nonpositive slopes were observed on both sides. We also searched the entire clip and used the paper’s eight named joints. No clinician duration was used to tune the timer. [Analysis plan](plan.txt) · [Runnable timer](analysis.py)

For each participant we averaged the absolute errors on rises timed by both coordinate choices. We then averaged the participants equally. In symbols, the improvement for each common episode is $|t_{literal}-t_{manual}|-|t_{named}-t_{manual}|$. Positive values favor the named coordinates. The comparator used the median of the **other** participants’ personal median manual durations within the same diagnosis. Each tested person was held out completely when computing that prediction.

| Cohort and peak search | Common rises | Literal MAE, s | Named MAE, s | Held-out median MAE, s | Reduction from literal to named, s (95% interval) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parkinson’s, seconds 2–6 | 195 | 0.667 | 0.661 | 0.555 | +0.006 (−0.054 to +0.060) |
| Parkinson’s, entire clip | 195 | 0.817 | 0.819 | 0.536 | −0.002 (−0.054 to +0.041) |
| Controls, seconds 2–6 | 157 | 0.607 | 0.595 | 0.346 | +0.012 (−0.020 to +0.050) |
| Controls, entire clip | 155 | 0.802 | 0.781 | 0.336 | +0.021 (−0.019 to +0.067) |

Each row uses the episodes its two timers could score and includes all 12 people in that cohort. For the primary Parkinson’s comparison, the literal map returned 203 estimates and the named map 199 of 233. On their 195 common rises, the chosen anatomical signal differed 186 times. The median absolute difference between the two timings was 0.067 s, and the 90th percentile was 0.567 s. Their participant-balanced mean signed errors were +0.021 and +0.005 s, respectively.

The named-coordinate timer’s estimated MAE reduction against the held-out median was −0.106 s (95% interval −0.252 to +0.055 s). In the three-way sensitivity check, 191 Parkinson’s rises supported all three methods within the aligned window. Their MAEs were 0.652 s for the literal coordinates, 0.644 s for the named neck/shoulders and 0.809 s for the eight-joint average. We calculated intervals by resampling whole participants 20,000 times. The comparison against the held-out median refitted that median within every draw. Leaving out one participant at a time gave primary gains from −0.007 to +0.027 s. [Full aggregate results](result.json)

## Scope and prior work

The camera and clinician observed the same videos in a home-like study setting. These are preselected chair-rise clips, so the errors cover timing after a transition has been located. Performance on all movements in a continuous recording, on the unreleased original coordinates and in an independent cohort remains open. For BIO-10044 the clinical contribution is a measurement prerequisite for studying motor function. These observations provide no estimate of treatment response, disease progression or its neural cause.

On 2 December 2026 the project listed BIO-10044 as open with a substantive statement. Earlier contributions addressed the card’s microbiome scope and unrelated milestones. The REMAP clinical publication studied subject-average associations and medication-state contrasts, and a later study used the coarsened dataset for symptom classification. Searches of all upstream PR states for the dataset identifier, both originating papers, scoring filename, later DOI and chair-rise terminology found no corresponding coordinate-to-duration comparison. The verified, Graveyard, milestone and empirical feeds contained no matching entry. The offline and online prior-art checks reported zero strong matches. The offline index was empty and three online sources returned errors. The advisory claim attempt returned HTTP 403 on label creation. [Scope audit](https://github.com/Okidoki9903/unsolved-science/pull/195) · [Later classification study](https://doi.org/10.31083/JIN47677) · [Open card](https://unsolvedscience.org/problems/#BIO-10044)

## Reproduce

Use Python 3.12.14. The commands fetch the 189 MB open archive once and verify its SHA-256. The open data are credited to Morgan and the REMAP team at the University of Bristol under CC BY 4.0. The scripts read only the chair-rise records and supporting documentation. [Source checksums](sources.json) · [Bristol data record](https://data.bris.ac.uk/data/dataset/21h9f9e30v9cl2fapjggz4q1x7)

```sh
python -m pip install -r requirements.txt
python analysis.py
python verify.py
```

Two downloads produced the same archive digest and byte-identical aggregate results. The independent verifier reads the workbook with Calamine, parses CSV fields separately, calculates rolling medians and slopes directly, and checks all 2,418 episode timings or missing outcomes across three coordinate choices and two search windows. It also checks the participant error calculations and bootstrap intervals. [Independent verifier](verify.py) · [Reproducibility manifest](repro.json)
