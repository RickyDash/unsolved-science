# Does a blood measurement improve the estimate of a held-out patient’s finger-tapping response?

In the 26-person Bologna levodopa-challenge archive, adding concurrent plasma levodopa concentration to the pre-dose tapping rate and the time since dose increased patient-held-out root mean squared error (RMSE) from **26.95 to 27.10 taps per minute**. The estimated reduction in RMSE was **−0.15 taps per minute** (95% refitted participant-bootstrap interval **−0.81 to +0.28**). Sixteen people had a lower individual mean squared error with plasma. The larger errors among other people outweighed those gains. The outcome was performance on a 60-second touchscreen test with the most affected hand. [Primary study](https://doi.org/10.1371/journal.pone.0229729) · [Public measured data](https://modeldb.science/261624)

## What the observations can test

Ursino and colleagues fitted a separate pharmacokinetic and pharmacodynamic model to each person’s observed test series. Table 3 reports mean within-person tapping R² of 0.8810 in the stable group and 0.8057 in the fluctuating group. That evaluation leaves open how much a blood measurement tells a researcher about a new person’s actual hand performance. We compared two simple models of taps per minute on exactly the same held-out people, visits and clock times. A single concentration coefficient shared across people is the additional prediction being tested. The analysis plan fixed the models, the endpoint, the lag sensitivity and the participant-level resampling before their scores were calculated. [Original fitting procedure and Table 3](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0229729) · [Authors’ MATLAB release](https://github.com/ModelDBRepository/261624/tree/1ee59e380cd4605b0224619f940f44c26f41e8ec)

The researchers measured venous plasma concentration before dosing, every 15 minutes through 90 minutes, and then every 30 minutes through 180 minutes. Participants alternately touched two buttons 20 cm apart for 60 seconds. The archive contains two measured time grids, a plasma series and a tapping series for each person. The analysis uses the 26 numbered clinical files in the release. Of 234 possible post-dose pairs from 15 through 180 minutes, one scheduled pair was absent and three blood values were missing. The primary comparison includes all 230 complete pairs. Tapping measurements beyond the final blood sample fall outside the comparison. [Clinical protocol](https://doi.org/10.17504/protocols.io.bbq8imzw) · [Source archive](https://modeldb.science/261624)

## Held-out comparison

For each person, we estimate the model on the other 25 people. The baseline is linear least squares with a separate intercept for each scheduled measurement time and a common coefficient for the held-out person’s pre-dose tapping rate. The augmented model adds a linear coefficient for their measured plasma concentration in µg/mL. Every person has equal total training weight across their available times. For the primary RMSE, we first average the squared errors within each held-out person, average those 26 losses and take the square root. MAE uses the same participant weighting for absolute errors.

| Plasma predictor | People / paired observations | RMSE, timing and pre-dose taps | RMSE, adding plasma | Reduction in RMSE, 95% interval | MAE before → after | People with lower mean squared error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Concurrent concentration | 26 / 230 | 26.95 | 27.10 | −0.15 (−0.81, +0.28) | 19.62 → 19.71 | 16/26 |
| Concentration measured 30 minutes earlier | 26 / 203 | 28.41 | 28.64 | −0.23 (−1.08, +0.18) | 20.98 → 21.26 | 9/26 |

Errors are in taps per minute. A positive reduction indicates improved prediction. The earlier-plasma comparison allows for a delayed motor response. It uses only times with a recorded earlier sample, a finite concurrent sample and a measured tapping outcome. Its baseline was refitted on those same 203 observations. Neither model uses the later tapping measurements from a held-out individual. The intervals use 1,999 bootstrap samples of whole people with replacement. We refit every fold with the sampled multiplicities and exclude every copy of the test person from their training set.

## Interpretation and limits

A single concurrent blood value added little predictive accuracy for a new person under this shared linear model. The interval includes small improvements and larger losses. The observed 26-person cohort comprises 13 people with stable responses and 13 with fluctuations. The authors considered motor testing when forming those groups, so we excluded the group labels from all fits. The sampling scheme and the single-center, single-session design limit transport to other cohorts. Blood concentrations may act nonlinearly or with person-specific lags. The authors’ individualized model remains a different estimand and would require independent visits or a separate cohort for a direct test of its generalization. [Study population and model](https://doi.org/10.1371/journal.pone.0229729)

BIO-10044 explicitly asks about recovery of sensory or motor function and names Parkinson’s disease. This contribution checks one measured short-term hand-function endpoint. The data cannot establish neural mechanisms, long-term recovery or the clinical utility of a dose choice. The earlier merged audit addresses a microbiome benchmark and the taxonomy of the broader card. The project’s offline and online prior-art tools returned zero strong hits on the intended check. The local index was empty and several online services returned errors. Manual searches covered primary and related studies, all-state upstream PRs, active claims, verified results, milestones, the empirical track and the Graveyard. [Problem card](https://unsolvedscience.org/problems/#BIO-10044) · [Earlier audit #195](https://github.com/Okidoki9903/unsolved-science/pull/195) · [Previous six-person model](https://doi.org/10.3389/fnhum.2016.00280)

## Reproduce

Run from this directory with Python 3.12 and curl. The JSON rounds error estimates to eight decimal places.

```sh
python -m pip install -r requirements.txt
python analysis.py /tmp/ursino-tapping-pinned.zip --fetch --out /tmp/ursino-tapping-result.json
cmp result.json /tmp/ursino-tapping-result.json
python crosscheck.py /tmp/ursino-tapping-modeldb.zip /tmp/ursino-tapping-result.json --fetch
```

The primary script pins the repository commit and ZIP checksum, reads the MATLAB vectors with SciPy and refits from per-person second moments. The independent script downloads the ModelDB deposit, reads the duplicate measured files in its plotting directory using a separate MATLAB binary decoder, verifies their combined checksum, and directly fits weighted raw rows by singular value decomposition. It independently checks the paired counts, both error measures, the number of individuals with lower error and both refitted bootstrap intervals to within 10⁻⁸ taps per minute. The cohort and measurement series are the same in both implementations. All published outputs are aggregate. [Pinned mirror](https://github.com/ModelDBRepository/261624/tree/1ee59e380cd4605b0224619f940f44c26f41e8ec) · [Original deposit](https://modeldb.science/download/261624)
