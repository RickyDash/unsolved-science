# AndroidAPS public sensor-source census, incomplete

The Open Humans AndroidAPS Uploader project is a separate data source from the completed Nightscout check in PR #3853. Its newer glucose table includes an explicit sensor-source enumeration and a timestamp. The older table encodes NONE, PUMP, NIGHTSCOUT or USER in the source field. Those four legacy codes cannot identify glucose-monitor hardware. [Public project and files](https://www.openhumans.org/api/public/project/396/datafiles/) · [Native glucose table export](https://github.com/nightscout/AndroidAPS/blob/9c8787bc00cd6c82cdd8bce87135f9073fd05c6f/plugins/sync/src/androidMain/kotlin/app/aaps/plugins/sync/openhumans/OpenHumansUploaderPlugin.kt#L415) · [Legacy source definitions](https://github.com/nightscout/AndroidAPS/blob/194549adc488c40b01f97b9ce8bc9c0b93586933/core/src/main/java/info/nightscout/androidaps/db/Source.java) · [Completed Nightscout check](https://github.com/Okidoki9903/unsolved-science/pull/3853)

The retrieved API pages contained 2,055 entries and only 1,956 distinct public file IDs. The repeated entries included 47 tagged as GlucoseValues. Deduplication left 961 observed GlucoseValues archives, 925 legacy BgReadings files and 70 other files. The API's reported total exceeds the observed unique inventory by 99 files of undetermined type.

Of the 961 identified native glucose archives, **697** were fetched, matched to the uploader's MD5, opened successfully and checked for valid timestamped records in the 40–400 mg/dL analysis range. They cover four public donors. Each donor contributed one identifiable manufacturer family in the checked subset, three Dexcom and one Libre. Some records had an unknown source. The two observed Libre tokens identify alternate upload routes for Libre 1. The Dexcom tokens identify G6 or a combined G5/G6 source. These distinctions cannot establish two simultaneously worn sensors. [AAPS sensor classification](https://github.com/nightscout/AndroidAPS/blob/9c8787bc00cd6c82cdd8bce87135f9073fd05c6f/core/data/src/commonMain/kotlin/app/aaps/core/data/model/SourceSensor.kt)

A bounded retry downloaded three more files after the first interruption. The storage endpoint again returned HTTP 503. **264 observed archives remain**, along with the API inventory discrepancy. There is no whole-dataset conclusion or upstream scientific submission for this screen. No usernames, glucose values or participant timestamps are included in the checkpoint. The manifest records uploader digests for both subsets and the combined SHA-256 of the checked archive digests.

Use Python 3.11 or later and curl. The cache records each downloaded archive's checksum and the eligible glucose-source names. These commands are run from the directory containing this report.

~~~sh
python census.py --selection checked --cache ./census-cache
python census.py --selection pending --cache ./census-cache
python census.py --selection all --cache ./census-cache
~~~

The first command reproduces the frozen subset and checks it against the saved result. The second checks the 264 known pending digests. The third asks for the full current project and requires its distinct file count to match the API count. If either source changes or files cease to be public, the code flags the affected scope. A saved public catalog envelope containing `count` and `results` can be supplied with `--catalog` to replay the exact listing. A donor with two credible source families would next need a timestamp overlap and the pairing checks in PR #3853. [Aggregate checkpoint and archive hashes](./checkpoint.json) · [Runnable census](./census.py)
