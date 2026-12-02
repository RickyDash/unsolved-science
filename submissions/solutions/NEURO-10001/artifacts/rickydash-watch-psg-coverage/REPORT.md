# Which PSG-scored epochs reach an Apple Watch sleep benchmark?

Across 31 Michigan sleep-lab nights, the released Walch et al. preprocessing and classifier-input readers omitted **308 of 2,429 wake epochs (12.68%)** and **1,015 of 24,344 sleep epochs (4.17%)** that had a polysomnography (PSG) reference score. The pooled difference was **8.51 percentage points** (paired night-bootstrap 95% interval 2.29–15.47). Wake had a higher loss fraction on 28/31 nights. Every feature combination in the released pipeline, including motion alone, uses the same jointly available epochs. [Original study](https://doi.org/10.1093/sleep/zsz180) · [PhysioNet release 1.0.0](https://doi.org/10.13026/hmhs-py35) · [Authors' epoch selection](https://github.com/ojwalch/sleep_classifiers/blob/375f50e8fc378dc5b32ca67489c7125625da3566/source/preprocessing/raw_data_processor.py)

## Accounting for the difference

The archive contains 27,211 30-second PSG epochs, including 438 explicitly unscored. Wake is PSG code 0 and sleep comprises scored stages 1–5. We evaluated the published code on the 26,773 scored epochs, using watch sample timestamps and the scored stage for the same overnight interval. The two columns below partition all the scored epochs. Each excluded epoch has one reason, applied in pipeline order. [Aggregate counts](result.json)

| Fate of a scored PSG epoch | Wake | Sleep |
| --- | ---: | ---: |
| Reached the classifier input | 2,121 | 23,329 |
| Outside the half-open time range shared by the files | 6 | 11 |
| First cropped PSG data row read as a header | 11 | 0 |
| Motion sample present, no heart-rate sample | 12 | 35 |
| Heart-rate sample present, no motion sample | 64 | 343 |
| Neither sensor has a sample | 184 | 626 |
| First jointly valid label read as a header | 31 | 0 |
| **Total scored** | **2,429** | **24,344** |

The pooled rates give more weight to nights contributing more wake or sleep. With equal weight per night, the mean loss was 8.27% for wake and 4.30% for sleep, a paired difference of **3.97 percentage points** (95% interval 2.10–6.02). Both intervals resample whole paired nights 9,999 times. The same observed PSG epoch can never be both wake and sleep.

The public numeric files have no column header. The original code uses pandas' inferred-header default for raw and cropped watch data, the cropped PSG, and saved labels. A comparison that explicitly retains every numeric row while applying the same overlap and sensor rule gives **2,163 wake and 23,329 sleep epochs**. This reproduces the independent Encore reconstruction's 25,492 valid epochs. The released readers yield 25,450 classifier-input epochs. All 42 additional omissions are PSG wake. The wake-versus-sleep loss difference under headerless reading is still 6.78 percentage points. [August 2019 PSG reader](https://github.com/ojwalch/sleep_classifiers/blob/7f2b521b3778b8cc2dd1cf2f013fef360e006958/source/preprocessing/psg/psg_service.py) · [Saved-label reader](https://github.com/ojwalch/sleep_classifiers/blob/375f50e8fc378dc5b32ca67489c7125625da3566/source/preprocessing/psg/psg_label_service.py) · [Encore reconstruction](https://encorescience.org/notebooks/walch-2019/data_check.html#cell-id=bdd748ab)

Directly checking the original timestamps before the readers or common-time crop gives 2,168 wake and 23,340 sleep epochs with at least one sample of each type. Even at this stage, 10.75% of scored wake and 4.12% of scored sleep lack one or both signals. Only 12 wake and 35 sleep epochs had motion but no heart rate. Combined absence and motion gaps account for most loss. The paper describes battery cropping and estimates that short motion gaps affected less than 3% of recording time. That statement has a different event definition and denominator from the scored-epoch counts here. [Acquisition methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC6930135/) · [Raw-presence counts](result.json)

## Consequences for the reference

For a class with retained fraction p and correct classification fraction A among retained epochs, full released-night class accuracy is pA + (1 − p)Aₘ, where Aₘ is performance on omitted epochs. Without predictions or a specified fallback for those epochs, 0 ≤ Aₘ ≤ 1. The resulting pooled interval has width **12.68 percentage points for wake** and **4.17 for sleep**. This is an identification bound. The paper's cross-validation averages and a pooled all-epoch accuracy use different weights, so we did not substitute the paper's reported 60% wake performance into this expression.

| Mean PSG quantity across 31 nights | All released scored epochs | Epochs reaching classifier |
| --- | ---: | ---: |
| Total sleep time | 392.65 min | 376.27 min |
| Wake after first sleep, through the end of the series | 26.19 min | 22.29 min |
| Sleep onset latency on the sequence of scored epochs | 12.98 min | 11.92 min |

Mean total sleep time fell by 16.37 minutes (95% paired night-bootstrap interval 2.45–40.03). The median difference was 0.5 minutes. Six nights lost at least 5 minutes, and one lost 330 minutes. The average wake-after-sleep-onset difference was 3.90 minutes, with a median of zero. Counted sleep latency uses the authors' retained epoch order. Elapsed time from the first exported PSG epoch to the first observed sleep exceeded the all-scored count by up to 22 minutes where unscored epochs intervened. The export alone does not establish lights-out times. [Detailed bounds and sensitivity results](result.json)

**What the released PSG can establish.** Encore had already found that Table 1's mean of 427.87 minutes and the public files' mean of 392.65 minutes differ, and had reproduced 376.27 minutes for its valid-epoch interpretation. We reproduce those values as controls. Even scoring **all 438 unscored epochs as sleep** gives only 399.71 minutes per night. Given 31 nights and 30-second scoring, 26,528 is the only original total sleep epoch count that rounds to a mean of 427.87. It exceeds the maximum 24,782 possible sleep epochs in the export by **873 minutes across the cohort**. This quantifies the minimum additional duration needed to reconcile those summaries. The original PSG reports could include time outside the public files. [Original Table 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC6930135/#T1) · [Prior executed data check](https://encorescience.org/notebooks/walch-2019/data_check.html#cell-id=bdd748ab)

## Reproduce

Use Python 3.12 and Poppler's `pdftotext`. The initial download includes the 577 MB PhysioNet ZIP. Both calculations verify its SHA-256 and the source's individual checksums for 31 label, 31 heart-rate and 31 motion files. Subsequent runs can use the same cache offline. All released outcomes in this contribution are aggregate.

```sh
python -m venv /tmp/watch-psg-env
/tmp/watch-psg-env/bin/python -m pip install -r requirements.txt
/tmp/watch-psg-env/bin/python coverage.py /tmp/watch-psg-data --fetch --out /tmp/watch-psg-result.json
/tmp/watch-psg-env/bin/python independent.py /tmp/watch-psg-data --result /tmp/watch-psg-result.json --out /tmp/watch-psg-check.json
diff -u result.json /tmp/watch-psg-result.json
diff -u crosscheck.json /tmp/watch-psg-check.json
```

The primary implementation locates samples by interval searches. The independent implementation rereads the raw files, deduplicates full rows, computes the authors' time-bin keys and calls their pinned dictionary method on one representative per distinct key. It checks a digest of every retained epoch index, both stage partitions, all bootstrap draws and Table 1 from the PDF. It checks 22 relevant function definitions across the authors' August and December 2019 commits. An independent source download and fresh Python environment produced byte-identical aggregate outputs from both programs. The public data are distributed under the Open Data Commons Attribution License. [Source versions](sources.json) · [Independent check](crosscheck.json) · [PhysioNet license](https://physionet.org/files/sleep-accel/1.0.0/LICENSE.txt)

## Scope and prior work

This check measures the availability of PSG-verified wakefulness in a selected healthy cohort, a measurement question relevant to NEURO-10001. A single sample is sufficient for inclusion. Signal quality, which stage a classifier would assign to omitted epochs, and the neural mechanism of wakefulness remain open. Four people with incomplete data and four with disqualifying PSG findings were excluded before the 31-person release. This analysis covers the distributed recordings and the published readers. The exact private inputs used to produce the historical figures are unavailable.

We checked all-state upstream PRs, claims, verified results, milestones and Graveyard, both official prior-art modes, the study and authors' pipeline, and Encore's executed reproduction. Previous wearable studies describe loss of nights, partial recordings and assumed mechanisms of missingness. The class-specific attrition, allocation to the individual readers and channels, paired intervals and full-reference bounds here extend Encore's work. The project's local index was empty, and online services had partial coverage. No strong matches surfaced in the official checks. The advisory lease request returned HTTP 403. Scientific review remains open. [Encore study record](https://encorescience.org/papers/walch-2019/) · [Independent multisensor sleep study](https://doi.org/10.1093/sleep/zsaa045)
