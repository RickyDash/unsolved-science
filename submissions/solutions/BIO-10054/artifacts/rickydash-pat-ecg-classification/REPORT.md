# How ECG heartbeat-perception classifications depend on the scoring rule

The ECG-based Phase Adjustment Task classified **14 of 84 screened participants (16.7%)** as showing consistent heartbeat–tone judgments on at least one of eight scoring routes. The released data reproduce that result. **Ten of 84 (11.9%)** pass a conservative rule that controls the chance of any positive route at 5% within a participant under the joint null of random delay choices. The paired difference was **4.76 percentage points** (exact 95% sampling interval **1.31–11.75** for the fraction changing classification). All 14 also passed one particular route at its original threshold. The four changes therefore quantify sensitivity to a decision rule. The study has no independent perceptual label to identify false positives. [Primary study and Figure 4](https://doi.org/10.1111/psyp.70415) · [Versioned supplement](https://pmc-oa-opendata.s3.amazonaws.com/PMC13627759.1/PSYP-63-e70415-s001.zip)

## Measurements and participants

In the study by Hodgetts and colleagues, adults turned a dial until a tone seemed synchronous with their heartbeat. ECG recorded the reference heart period. The eight analyses crossed observed or anticipated heart periods, variable or fixed reference periods, and equal or confidence-weighted trials. Each route tested whether one person's chosen phases clustered more tightly than random choices would predict. The supplement gives individual summary measures, trial counts, route-specific thresholds, empirical probabilities, and flags. It has 91 unique participant rows and a final row containing eight column totals. The published screen retained the same 84 people whether read from their vibration-task flags or reconstructed from unweighted mean resultant length greater than 0.33. None of the seven excluded people had a positive cardiac route. [Methods and supporting information](https://pmc.ncbi.nlm.nih.gov/articles/PMC13627759/)

## The eight routes on the same participants

| Participant-level rule | Classified out of 84 | Percent (exact 95% interval) |
| --- | ---: | ---: |
| Any of eight, individual route threshold 0.05, as published | 14 | 16.7 (9.4–26.4) |
| Any of eight, per-route threshold 0.00625 | 10 | 11.9 (5.9–20.8) |
| All eight below 0.05 | 10 | 11.9 (5.9–20.8) |
| Either observed, unweighted route below 0.05, as published | 13 | 15.5 (8.5–25.0) |
| Either observed, unweighted route below 0.025 | 12 | 14.3 (7.6–23.6) |
| Observed, unweighted variable-period route alone, threshold 0.05 | 12 | 14.3 (7.6–23.6) |

The two rules yielding ten people agreed on **nine**. One person passed all eight nominal cutoffs while falling short of the Bonferroni cutoff. Another passed the Bonferroni cutoff with fewer than eight nominally positive routes. At the original threshold the confidence-weighted, observed, variable-period route picked up all 14 people. This last equality was found in these data. Using that route as a sole prespecified test would need prospective justification. The two unweighted observed routes were identified separately in the source paper for comparison with a prior optical-pulse study. [ECG study](https://doi.org/10.1111/psyp.70415) · [Earlier optical-pulse study](https://doi.org/10.1111/psyp.70346)

For one person, let $t$ be the smallest of the eight probabilities. The first Holm rejection and any Bonferroni rejection both reduce to $t \leq 0.05/8$. For uniform continuous marginal null probabilities, the chance of at least one value as small as $t$ lies between $t$ and $\min(8t,1)$. These bounds allow arbitrary dependence. Ten participants meet the upper-bound criterion, and four more fall between the two criteria. Exact calibration for the actual eight correlated routes would require their joint null distribution. Requiring all eight nominal probabilities to meet 0.05 tests the separate proposition that every route shows evidence. The table reports each rule separately. The sampling intervals treat participants as independent and apply to these task classifications. [Source null models](https://pmc-oa-opendata.s3.amazonaws.com/PMC13627759.1/PSYP-63-e70415-s001.zip)

## Independent check against the measured reference

For the observed-ECG unweighted variable-period route, each uniformly random delay is divided by its own heart period. Under the source null, the resulting angles are independent uniform angles on a circle, regardless of those period lengths. The same reduction applies to the anticipated unweighted variable-period route and to the unweighted fixed-frequency vibration control. Their null probabilities can be recovered from the released number of trials $n$ and mean resultant length $R$. The sum of the unit vectors has radius $r=nR$. Its characteristic function is $J_0(s)^n$. Integrating the two-dimensional radial inverse transform over the disk of radius $r$ gives the cumulative probability $r\int_0^\infty J_1(rs)J_0(s)^n\,ds$.

Numerical quadrature and a separate Fourier–Bessel expansion on a disk reproduced **all 273** analytic tail probabilities to seven decimal places. They agreed with the original 0.05 decisions for **all 91 participants on all three routes**. The largest absolute difference from a source Monte Carlo probability was **0.00201**. Every analytic value was within its simultaneous binomial interval. For the eight-route audit, the script also treated each released probability as an exceedance fraction from 100,000 simulations, checked the grid, and used the finite-simulation rank correction $(b+1)/100001$. Inverting binomial tails with simultaneous 95% coverage across the 672 screened cardiac probabilities left the four tabulated counts of 14, 10, 10, and 12 unchanged for the nominal union, Bonferroni union, unanimity and corrected observed pair, respectively. This calculation addresses sampling variation in the null simulations conditional on the participant data. [Authors’ scorer and null generator](https://pmc-oa-opendata.s3.amazonaws.com/PMC13627759.1/PSYP-63-e70415-s001.zip)

The external control delivered a regular vibration once per second and asked participants to synchronize the tone. In the 84 screened people the median absolute offset of the preferred phase from programmed synchrony was **65.1 ms** (interquartile range **44.8–80.5 ms**). Three were farther than 125 ms, half the spacing between the randomized starting positions. All 14 nominal cardiac positives were within that descriptive window on the vibration control. The reference is the programmed vibration phase. Actual acoustic and mechanical onset latencies were unmeasured. [External control protocol](https://pmc.ncbi.nlm.nih.gov/articles/PMC13627759/)

## Scope and prior work

This was an independent calculation on one demonstration cohort in a single session. The source authors report scoring alternatives and describe their cross-study comparison as descriptive. The effect of a per-person decision rule does not establish how many people in a population can sense their heartbeats. The archive contains summary values and two MATLAB scripts. It omits the referenced trial workbooks and joint null draws, limiting direct recalibration of the eight-route union, trial-level checks and held-out prediction. The 125 ms window is a task-geometry sensitivity check with no established perceptual cutoff.

The earlier Fantasia replay examines prospective firmware timing on independent, annotated ECG recordings. The present check uses the original participants’ measured choices and observed ECG periods. The two upstream same-card audit PRs concern a synthetic cue-fusion model. A search of the project’s claims, verified results, milestones, empirical track and Graveyard, the primary ECG and optical-PAT papers, tool repositories and literature found no matching participant classification audit. Both official prior-art runs returned zero strong hits. The local index was empty and four online sources returned errors, so coverage was partial. [Open card](https://unsolvedscience.org/problems/#BIO-10054) · [Upstream audit](https://github.com/Okidoki9903/unsolved-science/pull/3496) · [Prior timing replay](https://github.com/RickyDash/unsolved-science/tree/research/bio-10054-ecg-phase-scheduling)

## Reproduce

Run in a fresh Python 3.12 environment from this directory.

```sh
python -m pip install -r requirements.txt
python classify.py /tmp/pat-classification-source --fetch --out /tmp/pat-classification.json
cmp result.json /tmp/pat-classification.json
python crosscheck.py /tmp/pat-classification-source /tmp/pat-classification.json
```

The main script verifies both public source checksums. The independent check reads the original CSV, reconciles the printed cohort and column totals, implements full Holm step-down, inverts binomial tails, and computes the circular null probabilities using a separate series. Output contains aggregates and checksums.
