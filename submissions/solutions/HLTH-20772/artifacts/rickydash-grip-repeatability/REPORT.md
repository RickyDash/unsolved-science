# How much change can two preschool grip-strength devices distinguish on retest?

For both grip devices, the study’s **smallest detectable change (SDC) was smaller than the half-width of its plotted 95% limits of agreement in every hand and group**. The empirical half-widths were 1.245 to 1.488 times the tabulated SDCs. When the thresholds from children without cerebral palsy were applied to an independently enrolled group with unilateral cerebral palsy (uCP), 2–3 of 19 impaired-hand Vigorimeter retests and 1–2 of 18 impaired-hand MyoGrip retests crossed the threshold. On the less-impaired hand, 5–7 of 20 Vigorimeter retests and 0 of 18 MyoGrip retests crossed it. The range in each count includes ambiguous and unresolved marks in the published figures. [Study](https://doi.org/10.1080/09638288.2025.2512586) · [Original retest figures](https://doi.org/10.6084/m9.figshare.29236441.v1)

## Reference and held-out comparison

Dequeker and colleagues studied 20 preschool children with predominantly spastic uCP and 20 age-matched children without uCP. Each examiner tested the same child twice about 90 minutes apart. Each session score averaged three attempts. The Vigorimeter measured pressure in kilopascals. MyoGrip measured grip strength in kilograms. The study calls the impaired hand in uCP the non-preferred hand. One impaired-hand Vigorimeter result and two children’s MyoGrip results were unavailable. The clinical group was tested in hospital and controls at home. Tables 2A and 2B in the two public manuscripts give the same sample sizes, ICCs and SDCs in all eight strata. [Institutional manuscript](https://lirias.kuleuven.be/retrieve/c9cca8c2-131d-45f9-9586-237b237e825e) · [Versioned preprint](https://doi.org/10.21203/rs.3.rs-5293643/v1)

We fixed the control SDC for each device and hand, then counted uCP children whose absolute difference between sessions exceeded it. The threshold and its evaluation sample use different children from the same study. The impaired hand was the primary comparison. Intervals below are the outer limits of the exact binomial 95% intervals for all plausible counts, conditional on the measured control threshold. They do not incorporate sampling uncertainty in that threshold.

| Device | Hand in uCP | Control SDC | uCP repeats beyond control SDC | Fraction, with 95% interval |
| --- | --- | ---: | ---: | ---: |
| Vigorimeter | Impaired | 5.913 kPa | 2–3/19 | 11–16% (1–40%) |
| MyoGrip | Impaired | 1.286 kg | 1–2/18 | 6–11% (0.1–35%) |
| Vigorimeter | Less impaired | 6.760 kPa | 5–7/20 | 25–35% (9–59%) |
| MyoGrip | Less impaired | 2.011 kg | 0/18 | 0% (0–19%) |

## Agreement within each group

The investigators calculated the SDC as 1.96 × √2 × SEM, using the group SD and ICC for the SEM. The plotted half-width is 1.96 times the SD of the observed within-child differences. We read both yellow limits from each panel and checked the counts against each group’s own SDC. Each row describes one hand and device. The same children contribute to several rows.

| Device and group | Hand | n | Own SDC | Plotted 95% half-width | Half-width / SDC | Repeats beyond own SDC |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Vigorimeter, uCP | Preferred | 20 | 6.733 kPa | 10.00 kPa | 1.49 | 5–7 |
| Vigorimeter, uCP | Non-preferred | 19 | 6.697 kPa | 9.14 kPa | 1.36 | 2–3 |
| Vigorimeter, controls | Preferred | 20 | 6.760 kPa | 9.28 kPa | 1.37 | 3–4 |
| Vigorimeter, controls | Non-preferred | 20 | 5.913 kPa | 8.80 kPa | 1.49 | 4 |
| MyoGrip, uCP | Preferred | 18 | 1.324 kg | 1.67 kg | 1.26 | 2 |
| MyoGrip, uCP | Non-preferred | 18 | 0.916 kg | 1.27 kg | 1.38 | 2 |
| MyoGrip, controls | Preferred | 20 | 2.011 kg | 2.50 kg | 1.25 | 2 |
| MyoGrip, controls | Non-preferred | 20 | 1.286 kg | 1.81 kg | 1.40 | 4 |

The high reported ICCs (0.913–0.975) describe reliability relative to the spread of strength across children. For a clinician comparing two visits, the absolute threshold matters. For example, the same-day preferred-hand Vigorimeter differences in uCP had a half-width of about 10 kPa, compared with an SDC of 6.733 kPa. Some children crossed even the independently estimated control threshold during this short repeat interval. Comparing error thresholds across the range of grip strength has precedent in an NIH Toolbox sample. The comparison here uses preschool uCP, these two devices and their measured retests. [NIH Toolbox measurement study](https://doi.org/10.1093/ptj/pzae170)

## What can be recovered from the source

The supplement contains eight anonymous Bland–Altman plots. We calibrated the vertical axes to their printed ticks and located the colored point interiors and reference lines in the original embedded images. We could distinguish 153 marks for 155 expected hand/device repeat pairs. Each uCP Vigorimeter panel had one fewer distinguishable mark than the tabulated sample size. We allowed the unresolved pair to fall on either side of each threshold. For visible marks near a cutoff we propagated one to three vertical pixels of uncertainty, extra allowance for a partially covered mark and rounding of the printed SDC. Reported count ranges span those choices. No missing participant value was imputed. [Analysis plan](plan.txt) · [Calibration labels](calibration.json)

A second implementation extracted the source rasters with Poppler, traced bright marker pixels with a different rule, and calibrated the axis using the two outer readable ticks. It reproduced all eight visible-marker counts and every reported count range. At a fixed two-pixel margin one borderline preferred-hand Vigorimeter result gave an upper count of six in the first implementation and seven in the second. The reported range includes both. In the six complete panels the independently reconstructed mean and 95% half-width were within 0.8 image pixel of the plotted lines. Each analysis reproduced its full aggregate output byte for byte on a second download. [Primary results](result.json) · [Independent results](independent.json)

The data cover short same-examiner repeats, with a fixed device order and different home and hospital settings. Motivation, fatigue and biological variability can contribute to repeat differences. The plot has no subject linkage across hands or devices. These data cannot rank the instruments by responsiveness to therapy or establish a clinically meaningful change. For the perinatal motor-recovery card, this is a check of the observed outcome used to judge an individual change. Treatment response and corticospinal reorganization require separate data. [Problem statement](https://unsolvedscience.org/problems/#HLTH-20772)

## Reproduction and prior work

Use Python 3.12.14 and Poppler (`pdfimages` and `pdftotext`, tested with 25.03.0). Run these commands from the artifact directory.

```sh
python -m pip install -r requirements.txt
python analysis.py --cache /tmp/ucp-grip-retest --output replay.json
python verify.py --cache /tmp/ucp-grip-retest --result replay.json --output checked.json
cmp result.json replay.json
cmp independent.json checked.json
```

The code checks the SHA-256 of both public PDFs. The figure archive is pinned to version 1 and the runnable table extraction uses the versioned preprint. The institutional manuscript independently confirms the eight thresholds. The closed card audit examined ways to obtain apparent recovery predictions from synthetic inputs. Upstream PR #3956 uses wrist activity and observed bimanual performance. The project’s initial and final offline and online checks found zero strong matches. The offline index was empty. Semantic Scholar rate-limited both online searches, Grokipedia returned HTTP 404 and OpenAlex rate-limited the final search. We checked upstream PRs in all states, the advisory claims, the verified results and the Graveyard. The advisory tool pointed to RickyDash’s open Actigraph PR. Release found no owned lease. [Sources and hashes](sources.json) · [Closed audit #2482](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Actigraph PR #3956](https://github.com/Okidoki9903/unsolved-science/pull/3956)
