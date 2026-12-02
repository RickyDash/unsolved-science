# Can repeated Manchester glucose timestamps identify a second monitor?

T1D-UOM v1.0.3 contains 356,146 readings in 17 participant glucose files. Each file has the two columns `bg_ts` and `value` (mmol/L). The study incorporated LibreView, Dexcom and Medtronic data across the cohort. A participant's released glucose file supplies neither a monitor identifier nor a second labeled reading. Matching a file against itself would produce 15,919 unordered row pairs at identical recorded minutes, 15,659 of them exact ties. Those ties cannot estimate agreement between monitors. [Study methods](https://www.nature.com/articles/s41597-025-05695-1) · [Versioned release](https://doi.org/10.5281/zenodo.15806142)

## What the timestamps encode

The release README specifies `MM/DD/YYYY HH:MM:SS`. All 356,146 strings instead have minute precision and parse as `DD/MM/YYYY HH:MM`. Each of the 17 files contains dates with a first component greater than 12. The authors' preprocessing notebook independently specifies `dayfirst=True` for glucose. A strict parser requiring the documented seconds rejects every row. If it permits minute precision but keeps month-first order, its outcomes are as follows. [Release README](https://github.com/sharpic/ManchesterCSCoordinatedDiabetesStudy/blob/fdbd74f2dd397b15cd8bf66a3abaaec71c413610/README.md#L99-L104) · [Authors' preprocessing notebook](https://github.com/sharpic/ManchesterCSCoordinatedDiabetesStudy/blob/fdbd74f2dd397b15cd8bf66a3abaaec71c413610/Glucose%20Data%20Preprocessing%20for%20PPGR%20Analysis/Preprocessing.ipynb)

| Month-first interpretation | Rows |
| --- | ---: |
| Impossible date | 211,951 |
| Valid but different calendar date | 131,614 |
| Same calendar date | 12,581 |

## What a within-minute match would count

Group by participant file and recorded wall-clock minute. Preserve every raw row and compare glucose values as exact decimals. The following table accounts for every one of the 340,231 distinct participant-minutes. [Machine-readable counts](results.json)

| Raw rows in a minute | Distinct glucose values | Participant-minutes |
| ---: | ---: | ---: |
| 1 | 1 | 324,320 |
| 2 | 1 | 15,658 |
| 2 | 2 | 249 |
| 3 | 2 | 1 |
| 3 | 3 | 3 |

There are 15,911 repeated minutes and 15,915 rows beyond the first per minute. Four participant files account for all 253 minutes with conflicting glucose values. Enumerating every unordered pair gives 260 unequal and 15,659 equal pairs. The resulting 98.37% tie fraction describes a self-join of rows. The release does not say which two devices, if any, generated a particular pair.

Suppose each of two devices contributed at most one value per recorded minute. Even after collapsing equal values within a minute, this model permits at most two distinct values. Three minutes contain three distinct values apiece, which rules out that simple reconstruction. The count alone does not identify why values repeat. Minute precision, multiple readings from one device, or additional source information could change the reconstruction. A test of timing-adjusted agreement would require two identifiable streams with their reading times. Physical dual wear and clinical accuracy are outside the inference.

## Reproduce

Run from this directory with Python 3 and its standard library. Each command downloads the pinned 6,546,383-byte release and checks its SHA-256. To replay a local copy, add `--archive /path/to/release.zip` to either command. The Python engine parses both dates with `datetime`, compares `Decimal` values and enumerates unordered pairs. The SQLite engine independently validates calendar dates, groups canonical decimal text and counts pairs from multiplicities. Neither engine emits participant identifiers or individual readings.

```sh
python3 audit.py --engine python > /tmp/manchester-python.json
python3 audit.py --engine sqlite > /tmp/manchester-sqlite.json
diff -u results.json /tmp/manchester-python.json
diff -u results.json /tmp/manchester-sqlite.json
```

The archive is licensed CC BY 4.0. Its published MD5 is `67240794fab92e7c8b34d3f6aab3fbf4`. The checked SHA-256 is `ceb8f69025e44a21ad93f7ef559735e27c6d4acd14f88b3edfbc2519e33a41ca`. The prior independent Open Humans analysis used sensor labels to form timestamped pairs in one account. This audit concerns a different 17-person release and the identifiability of its streams. [Zenodo record and author attribution](https://zenodo.org/records/15806142) · [Original HLTH-20620 PR](https://github.com/Okidoki9903/unsolved-science/pull/3853)
