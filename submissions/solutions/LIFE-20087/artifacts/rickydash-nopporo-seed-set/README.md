# Can bee emergence improve a later-year estimate of seed set?

At Nopporo Forest Park in Hokkaido, adding the observed delay between flowering and queen bee emergence lowered mean absolute error in annual natural seed set of *Corydalis ambigua* from **29.44 to 21.42 percentage points**. A linear calendar-year trend fitted to the same 13 earlier observations had the smallest error, **9.68 points**, in the five later years. The historical flowering and bee model underestimated seed set every test year.

## What this checks

The two earlier LIFE-20087 field analyses estimated first flowering in Colorado and in tundra control plots. Neither measured a reproductive outcome. This check uses a Japanese population monitored in two publications and asks whether bee timing adds predictive information for reproduction once flowering is observed. Upstream PR #44 proposes a habitat-conservation benchmark for the broad catalog problem. This is a narrower climate-monitoring comparison. [Colorado analysis](https://github.com/RickyDash/unsolved-science/tree/submit/life-20087-rickydash-rmbl-flowering-snowmelt) · [Tundra analysis](https://github.com/RickyDash/unsolved-science/tree/submit/life-20087-rickydash-itex-flowering-snowfree) · [Upstream audit](https://github.com/Okidoki9903/unsolved-science/pull/44)

Kudo and Ida published an association between phenological mismatch and reproduction across three populations. Their Appendix A reports the Nopporo annual records through 2012. Kudo and Cooper extended monitoring at this population to 2017 and analyzed the mismatch association in their full series, along with a snow-removal experiment. Here the original table fixes the training data. Five additional years in the extended archive are scored without refitting. The check uses only natural pollination in the monitoring series. It does not count the overlapping years as independent data. [2013 paper](https://doi.org/10.1890/12-2003.1) · [Original Appendix A, Table A1](https://esapubs.org/archive/ecol/E094/213/appendix-A.php) · [2019 paper](https://doi.org/10.1098/rspb.2019.0573) · [2019 Dryad archive](https://doi.org/10.5061/dryad.q4fm37m)

## Comparison

- Train on the 13 NFP years with an annual natural seed-set measurement in 1999–2012. Seed set is missing in 2004. Exclude the other two populations in the original table because the extended archive supplies new monitoring years only at Nopporo.
- Score the five additional years, 2013–2017, once each. The response is the archived annual natural seed-set rate. The study calculated mature seeds divided by total ovules per inflorescence. Equal year weighting avoids treating measured plants, flowers or ovules as independent years.
- Define bee delay as first detected bee day minus flowering onset. Positive values mean that flowers preceded bee detection. The two publications use opposite signs for their reported mismatch. Recompute the difference from dates and check it against the source sign. Use a fixed 365-day calendar for the month/day entries, consistent with the extended workbook.
- Fit ordinary least squares to annual rates with an intercept. Compare the same five test years for every model. Clip predictions to the physical interval from zero to one. Every prediction in this run already fell within this interval. The bee-dependent models require both phenological events to have been observed.
- Refit once with the overlapping observations as tabulated in the 2019 workbook, using the same cutoff. All available overlapping seed-set rates agree. The later archive moves first bee detection by one day in 2010 and flowering by two days in 2012. The primary fit preserves the originally published dates.

| Predictor available for the test year | Primary MAE in percentage points | MAE using revised training dates |
| --- | ---: | ---: |
| Historical mean | 25.25 | 25.25 |
| Year | **9.68** | **9.68** |
| Snowmelt | 28.54 | 28.54 |
| Flowering onset | 29.44 | 29.06 |
| Bee delay | 20.40 | 19.39 |
| Flowering onset and bee delay | 21.42 | 21.23 |
| Year and flowering onset | 19.55 | 18.77 |
| Year, flowering onset and bee delay | 12.84 | 11.07 |

Adding bee delay to flowering reduced the primary absolute error in four of five years. The mean improvement was 8.03 points. Removing any single test year gave improvements from 3.25 to 12.82 points. Restricting evaluation to 2014–2017, entirely after the 2013 article, gave 12.82 points. The average annual seed-set rate increased from 39.15% in training to 64.40% in the test period. Annual outcomes, predictions and signed errors summarized across years are in [results.json](results.json).

## Interpretation

Five subsequent observations from one continuing population provide a temporal test. They cannot establish spatial transfer, the stability of the year trend under further extrapolation, or the effect of changing bee emergence. The 2013 observation falls in the year the first article appeared. This is a retrospective check. Detection walks depend on weather and observation intervals. First detection can differ from actual emergence, and timing alone does not measure the abundance or effectiveness of visiting queens. The public monitoring table reports rounded rates, with no individual ovule denominators in the later-year summary. The fits use annual proportions and give conditional predictions. The experiment and its separate plants were excluded.

## Reproduce

Run these commands in this directory with Python 3.12. The ESA archive is linked for reproducibility. The Dryad dataset is CC0. Only code and derived results are distributed here.

```sh
python -m pip install -r requirements.txt
curl -fLsS 'https://esapubs.org/archive/ecol/E094/213/appendix-A.php' -o appendix.html
curl -fLsS 'https://datadryad.org/api/v2/versions/26523/download' -o kudo.zip
python seed_set.py appendix.html kudo.zip > rerun.json
cmp rerun.json results.json
```

The script verifies the SHA-256 of the original HTML and the workbook member inside Dryad version 26523. The Dryad file record supplies the independent MD5 `0241895296d0400be2a4a18daf1bce18`. Archive packaging can change without a change to the workbook. [Dryad file record](https://datadryad.org/api/v2/files/94287)
