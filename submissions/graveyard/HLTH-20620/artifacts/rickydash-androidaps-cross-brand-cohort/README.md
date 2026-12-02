# Can the public AndroidAPS archive supply two donors with cross-brand glucose pairs?

**At most one public donor account can contribute such pairs.** This is an upper bound for the Open Humans AndroidAPS Uploader snapshot examined on 2 December 2026. It applies to valid, dated records whose native `sourceSensor` field identifies the monitor family. It rules out a two-donor cross-brand replication using this table alone. The original agreement analysis and its separate Nightscout replication used different data. [AndroidAPS project](https://www.openhumans.org/activity/androidaps-uploader/) · [Original agreement analysis and Nightscout replication](https://github.com/Okidoki9903/unsolved-science/pull/3853)

## Catalog and bound

The single-page public API response reported 2,055 files and returned 2,055 distinct file IDs and 2,055 distinct uploader MD5s. It contained 961 files tagged `GlucoseValues`, 1,024 tagged `BgReadings`, and 70 with neither tag. No file had both tags. The earlier paginated checkpoint missed 99 distinct files. All 99 belong to the legacy category. The native uploader writes a source-sensor field into the glucose table. The legacy source codes distinguish NONE, PUMP, NIGHTSCOUT, and USER. Those codes do not identify a monitor manufacturer. [Single-page catalog](https://www.openhumans.org/api/public/project/396/datafiles/?limit=2100) · [Native exporter](https://github.com/nightscout/AndroidAPS/blob/9c8787bc00cd6c82cdd8bce87135f9073fd05c6f/plugins/sync/src/androidMain/kotlin/app/aaps/plugins/sync/openhumans/OpenHumansUploaderPlugin.kt#L415) · [Legacy source codes](https://github.com/nightscout/AndroidAPS/blob/194549adc488c40b01f97b9ce8bc9c0b93586933/core/src/main/java/info/nightscout/androidaps/db/Source.java) · [Earlier checkpoint](https://github.com/RickyDash/unsolved-science/blob/876af128adf8bc9f637ff69188cbf77062bfb7e9/research-checkpoints/2026-12-02-androidaps/README.md)

Grouping the 961 native files by public donor account, across installations, gives the following exhaustive partition.

| Native archives in account | Archives used in proof | Identifiable families among eligible records |
| ---: | ---: | --- |
| 47 | 47 | Dexcom |
| 80 | 80 | Libre |
| 144 | 144 | Dexcom |
| 690 | 0 | Unrestricted in the proof |

For a donor to supply even one time-matched cross-brand pair, its eligible records must contain two different identifiable families somewhere in the union of its archives. The three complete rows each contain one. Assigning every conceivable family and timestamp to the fourth row can add at most one donor. This proves the bound before choosing a time tolerance, pairing rule, or discrepancy measure. It does not establish that the fourth donor has a pair. [Aggregate evidence and fingerprints](./certificate.json)

## What the labels establish

We used the eligibility window from the earlier screen. A row must have a true validity flag (default true when absent), an integer Unix timestamp in milliseconds from 2000-01-01 inclusive through 2040-01-01 exclusive, a glucose value in the inclusive range 40–400 mg/dL, and a string source label. Each family reported in the table has at least one eligible reading. The eligible labels in the three complete rows are `DEXCOM_G6_G5_NATIVE_XDRIP`, `LIBRE_1_LIMITTER`, `LIBRE_1_TOMATO`, and `UNKNOWN`. The two Libre labels describe upload routes for Libre 1. The combined Dexcom label cannot establish which individual sensor was worn. Unknown records cannot certify a second brand. The conclusion is about identifiable labels, not the hardware a person may actually have worn. [Uploader sensor definitions and route aliases](https://github.com/nightscout/AndroidAPS/blob/9c8787bc00cd6c82cdd8bce87135f9073fd05c6f/core/data/src/commonMain/kotlin/app/aaps/core/data/model/SourceSensor.kt)

Two independent local projections of the same public archives agreed on every source set and archive SHA-256 for the 271 files. A separate SQL grouping of the timestamp projection gave one identifiable family in each complete account. It also found one family in 428 of the fourth account's 690 files. A bounded storage retry returned HTTP 503. The remaining 262 files influence whether the fourth account qualifies, but cannot increase the bound beyond one. Same-brand dual wear, sensor serial numbers obtained elsewhere, legacy provenance recovered from outside the table, other projects, and clinical accuracy are outside this test. No glucose readings, timestamps, donor IDs, or installation IDs are included in this submission.

## Reproduce

Run from this directory with Python 3.10 or later. The offline check derives the bound from the frozen per-account source-set counts. Source replay needs curl and public access to the catalog and 271 archives. It compares the full file partition, donor grouping, and the SHA-256 fingerprints of archive digests and observed labels to the frozen certificate.

```sh
python audit.py
python audit.py --replay --cache ./androidaps-cache
```

With a previously saved complete API response, use `python audit.py --replay --catalog catalog.json --cache ./androidaps-cache`. The cache format is compatible with the earlier checkpoint. A cache entry contains only an archive digest and the distinct eligible source names. A changed catalog, an unfamiliar eligible label, or a failed download interrupts replay. The offline certificate verifies the counting argument while re-extraction from the source checks its empirical premises. [Runnable audit](./audit.py)
