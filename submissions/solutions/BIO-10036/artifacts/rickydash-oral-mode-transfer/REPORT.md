# Does an oral thermometer correction transfer between clinic conditions?

An oral thermometer's fast reading averaged **0.027°C below** its three-minute monitor reading in 544 people tested in cooler rooms. In a separate 476 people tested in warmer rooms, it averaged **0.074°C below**. Applying the correction learned in the cooler group left the warmer group's mean **0.047°C below its measured reference** (95% interval −0.078 to −0.016°C, resampling collection days). When training and evaluation were also confined to different days, the residual was −0.036°C (−0.078 to +0.005°C). All comparisons are within one modern clinical study. [Versioned data](https://doi.org/10.13026/3bhc-9065) · [Measurement protocol](https://doi.org/10.1117/1.JBO.25.9.097002)

## What the thermometer measured

The FDA and University of Maryland team used a Welch Allyn SureTemp Plus 690 in a sublingual pocket. They read fast mode after several seconds and monitor mode after three minutes. They repeated the procedure and released each person's average in each mode. The researchers checked monitor-mode accuracy against a traceable contact thermometer in a water bath and used monitor mode as the oral reference for their thermography publications. Both mode and time under the tongue changed together. The archive provides only the two mode averages. [Clinical methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC7486803/) · [Data dictionary](https://physionet.org/files/face-oral-temp-data/1.0.0/_Table2.pdf)

We used the two original ambient groups in the larger, FLIR-eligible sampling frame. Recorded temperatures ranged from 20.2 to 24.0°C in group 1 and 24.1 to 29.1°C in group 2. Every person had both oral readings and a collection-day label. No participant appeared in both groups. The FLIR and ICI names identify which camera's study records passed quality checks. Both oral values came from the clinical thermometer. [Study database](https://physionet.org/content/face-oral-temp-data/1.0.0/) · [Analysis plan and exploratory addition](plan.txt)

## Held-out group average

Let $d$ be fast minus monitor temperature for one person. The training correction adds 0.0273°C, the negative of mean $d$ in group 1, to every fast reading in group 2. The held-out mean error reduces exactly to the difference between the two groups' mean paired offsets. A positive value would mean that corrected fast mode reads higher than monitor mode.

| Measurement in °C | Cooler group, 544 people | Warmer group, 476 people |
| --- | ---: | ---: |
| Monitor mean | 36.9770 | 37.0871 |
| Fast mean | 36.9497 | 37.0129 |
| Paired fast minus monitor mean | −0.0273 | −0.0741 |
| 95% day-bootstrap interval for that offset | −0.0503 to −0.0043 | −0.0989 to −0.0505 |

Using monitor mode in both groups gives a warm-minus-cool difference of **+0.1100°C**. Using monitor mode for the cooler group and fast mode for the warmer group gives **+0.0359°C**. Correcting the warmer group's fast readings gives **+0.0632°C**. These are three ways to compare the same sets of people. Differences in their health, recruitment or time of measurement may contribute to the original group contrast. [Computed estimates](result.json)

The correction changed mean absolute individual error from 0.1700 to 0.1646°C, a reduction of 0.0054°C (95% day-bootstrap interval 0.0007 to 0.0104). At a fixed inclusive threshold of 38.0°C, 30 warmer-group participants met the monitor criterion. Fast mode classified 21 of those 30 above or at the threshold and also classified one of the 446 others above or at it. The mean correction changed none of the 476 threshold classifications. These are agreements with this thermometer's monitor reading. [Threshold counts](result.json)

## Collection days and case mix

We resampled 154 recorded collection days with replacement 20,000 times, keeping all people and both ambient groups on a sampled day together. Each draw refitted the cooler-group correction. There were 119 cooler-group days, 88 warmer-group days and 53 days contributing to both. All draws included both groups. The participant bootstrap within each group gave a residual interval of −0.0767 to −0.0173°C. Dropping one day at a time gave estimates from −0.0513 to −0.0420°C.

| Restriction | People, cooler / warmer | Mean residual in °C (95% interval) |
| --- | ---: | ---: |
| All published groups | 544 / 476 | −0.0468 (−0.0782 to −0.0157) |
| Training on 66 cooler-only days and testing on 35 warmer-only days | 358 / 228 | −0.0356 (−0.0780 to +0.0054) |
| Both groups observed on the same 53 days, each day weighted equally | 186 / 248 | −0.0676 (−0.1188 to −0.0167) |

The disjoint-day interval includes zero. The shared-day calculation compares the two groups within each day before averaging. It weights the dates equally, so its target differs from the participant-weighted primary result. Room temperature was observed under routine clinic conditions. The design cannot distinguish an effect of ambient temperature from differences among the people tested.

An exploratory fit allowed the correction to vary with the fast reading. Fitted to group 1, the slope of monitor on fast temperature was 1.197 (95% day interval 1.130 to 1.263). In group 2 the mean prediction error was −0.0344°C (−0.0666 to −0.0017), and mean absolute error was 0.1626°C. This additional model was chosen after observing the group means. [Analysis and exploratory fit](analysis.py)

## Verifying the records

The two camera frames share 1,003 people. Their two oral averages, collection-day label, ambient reading and group assignment matched for every shared code. With the ICI frame alone the residual was −0.0448°C (−0.0764 to −0.0135). In the union of 1,026 unique participants it was −0.0445°C (−0.0757 to −0.0136). These are overlapping checks on sample selection. The UCI distribution contained the same two oral values for each of the 1,020 FLIR records. [FDA archive](https://physionet.org/content/face-oral-temp-data/1.0.0/) · [UCI distribution](https://archive.ics.uci.edu/dataset/925/infrared+thermography+temperature+dataset)

The original study recruited 1,115 people and excluded six incomplete records and 56 people with only one oral reading or repeat readings differing by more than 0.5°C. Image-quality exclusions further determined which camera files were released. Results therefore describe a selected university-clinic sample with relatively repeatable monitor readings. The confidence intervals cover sampling variability under their stated resampling rules. They do not cover systematic reference error, excluded participants, repeat visits or different thermometer models. [Full clinical study](https://doi.org/10.3390/s22010215)

## Relevance to BIO-10036 and prior work

Protsiv and colleagues reported an adjusted decrease of about 0.03°C per birth decade across three US cohorts and examined within-cohort trends to address changes in instruments. An earlier Unsolved Science analysis compared repeated visits in a modern Bolivian cohort, holding the clinician and thermometry method fixed. Here, paired same-person measurements isolate the observed fast-versus-three-minute protocol difference in one modern sample. A one-number correction learned in one recruitment group left a residual in another. This places a measured scale on a possible protocol effect in comparisons of population means. It does not estimate the US historical trend, connect this device to nineteenth-century instruments, or establish any cause of secular cooling. [Protsiv et al.](https://doi.org/10.7554/eLife.49555) · [Previous matched-visit check](https://github.com/Okidoki9903/unsolved-science/pull/3874)

The originating thermography publications used the monitor-mode reference. An Encore audit reproduced many thermography outcomes and noted that a fast-mode definition changed a total elevated-temperature count. The added calculation here holds out a different ambient group, refits the correction by recorded collection day, and checks the offset and both directions of threshold disagreement for the same participants. [Zhou et al.](https://doi.org/10.1117/1.JBO.25.9.097002) · [Wang et al.](https://doi.org/10.3390/s22010215) · [Encore audit](https://encorescience.org/papers/wang-2021/)

On 2 December 2026 the project listed BIO-10036 as open. The all-state card search found the scope and taxonomy audit and the matched-visit analysis. Searches for the data DOI, repository and variable names, and the specific thermometer found no corresponding PR. The site's verified results, Graveyard, milestones and empirical track had no matching entry. Before calculation, both project prior-art checks reported zero strong matches. The offline index had zero entries and three online services returned errors. The advisory claim pointed to the open taxonomy audit. [Card audit](https://github.com/Okidoki9903/unsolved-science/pull/3673) · [Open card](https://unsolvedscience.org/problems/#BIO-10036)

## Reproduce

From this directory with Python 3.12.14, run the commands below. Seven source files have pinned hashes. The six PhysioNet hashes match its published checksum list. The source data are by Quanzeng Wang and colleagues and are released under CC0 1.0. The UCI representation points to the same source license.

```sh
python -m pip install -r requirements.txt
python analysis.py
python verify.py
```

Two source downloads produced byte-identical aggregate output. The verifier imports the tables into SQLite, checks joins and independently applies the correction and linear fit. It verifies every interval by expanding resampled people or days and checks the threshold counts with exact rational arithmetic. [Source hashes](sources.json) · [Independent calculation](verify.py) · [Manifest](repro.json)
