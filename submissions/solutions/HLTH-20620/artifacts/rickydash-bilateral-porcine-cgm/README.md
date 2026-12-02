# How much can retiming reconcile two subcutaneous glucose sensors in the same animal?

In 12 anesthetized pigs, two concurrently recording FreeStyle Libre sensors on opposite sides of the abdomen differed by 53.45 mg/dL on average. Even the best possible one-to-one reassignment of the recorded values within each challenge block left 53.11 mg/dL, or **99.36%** of the matched discrepancy. This result concerns the archived Libre signals obtained with the study's experimental reader. It is a preclinical control for the human CGMacros result. [Primary study and acquisition method](https://doi.org/10.1371/journal.pone.0205447) · [Public raw data](https://doi.org/10.5061/dryad.5m1m755) · [Human analysis in PR #3853](https://github.com/Okidoki9903/unsolved-science/pull/3853)

## Source and pairing

Åm and colleagues collected the bilateral subcutaneous series alongside four intraperitoneal sensors during intravenous glucose challenges. Their published analysis compared sensor dynamics at different anatomical sites using fitted models. Here we use the two subcutaneous device outputs at their original recorded times. We allow permutations within one recorded challenge block from one animal. The earlier human analysis allowed permutations within a wearer's day. The acquisition system polled approximately every 22 seconds, and the sensors refreshed their glucose values approximately once a minute. The authors report that they used the relayed sensor signals without additional calibration and describe possible differences from the proprietary handheld reader's temperature adjustment. This context matters for the size of the reported gaps. [Study methods and discussion](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0205447) · [Data dictionary and open archive](https://zenodo.org/records/4995630)

The protocol in this directory was written after inspecting the workbook structure and acquisition description and before computing agreement outcomes. In each minute we chose the sample closest to second 30 on each side, broke ties in favor of the earlier reading, and kept the pair if its timestamps were at most 25 seconds apart. We required 30 matched minutes per block. All 28 bilateral blocks qualified. The source had 17,329 subcutaneous relay readings, zero duplicate timestamps within side and block, and 514 readings outside 40–500 mg/dL. The primary paired set included 188 such pairs. The median absolute within-pair time separation was six seconds. The analysis uses the device values in the workbook's stated mg/dL units.

For each block let $A$ be the mean absolute difference between paired readings and $F$ the mean absolute difference after separately sorting the two retained vectors. The one-dimensional assignment identity makes $F$ the minimum under all one-to-one permutations. The absolute difference $B$ of the two block means satisfies $B\le F\le A$. Every block has equal weight within its animal and each animal has equal weight. The retained fraction is the ratio of the two weighted costs. [Assignment identity, original analysis](https://github.com/Okidoki9903/unsolved-science/pull/3853)

## Results

| Selection | Animals | Blocks | Paired minutes | Paired difference (mg/dL) | Reassignment floor (mg/dL) | Fraction retained |
|---|---:|---:|---:|---:|---:|---:|
| Primary | 12 | 28 | 3,169 | 53.45 | 53.11 | 99.36% |
| At most 10 seconds apart | 12 | 28 | 2,232 | 53.29 | 52.98 | 99.43% |
| At least 60 paired minutes | 12 | 27 | 3,113 | 53.42 | 53.08 | 99.36% |
| Both readings within 40–500 mg/dL | 12 | 28 | 2,981 | 55.78 | 55.44 | 99.39% |
| Clock windows shifted 15 seconds | 12 | 28 | 3,169 | 53.54 | 52.94 | 98.89% |
| Clock windows shifted 30 seconds | 12 | 28 | 3,181 | 53.42 | 53.04 | 99.30% |
| Clock windows shifted 45 seconds | 12 | 28 | 3,176 | 53.28 | 52.94 | 99.35% |

The block-mean difference alone gave a floor of 52.90 mg/dL. In 25 of 28 blocks the contemporaneous left-minus-right difference stayed on one side of zero throughout. The left value was consistently at least as high in 14 blocks, and consistently at most as high in 11. Omitting each animal in turn gave retained fractions from 99.17% to 100%. This range describes sensitivity to the 12 observed animals.

Nine animals had later eligible blocks after an initial training block. Applying just the median right-minus-left offset from the first block to the left sensor in the subsequent 16 blocks (1,533 paired minutes) reduced the paired discrepancy from 61.86 to 15.66 mg/dL. The reassignment floor fell from 61.38 to 14.41 mg/dL. This comparison shows within-session persistence of part of the sensor-to-sensor difference. The offset is a descriptive adjustment estimated separately for each animal.

## Scope

Both sensors measured interstitial glucose. A difference can reflect site, signal relay, calibration, or other device behavior. The comparison does not determine which sensor was closer to blood glucose. The permutation result preserves exactly the observations analyzed and their block membership. Lags that discard observations at the ends, fill gaps, apply smoothing, or change the values define other questions. The short anesthetized sessions give no estimate of agreement in human day-to-day use or of any treatment effect. The NIH archive and the human CGMacros cohort are separate sources. [Earlier human study](https://github.com/Okidoki9903/unsolved-science/pull/3853) · [NIH data audit](https://github.com/RickyDash/unsolved-science/commit/601a47239f4b30467d24777afad38686e599f8a8)

## Reproduce

Use Python 3.12, curl, and the pinned dependencies. From this directory run

```sh
python -m pip install -r requirements.txt
curl -fsSL 'https://zenodo.org/records/4995630/files/raw_data.zip?download=1' -o raw_data.zip
python analyze.py --input raw_data.zip --output replay.json
cmp replay.json results.json
python verify.py --input raw_data.zip --results replay.json
```

Both scripts check the source archive against SHA-256. Its MD5 also matches the Dryad file manifest. The primary implementation verifies each block's assignment optimum by integrating the difference of the empirical cumulative distributions and tests the identity against exhaustive small permutations. The independent verifier reads the raw Excel XML, ranks samples with SQLite window functions, reconstructs the matched population, and checks the equal-weight means, floor and directional counts. No raw spreadsheet or individual trace is redistributed. [Dryad file manifest](https://datadryad.org/api/v2/versions/22575/files) · [Preserved archive](https://zenodo.org/records/4995630)
