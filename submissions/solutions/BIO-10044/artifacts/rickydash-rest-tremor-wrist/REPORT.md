# Wrist accelerometry against clinician-rated resting tremor in held-out people

On the 380 resting trials that van der Linden et al. held out by arm, a GENEActiv Original wrist sensor predicted the clinician's exact 0–4 score in **288 trials (75.8%)** when both arms of the person being scored were excluded from that prediction's training data. The published all-arm calibration scored 294 trials exactly (77.4%). Continuous root mean squared error (RMSE) was **0.478 versus 0.483 points**. The same-side rule guarantees person separation for each prediction under the study's reported split. The result concerns one measurement of motor impairment in BIO-10044. [Primary study, Methods §2 and Table 2](https://doi.org/10.3390/s23208621) · [Study archive](https://doi.org/10.17605/OSF.IO/MP5HA)

## Who was held out

The Cologne study enrolled 41 people, 16 with essential tremor (ET) and 25 with Parkinson's disease (PD). The investigators selected limbs with clinically significant baseline tremor and randomly allocated 30 limbs to training and 24 to validation. The two resting-score files contain 478 and 380 rows. One training row has no wrist recording. The remaining 477 training and 380 validation measurements agree with the paper's Results §3.1–3.2. The 20-second reference is the maximum observed resting tremor amplitude category (MDS-UPDRS item 3.17) assigned by a movement-disorders clinician unaware of the accelerometry result. Each limb could contribute repeated trials. [Study](https://pmc.ncbi.nlm.nih.gov/articles/PMC10611060/) · [Training table, v1](https://osf.io/download/kg9xm/?version=1) · [Validation table, v1](https://osf.io/download/u5r6s/?version=1)

The files use 25 distinct training subject codes and 21 distinct validation codes, with zero shared strings. Taken together these give 46 codes for 41 reported people. ET alone has 12 training and 10 validation codes for 16 enrolled people. A global one-code-per-person interpretation is incompatible with those totals. The public tables and documentation give no crosswalk. The counts do not specify who contributed a limb to both splits. [Archive documentation](https://osf.io/mp5ha/wiki/home/)

We selected the side restriction after checking the number of subject codes and before computing waveform features or validation accuracy. For a held-out left arm, fit the published model only to original **left** training arms. The study's arm split already excludes the target left arm, and the restriction excludes the person's right arm. Apply the symmetric rule to a right arm. This reduces verification for each focal person to two side-specific fits without identifying anybody. The left fit used 164 trials from 10 arms to predict 168 trials from 11 arms. The right fit used 313 trials from 20 arms to predict 212 trials from 13 arms. All comparisons score the same 380 original validation measurements. The two fits use different training sets. A person may contribute to the other side's fit when that fit is used to score someone else.

## Agreement with the clinician

| Validation result | Published all-arm fit, reproduced | Fit using the held-out arm's side |
| --- | ---: | ---: |
| Continuous RMSE, score points | 0.4825 | 0.4782 |
| Continuous mean absolute error, score points | 0.3204 | 0.3157 |
| Exact score | 294/380 (77.4%) | 288/380 (75.8%) |
| One point apart | 81/380 (21.3%) | 88/380 (23.2%) |
| More than one point apart | 5/380 (1.3%) | 4/380 (1.1%) |
| Linearly weighted Cohen's kappa | 0.7711 | 0.7614 |
| RMSE giving each validation subject code equal weight | 0.4909 | 0.4843 |

Thirteen trials lost exact agreement and seven gained it. The paired RMSE difference, same-side minus all-arm, was −0.0043 points. The 95% percentile interval from 9,999 paired resamples of the 21 validation codes was −0.0187 to +0.0078 points. Exact agreement changed by −1.58 percentage points (interval −3.90 to +0.52). These intervals hold the fitted models fixed and assume the codes identify independent clusters within validation. After refitting both procedures while dropping one training code at a time, the RMSE difference ranged from −0.0069 to +0.0054. Inference for a new clinic or new training cohort requires independent data. [Aggregate results and all sensitivity checks](result.json)

| Diagnosis | Held-out wrist trials | Exact, all arms | Exact, same side | RMSE, all arms / same side |
| --- | ---: | ---: | ---: | ---: |
| PD | 194 from 12 arms | 127 (65.5%) | 121 (62.4%) | 0.607 / 0.601 |
| ET | 186 from 12 arms | 167 (89.8%) | 167 (89.8%) | 0.301 / 0.300 |

Zero was the most frequent training score within each diagnosis. For context, always predicting that training mode would score 48/194 PD trials and 171/186 ET trials exactly. This comparison was added after inspecting the severity distributions. The ET test data contain just 15 nonzero ratings, none above 2. Pooled across diagnoses, both fitted procedures scored 7/25 grade-3 trials and 7/11 grade-4 trials exactly. The pooled agreement therefore gives little guidance about performance at a particular severity. [Clinical-score counts and subgroup comparisons](result.json)

## Reproduction and independent check

The primary implementation drops the first 200 samples of each 100 Hz wrist trace, applies the authors' 3–12 Hz forward-backward Butterworth filter separately to the three axes, then averages the Euclidean acceleration magnitude. For each fit it minimizes unweighted squared error for the original model, score = b + a × acceleration^c. Rounding to the nearest integer and linear kappa weights follow the original MATLAB scripts. All rounded predictions from the three full training fits lie within 0–4 on their intended validation measurements. The public side-specific coefficients and all aggregate outputs are in the result file. [Authors' training code](https://osf.io/download/hrpx7/?version=1) · [Validation code](https://osf.io/download/jb6us/?version=1) · [Versioned source inventory](sources.json)

The independent implementation reads each trace again, filters in second-order sections with explicit end reflections and fits all three power parameters jointly. All 477 training scores matched the original stored MATLAB model. The largest difference across its 477 training acceleration magnitudes was 8.58 × 10⁻¹³ g. Applying the original stored coefficients matched all eight reported coefficient and validation entries in the Table 2 row at published precision. The independent refit reproduced both sets of aggregate scores, the paired bootstrap, and all 46 single-code deletion checks. A fresh source download in the pinned Python environment produced byte-identical output from both programs. [Stored MATLAB model, v1](https://osf.io/download/ztv9d/?version=1) · [Independent check](crosscheck.json)

Run from this directory with Python 3.12. The first command sequence installs pinned packages into a fresh environment. The next commands download and verify the two label files, individual waveform hashes, original source code and stored model. For an offline replay, use the same cache and omit `--fetch`.

```sh
python -m venv /tmp/tremor-check-env
/tmp/tremor-check-env/bin/python -m pip install -r requirements.txt
/tmp/tremor-check-env/bin/python validate.py /tmp/tremor-source --fetch --out /tmp/tremor-result.json
/tmp/tremor-check-env/bin/python independent.py /tmp/tremor-source --result /tmp/tremor-result.json --out /tmp/tremor-crosscheck.json
diff -u result.json /tmp/tremor-result.json
diff -u crosscheck.json /tmp/tremor-crosscheck.json
```

The waveform index contains the split, source-table row number, OSF file identifier and version-1 SHA-256 for each of the 857 used recordings. Folder ZIPs are transport containers. Only the requested resting files determine the content digests. If a ZIP changes or is unavailable, the fetcher can retrieve the recorded member versions. The study data are attributed to Christina van der Linden and Till Anselm Dembek. The archive's dataset license file specifies CC BY-NC-SA 4.0. [Per-file source hashes](waveforms.tsv) · [Dataset license](https://osf.io/download/z9t6d/?version=1)

## Scope and prior work

This is an internal validation against one clinician's same-trial ratings in a selected DBS-clinic cohort. The evaluation includes repeated assessments and one sensor placement. The original and restricted fits differ in training size and anatomical composition. Their score difference cannot quantify how often the original split included the other arm of a test participant or how much any such inclusion affected accuracy. Independent clinics, other devices, daily activities and longitudinal recovery remain untested. A clinical equivalence margin was never specified.

The search covered upstream PRs in every state, advisory claims, the verified index, Graveyard, milestones, the active card, the study and OSF release, and 24 citing records. The project's local prior-art index contained zero entries. The online check yielded zero strong matches with incomplete coverage (OpenAlex and Semantic Scholar rate-limited, Grokipedia unavailable). Direct citation searches located Bruschi et al.'s binary tremor detection study with subject-wise validation, Çelik et al.'s rule-based displacement score, and Keba et al.'s distinct wrist-sensor cohort. Their reported estimands differ from the side-specific revalidation of the published 0–4 Cologne power regression. The advisory claims list was empty for this card, and the lease creation endpoint returned HTTP 403. Scientific expert review remains open. [Bruschi et al.](https://doi.org/10.23919/SoftCOM70073.2026.11761091) · [Çelik et al.](https://doi.org/10.1109/ICAIRA72375.2026.11769083) · [Keba et al.](https://doi.org/10.3390/jcm14062073)
