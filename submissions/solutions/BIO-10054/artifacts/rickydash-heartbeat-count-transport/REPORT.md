# Do heartbeat reports follow the beats that trial duration cannot explain?

The Valencia ECG study reported **0.13 additional beats counted per extra recorded beat** above the count expected from that person’s trial duration. The released data reproduce the coefficient, **0.133**, in 124 people. Applying the same calculation to an independent Aarhus fingertip-pulse cohort gave **0.121** in 207 people (participant-bootstrap 95% interval **−0.031 to 0.260**). The external-minus-original difference was **−0.012** (95% interval **−0.306 to 0.229**). A small common response is compatible with both datasets. Both intervals also include zero. [Valencia data and submitted manuscript analysis](https://doi.org/10.5281/zenodo.24560697) · [Aarhus study](https://doi.org/10.1016/j.biopsycho.2021.108239) · [External counting trials](https://github.com/embodied-computation-group/CardioceptionPaper/blob/2dc7db717612259b332fa3ef15e1630bb9f6aa0b/data/hbc.txt)

## Independent cohort and measured reference

Puigcerver Pérez and Serrano released six reported counts, ECG R-peak counts and trial durations for each of 124 people in three collections in Valencia. Trials lasted 25, 35 or 45 seconds. Legrand and colleagues collected six heartbeat-counting trials per person in Aarhus. Their release identifies 207 people with counts, covering all 1,242 trials. Each person did one trial at each of 25, 30, 35, 40, 45 and 50 seconds. For Aarhus we used the participant’s reported count and the recorded pulse count from a Nonin 3012LP Xpod and 8000SM fingertip sensor. The earlier task in the same Aarhus publication that asks participants to judge tone rate is a different measurement. This analysis uses the counting trials alone. [ECG archive and codebook](https://zenodo.org/records/24560697) · [Aarhus methods](https://pure.au.dk/ws/files/339865609/1-s2.0-S0301051121002325-main.pdf) · [Pulse counting code](https://github.com/embodied-computation-group/CardioceptionPaper/blob/2dc7db717612259b332fa3ef15e1630bb9f6aa0b/code/HeartBeatCounting.ipynb)

Longer trials naturally produce both more actual heartbeats and more reported beats. Following the Valencia study, fit actual count to trial duration separately for each participant, with an intercept and a slope. The residual, or **excess measured beats**, is the number above or below that individual’s expected count at that duration. The quantity under test is the slope of the report against those excess beats. A slope of one would mean one additional reported beat per excess measured beat, on average. A slope of zero would mean that this linear comparison detects no tracking beyond duration.

| Comparison | Valencia, ECG | Aarhus, fingertip pulse |
| --- | ---: | ---: |
| Participants / complete trials | 124 / 744 | 207 / 1,242 |
| Reported beats per excess measured beat | 0.133 | 0.121 |
| Participant-bootstrap 95% interval | −0.058 to 0.381 | −0.031 to 0.260 |
| Range after leaving out one person | 0.051 to 0.176 | 0.097 to 0.138 |
| Largest single-person share of excess-beat sum of squares | 15.6% | 9.8% |
| Root mean square excess beats per trial | 2.22 | 1.73 |

The interval for each cohort resamples whole participants with all six trials. The interval for the difference uses 9,999 independent participant resamples from each cohort with a fixed seed. The same slope can be obtained by refitting to each resample because each participant’s duration regression depends only on their own trials. Greater within-person variation in residual beat counts gives that person more weight in the slope, as in the source model. The leave-one-person-out rows quantify the effect of this weighting.

## Reproducing the original model

The source model is a mixed-effects regression of reported count on duration and excess recorded beats with a participant-specific intercept and duration slope. Write the matrix of intercept and duration as Z for each participant, the recorded-beat residuals as z and the report as y. Ordinary least-squares residualization gives Zᵀz = 0 for every participant. With the source random effects, the residual covariance is V = σ²I + ZGZᵀ. Consequently Vz = σ²z, and the mixed-model fixed coefficient of excess beats equals Σ(zᵀy)/Σ(zᵀz). The primary script uses that identity. A separate implementation fits the actual mixed model to each cohort and reconstructs all resampling results using centered cross-products. [Source analysis script and archived statistical output](https://doi.org/10.5281/zenodo.24560697)

In a replay with the source study’s NumPy, pandas, SciPy and statsmodels versions, the original Valencia specification returned the deposited figures of **b = 0.13, Wald 95% interval −0.01 to 0.28, p = 0.074**. Its optimizer reported nonconvergence. Expressing only the random duration slope in ten-second units gave a converged fit, an identical excess-beat coefficient and p = 0.0764. A second software environment gave the same result. These Wald intervals rely on the fitted variance model. The participant-bootstrap intervals above directly reflect variation across people in each archive.

## Interpretation and limits

The small Valencia point estimate transported to the independent counting cohort. The uncertainty still allows modest positive tracking and the cohort contrast is too imprecise to establish equivalence. These are relations between measured and reported totals across intervals. Counts cannot distinguish accurately felt individual heartbeats from compensating misses and guesses. The two cohorts differ in their protocol, participant sample, duration schedule and physiological reference. They cannot isolate an effect of recording hardware. The published Aarhus pulse preprocessing rounds the beginning of its peak-counting slice down to a whole second before converting to samples. The analysis here accepts the authors’ recorded counts. Exact monitor timing and independent beat-by-beat ECG validation for that cohort remain outside the available comparison. [Aarhus preprocessing notebook](https://github.com/embodied-computation-group/CardioceptionPaper/blob/2dc7db717612259b332fa3ef15e1630bb9f6aa0b/code/HeartBeatCounting.ipynb)

BIO-10054 asks how subjective experience relates to the physical world. This result tests a physiological counting reference under a specific published estimator. The Valencia archive describes its associated paper as submitted. Earlier studies already documented confounding by timing and the limitations of heartbeat-counting accuracy scores. The contribution is the unchanged external estimate and its uncertainty. Project offline and online searches returned zero strong hits with an empty offline index and partial online API coverage. All-state upstream PRs, leases, verified results, milestones, the empirical track, the Graveyard and primary literature were checked for the same estimator and archives. The card’s batch audit concerns a formal cue-fusion example. [Card](https://unsolvedscience.org/problems/#BIO-10054) · [Upstream batch audit](https://github.com/Okidoki9903/unsolved-science/pull/3496) · [Earlier heartbeat-counting validity work](https://doi.org/10.1016/j.biopsycho.2018.06.006)

## Reproduce

From this directory with Python 3.12 and curl, run the following commands.

```sh
python -m pip install -r requirements.txt
python transport.py /tmp/heartbeat-transport --fetch --out /tmp/heartbeat-transport-result.json
cmp result.json /tmp/heartbeat-transport-result.json
python crosscheck.py /tmp/heartbeat-transport-check /tmp/heartbeat-transport-result.json --fetch
```

The data ZIP and external counting table have pinned SHA-256 digests. The independent check downloads the original ZIP and the external Git blob through separate endpoints, uses a separate data reshaping and mixed-model implementation, and verifies estimates and resampling intervals to within 10⁻⁸. The posted JSON contains aggregate results. [Valencia archive](https://doi.org/10.5281/zenodo.24560697) · [Pinned Aarhus repository](https://github.com/embodied-computation-group/CardioceptionPaper/tree/2dc7db717612259b332fa3ef15e1630bb9f6aa0b)
