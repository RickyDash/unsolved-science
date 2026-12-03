# Do a stand's tallest aspens forecast tall stems on its survey belt?

Among northern Yellowstone stands with no young aspen over 200 cm on a fixed 20 m² belt in 2007, the belt contained one five years later in **6 of 9 stands** with a tall stem in the stand-wide survey and **7 of 50** without one. The corresponding counts for 2012–2017 were **14 of 27** and **5 of 33** remeasured stands. However, the survey belts in the two groups differed at the outset. Comparing belts in the same starting height range reduced the risk differences from **52.7 to 4.4 percentage points** and from **36.7 to 11.5 points**, respectively. [Source study](https://doi.org/10.1111/ele.13915) · [Field archive](https://doi.org/10.5061/dryad.2z34tmpnj)

## How the forecast was defined

Field researchers have proposed that some of the tallest young aspens may signal recovery before the rest of a stand shows it. Brice, Larsen and MacNulty compared the height and browsing trends obtained by measuring the five tallest stems across a stand and by surveying all young stems in a permanent, randomly located 1 × 20 m belt. A subsequent published exchange discussed the use of these indicators and the differences between sampling frames. This analysis tests a dated, stand-level forecast on BIO-10078. The five tallest stems supply the starting signal. A separate belt census five growing seasons later supplies the outcome. [Published comment](https://doi.org/10.1111/ele.14353) · [Published response](https://doi.org/10.1111/ele.14344) · [Related study](https://doi.org/10.1016/j.fooweb.2023.e00276) · [Registered analysis](https://github.com/RickyDash/unsolved-science/blob/5a091d16a9063aac097e325e6e02f6cd553cf765/research-handoff/checks/yellowstone-aspen-leading-edge-plan.md)

The primary comparison required five measured stand-wide stems and an observed belt with no stem over 200 cm at baseline. The archive includes young stems through 600 cm in height. A signal-positive stand had at least one of its five tallest stems strictly above 200 cm. An observed empty belt could enter the comparison or be a negative outcome. A missing follow-up is unknown. We treated the one belt with conflicting measured and stemless records as unknown in the primary analysis. The two windows share some stands and are reported separately.

| Five-year window | Signal-positive belts with a later tall stem | Signal-negative belts with a later tall stem | Difference in percentage points | 95% interval | Missing-outcome bounds |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2007–2012 | 6/9 (66.7%) | 7/50 (14.0%) | +52.7 | +19.1 to +75.1 | +52.7 to +52.7 |
| 2012–2017 | 14/27 (51.9%) | 5/33 (15.2%) | +36.7 | +12.9 to +56.1 | +1.7 to +55.6 |

The Newcombe 95% intervals summarize unweighted stand-level sampling uncertainty among observed follow-ups, treating stands within a window as independent. The last column instead uses the entire eligible baseline roster and allows every missing outcome to take either value. All 59 eligible stands were remeasured in the first window. In the later window 13 of 40 signal-positive and 9 of 42 signal-negative stands lacked a usable five-year outcome. The study design supplies neither landscape sampling weights nor an adjustment for spatial correlation.

## What the baseline belt already showed

We stratified the eligible stands by the maximum height already on the belt. Within each stratum we compared the two signal groups, then averaged the differences using the number of remeasured stands in strata with both groups. A table entry gives the number of belts with the five-year outcome over the number followed.

| Baseline belt maximum | 2007 signal positive | 2007 signal negative | 2012 signal positive | 2012 signal negative |
| --- | ---: | ---: | ---: | ---: |
| Explicitly empty | 0/0 | 0/3 | 0/1 | 0/3 |
| 1–100 cm | 0/1 | 2/35 | 0/2 | 0/17 |
| 101–150 cm | 2/4 | 3/9 | 7/16 | 2/9 |
| 151–200 cm | 4/4 | 2/3 | 7/8 | 3/4 |

The standardized differences were **+4.36 points** over 56 of 59 remeasured stands in the first window and **+11.47 points** over all 60 in the later window. In the first window, only one signal-positive stand was available in the most numerous class, 1–100 cm. The standardized comparisons are therefore sensitive to very small cells. Height differences within classes, starting stem density and differences among habitats remain possible explanations.

## Alternative definitions and interpretation

A stem over 300 cm later appeared on 4/9 versus 1/50 belts in the first window and 4/27 versus 1/33 in the second. A belt with a mean young-stem height above 200 cm was much rarer, occurring on 1/9 versus 1/50 and 1/27 versus 0/33. The data thus give considerably more examples of one tall stem on the belt than of a tall average stem. Inclusive 200 cm thresholds gave the same primary risk differences in these two windows. Allowing stand-wide censuses with one to five recorded stems gave +53.5 and +38.0 points. Using measured stems for the one internally conflicting belt left the two primary estimates unchanged.

These results concern later detection inside the measured strip. The designs cannot distinguish growth of a particular stem, spatial spread from an initial tall stem, or survival into the adult overstory. Thresholds do not identify a causal change in browsing. Stand environment, browsing history, tree density and baseline belt heights can influence both surveys. The forest plots were selected from a historical stand inventory and were observed in one park during a particular decade. The newer, partly overlapping Yellowstone dataset examines elk density and predator-risk models and does not supply an independent landscape replication of this contrast. [Later study](https://doi.org/10.1002/ecm.1627)

## Reproduction and versions

The public release 7 CSV and its README were each downloaded twice from the Zenodo mirror and checked against Dryad's published SHA-256. Release 12 was reconstructed from release 7 by writing NA into the two previously blank fields on each of 169 stemless records. Its full bytes match Dryad's published release 12 SHA-256. The archived measured heights agree across releases. The file contains 18,623 measured stems and 169 stemless markers. Twelve markers and four measured stems share plot 109 in 2017. The conflict is reported rather than counted as twelve additional empty plots. [Release 7 file listing](https://datadryad.org/api/v2/versions/148096/files) · [Release 12 file listing](https://datadryad.org/api/v2/versions/265290/files) · [Public mirror](https://zenodo.org/records/5646378)

The primary implementation reads release 12. An independent NumPy reader and SQLite census join use release 7 and recover all 141 eligible stand-window records from 101 distinct stands, all 119 observed endpoints, the four settings in each window, both additional outcomes and every height-class comparison. Run these commands from the artifact directory.

```sh
python -m pip install -r requirements.txt
python verify_sources.py input/Aspen_Data_v7.csv.gz input/Aspen_Data_v12.csv.gz
python analyze.py input/Aspen_Data_v12.csv.gz /tmp/aspen-leading-edge
python independent.py input/Aspen_Data_v7.csv.gz /tmp/aspen-leading-edge /tmp/aspen-leading-edge/independent.json
diff -r results /tmp/aspen-leading-edge
python -B check_prospective.py
```

## Separately registered future trial

In at least four new landscapes, predict that the matched probability difference for a belt gaining a stem over 200 cm will be **at least ten percentage points**. Register at least ten pairs per landscape, one stand of each signal status per pair, matched on starting belt-height class before the later census. Revisit all belts exactly five growing seasons later. Average the paired differences within each landscape and weight landscapes equally. A complete result below ten points falsifies this quantitative prediction. Missing follow-up or inadequate matching leaves the trial inconclusive. The two archival windows cannot confirm the new-landscape prediction.

The roster CSV uses `landscape,stand,pair,baseline_year,belt_n,belt_max_cm,stand_top_n,stand_top_max_cm`. Use five measured stand-wide stems, and leave the maximum empty for an explicitly empty belt. The follow-up CSV uses `landscape,stand,year,complete,belt_n,belt_max_cm`. Use `complete=1` only for a completed belt census. Preserve field records of stand boundaries, belt location, individual measurements and the registered stand frame. The command `python prospective.py roster.csv assessments.csv` scores the new field trial.
