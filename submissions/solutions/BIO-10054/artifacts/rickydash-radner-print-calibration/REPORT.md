# Calibrating dim-screen reading acuity against a printed Radner chart

In 85 adults, a dim smartphone reading score corrected with the mean bias of the other 84 participants missed the printed score by 0.0613 LogRAD on average. The bright setting missed by 0.0376. The paired difference was **0.0236 LogRAD** (95% participant bootstrap interval 0.0125 to 0.0344), about one quarter of a chart step. An exploratory correction using the median and the screen's physical limits narrowed the difference to 0.0037 (−0.0067 to 0.0396). Comparable accuracy with that alternative remains an open question. [Study](https://doi.org/10.1038/s41433-024-02950-4) · [Public workbook](https://doi.org/10.5281/zenodo.8158654)

## What was measured

Grasso, Gurioli and Boccardo measured binocular reading acuity on an Italian printed Radner chart and a Samsung Galaxy S8 at three luminances. Participants read sentences aloud at 40 cm in 300 lux room illumination. Voice recordings determined the smallest sentence size with at least 75% of words correct, with a syllable-error adjustment. Each sentence step was 0.100 LogRAD. Higher values correspond to larger text. Different charts were randomly assigned to the three smartphone brightness levels. The released workbook contains one row for each of the 85 included adults, ages 18–59. Five of the 90 recruited participants had insufficient accommodation for this working distance and were excluded by the study. [Methods and Fig. 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC11126558/) · [Column definitions](https://zenodo.org/records/8158654)

The source found that dimmer screen settings tended to give poorer reading scores. It published rank comparisons and Bland–Altman limits. The held-out question asks whether that difference can be removed for an individual by calibrating the phone on other people. This addresses the physical measurement conditions for one visual perceptual task on BIO-10054. The broader questions about how the brain constructs percepts and the mechanism of the luminance effect remain open.

## Participant-held-out comparison

For each participant, the calibration subtracts the mean dim-minus-paper difference of the other 84 people from that participant's dim score. With $d_i$ denoting dim minus paper and $n=85$, the corrected error reduces to $(n d_i - \sum_j d_j)/(n-1)$. The participant's print score is used only to evaluate their prediction. The average of these signed residuals is necessarily zero. The primary outcome therefore uses the **absolute** distance from the observed print score. The bright reading is a separately measured comparator for the same person. [Analysis plan](plan.txt)

| Smartphone reading | Mean absolute error in LogRAD (95% interval) | Within one chart step of print |
| --- | --- | --- |
| Dim, 8 cd/m² | 0.0712 (0.0572 to 0.0858) | 70/85 (82.4%) |
| Dim, held-out mean correction | 0.0613 (0.0533 to 0.0699) | 74/85 (87.1%) |
| Bright, 37 cd/m² | 0.0376 (0.0281 to 0.0474) | 81/85 (95.3%) |

The estimated improvement from correcting the dim reading was 0.0099 LogRAD (−0.0037 to 0.0273). Corrected dim readings fell within one step 8.2 percentage points less often than bright readings (paired 95% interval 1.2 to 16.5 points less often). The one-step boundary is inclusive and describes the printed size scale. Its clinical significance has not been established in this cohort. [Aggregate results](result.json)

All intervals use paired percentile resampling of 85 participants, with 20,000 draws and seed 20772. Each resample refits the correction after excluding **every copy** of the person being predicted. The paired comparison uses the same participants for each method. One observation of each condition per person limits inference about within-person repeatability.

## Sensitivity to the correction

Fifteen of the planned mean-corrected predictions fell below the phone's −0.1 LogRAD display limit. After observing this, we checked clipping at both published limits (−0.1 to 0.9) and a median offset, which minimizes absolute error in the training participants. All alternatives use the same held-out design. Positive differences below mean greater absolute error than the measured bright condition.

| Exploratory dim calibration | Mean absolute error | Paired difference from bright (95% interval), LogRAD | Within one step |
| --- | --- | --- | --- |
| Mean, clipped to the display range | 0.0495 | +0.0119 (+0.0021 to +0.0216) | 75/85 |
| Median, unrestricted | 0.0578 | +0.0202 (+0.0075 to +0.0557) | 73/85 |
| Median, clipped to the display range | 0.0413 | +0.0037 (−0.0067 to +0.0396) | 75/85 |

The physical limit also coincided with the best observed paper score in this sample. Clipping can therefore improve comparison with this particular reference distribution. The interval from the clipped median remains compatible with errors on either side of the bright setting. These alternatives were examined after the primary result. They require an independent cohort with a prespecified method and a justified equivalence margin before any claim of interchangeability. [All estimates](result.json)

## Check against the source

The released scores give phone-minus-paper biases of +0.0030, +0.0362 and +0.0674 LogRAD at 37, 16 and 8 cd/m². Limits calculated as the mean difference ±1.96 sample standard deviations are [−0.1136, +0.1196], [−0.0783, +0.1506] and [−0.0733, +0.2081], respectively. The article gives [−0.11, +0.12], [−0.07, +0.15] and [−0.07, +0.20]. The direction and scale agree. The lower medium and upper dim endpoints differ by one hundredth under ordinary two-decimal rounding. [Primary article](https://pmc.ncbi.nlm.nih.gov/articles/PMC11126558/) · [Calculations](analysis.py)

## Reproduce

Run from this artifact directory with Python 3.12.14. The analysis downloads the 14,646-byte versioned workbook and checks its SHA-256 hash before reading it. The independent program parses the underlying spreadsheet XML, explicitly constructs training samples and verifies all 19 point estimates, all bootstrap intervals, the source agreement limits and the count of out-of-range predictions. Both programs output aggregates.

```sh
python -m pip install -r requirements.txt
python analysis.py
python verify.py
```

The data are by Paolo Antonino Grasso, Massimo Gurioli and Laura Boccardo and are licensed CC BY 4.0. The source file is `Data4Zenodo.xlsx` in Zenodo record 8158654, SHA-256 `3dc930f56bcdcab4ba16c5826cf92d0f6e721ff536a425817ce933e032fd733a`. The data were downloaded twice with identical aggregate output. [Immutable dataset record](https://doi.org/10.5281/zenodo.8158654) · [Independent implementation](verify.py)

## Scope and prior art

This is internal participant-held-out validation of binocular reading under controlled lighting, with habitual near correction as applicable. The sample used one handset and language, one viewing distance and experimental equipment to hold it fixed. It comprised adults without subjectively reported ocular pathology. The print score also has measurement error. Separate visit, eye-specific, low-vision, self-administered home and other-device performance would require different data.

The open Perception card's offline and online checks reported zero strong matches before fitting. The offline index held zero entries. Online arXiv and Semantic Scholar returned HTTP 429, OpenAlex 503 and Grokipedia 404. An all-state upstream search for the card found two copies of the same multisensory fusion audit. Exact searches for Radner, reading acuity, the record number and the paper DOI found no PR. The site's verified results, Graveyard, milestones and empirical track had no matching record. The advisory claim failed at GitHub label creation with HTTP 403. The searches do not establish universal priority. [Earlier audit](https://github.com/Okidoki9903/unsolved-science/pull/3149) · [Batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3496)

The closest primary sources we found were the originating paper and a separate MNREAD print/tablet comparison. The first reports brightness-dependent agreement, and the second uses a different chart and cohort. The additional result here estimates residual individual error after held-out brightness calibration and shows how the choice of offset and display floor affect the comparison. [Grasso et al.](https://doi.org/10.1038/s41433-024-02950-4) · [Altınbay et al.](https://doi.org/10.4274/tjo.galenos.2021.33581)
