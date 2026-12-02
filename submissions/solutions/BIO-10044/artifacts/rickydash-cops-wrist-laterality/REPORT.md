# Can bilateral wrist activity identify the arm with more resting tremor on examination?

In the Cologne COPS cohort, the wrist with more 4–8 Hz activity during reported tremor identified the arm with the higher clinical resting-tremor grade in **14 of 20 people** (70%, exact 95% interval 46–88%). An always-right rule also scored 14 of 20. General movement at 0.1–3 Hz identified the clinically worse side in 7 of 20. The clinical examination and monitoring were separated by a median of 217.5 days. This comparison tests whether side rankings carry across settings and time. [COPS study](https://doi.org/10.1038/s41597-026-06999-6) · [Public data](https://doi.org/10.17605/OSF.IO/5XVWN)

## What the two wrists measured

The reference was the difference between the right and left upper-limb resting-tremor grades on the released UPDRS III examination labeled OFF (items 3b and 3c). Of 66 people, two lacked valid paired grades and 36 had tied grades. Among the remaining 28, eight lacked an eligible awake diary hour with tremor and both watches worn. For each of the 20 eligible people we selected the earliest, middle and latest reported tremor hours before reading accelerometry. Of 60 selected bilateral hours, 57 passed the signal check, with 23 inpatient, 28 outpatient and six mixed-setting hours. Seventeen people contributed three hours and three contributed two. The unit of inference was one person.

| Wrist measure during diary tremor | Correct clinical side | Median amplitude on clinically worse side / other side |
| --- | ---: | ---: |
| 4–8 Hz tremor band | 14/20 (70%, 95% interval 46–88%) | 1.19× (95% interval 1.02–1.27) |
| 0.1–3 Hz general movement | 7/20 (35%, 15–59%) | 0.88× (0.78–1.12) |
| 4–8 Hz divided by 0.1–3 Hz within each wrist | 15/20 (75%, 51–91%) | 1.16× (1.01–1.41) |

The 4–8 Hz band recovered 11/14 right-worse cases and 3/6 left-worse cases. Compared with always choosing right, it gained three correct left classifications and lost three correct right classifications. Compared with general movement, it gained eight correct classifications and lost one, a paired gain of 35 percentage points (participant-bootstrap 95% interval 10 to 60). There were no tied wrist rankings. The middle hour alone gave 14/20. Among participants with explicit medication-OFF and stimulation-OFF codes, 13/18 agreed. Restricting the examination gap to 180 days gave 5/8 (95% interval 24–91%). On the separate ON assessment, 10/20 retained the OFF side ranking and 10/20 had equal grades.

## Did the side difference increase during a reported tremor hour?

Fourteen people had both a tremor hour and a no-tremor hour at the same clock hour, in the same care setting and the same diary movement state. We chose the closest pair in days, using a chronological tie-break. The side ranking agreed with the clinical examination in **10/14 tremor hours and 9/14 no-tremor hours**. Two people switched to agreement and one switched away. The paired accuracy change was 7 percentage points (95% interval −14 to +29). The median change in the worse-to-other-side amplitude ratio was 1.33× (0.80–1.74) for the tremor band and 1.22× (0.83–1.76) for general movement. Both intervals include 1. These data leave the magnitude and direction of a symptom-specific change uncertain.

## Measurement and uncertainty

The source collected 100 Hz triaxial GENEActiv signals at both wrists, hourly symptom diaries and clinical ratings under separate protocols. We used the two frequency bands and fourth-order Butterworth prototype from the authors’ plotting code. We filtered each axis forward and backward within contiguous, finite samples and took the Euclidean magnitude. For each wrist we computed the mean amplitude in complete five-minute windows one minute apart. A bilateral hour needed at least 50 of 56 common windows. We took the median over aligned windows per wrist, formed a log2 side ratio, then took the median over the selected hours per person. Exponentiating the cohort median gives the fold ratios above. Counting each participant once, we computed exact binomial intervals for side agreement and used 10,000 participant bootstrap resamples for medians and paired differences (seed 10044). [Authors’ figure code](https://osf.io/download/6w5rz/?version=1) · [Authors’ filter code](https://osf.io/download/6998315d646ca625b65058d4/?version=1) · [Selection and analysis plan](plan.txt)

The diary identified whether a person experienced tremor during the hour. It supplied neither a side-specific score nor an observer’s label for each movement. Ordinary arm use contributes signal in both bands. The absolute examination gap ranged from 0 to 1,785 days, and treatment and stimulation state could differ. The analysis excludes people with equal clinical scores or without a bilateral reported-tremor hour. Only six included people had a worse left arm. The estimates apply to this selected cohort and these sampled hours. Simultaneous observed tremor, individual severity, medication response and recovery of motor function require other reference measurements.

## Relation to existing work

BIO-10044 includes the question of recovering lost motor function in Parkinson’s disease. This study evaluates one proposed way to measure motor asymmetry. The COPS authors illustrated both activity bands and reported that the study included no technical validation. The public Astrolabe analysis used hourly diary tremor as the target and reported a median within-person AUC of 0.550. Here the reference is an examiner’s side-specific comparison. Earlier fork reports evaluated clinical wrist severity within an examination and transfer between examination cohorts. The contribution here is a separate comparison across examination and everyday monitoring, with a matched within-person diary contrast. [Open problem](https://unsolvedscience.org/problems/#BIO-10044) · [COPS descriptor](https://pmc.ncbi.nlm.nih.gov/articles/PMC13066633/) · [Astrolabe findings at checked revision](https://github.com/MohammadSadeghSalehi/astrolabe/blob/40e97ac431569e6937d8186c3faa24cb1a2b130e/docs/FINDINGS.md) · [Earlier transfer result](https://github.com/RickyDash/unsolved-science/tree/research/bio-10044-tremor-transfer)

The project’s offline and online prior-art checks found zero strong matches both before processing signals and on the final submission. The offline index was empty. OpenAlex and Semantic Scholar rate-limited the online query and the Grokipedia endpoint returned HTTP 404. Searches of all upstream PR states, claims, verified results, the Graveyard, the primary paper and its citing records found no previous COPS comparison against the clinically worse side. The advisory claim request returned HTTP 403. Release confirmed that RickyDash held no lease.

## Reproduction

Run the following commands from this directory with Python 3.12.14. The cache needs approximately 430 MiB. The downloader uses HTTP byte ranges and checks every selected member against its pinned SHA-256. The catalog carries the OSF checksums for all 66 complete ZIPs. Only the 194 clinical or diary CSV files and 172 selected wrist ZIP members were downloaded and hashed locally. [Versioned catalog](catalog.csv) · [Selected-member digests](members.json) · [Source attribution](sources.json)

```sh
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python analysis.py --cache /tmp/cops-laterality-cache --output replay.json
OPENBLAS_NUM_THREADS=1 python verify.py --cache /tmp/cops-laterality-cache --result replay.json
cmp result.json replay.json
```

Two independent downloads gave byte-identical aggregate JSON. A second implementation used SQL for eligibility and matching, a separate timestamp parser and analog filter construction, explicit forward and backward filtering and direct window averages. It reproduced the selections, the 86 bilateral-hour quality counts and the signal-ratio digest at a resolution of one millionth of a log2 unit. It checked every aggregate comparison and interval against the original analysis. Both calculations use the same public subjects and SciPy numerical primitives. Independent clinical replication remains open. [Aggregate results](result.json) · [Independent calculation](verify.py)
