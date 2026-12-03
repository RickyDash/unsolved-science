"""Rebuild the eligible height and fate records from the versioned Kruger archive."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

DATA_URL = "https://zenodo.org/api/records/23915836/files/data.zip/content"
DATA_SHA = "a09a2e582d2d334170f9b0a7a4115fdcac1587b951619df6f3390affb2dfa57e"
FIELDS = ["record", "fire", "landscape", "species", "height_m", "stem_persisted"]


def source_rows(archive, name):
    with archive.open("data/" + name + ".csv") as stream:
        return list(csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig")))


def extract(raw, output):
    if hashlib.sha256(raw).hexdigest() != DATA_SHA:
        raise ValueError("Source ZIP differs from the pinned Zenodo version.")
    with ZipFile(io.BytesIO(raw)) as archive:
        fire_rows = source_rows(archive, "pfe_and_lfe_fires")
        trees = source_rows(archive, "topkill_dataset_pfe_lfe_fireid")
    fires = {row["fireid"]: row for row in fire_rows}
    if len(fires) != len(fire_rows) or len({r[""] for r in trees}) != len(trees):
        raise ValueError("Duplicated source fire or observation ID.")
    result = []
    for row in trees:
        fire = fires[row["fireid"]]
        if row["FIRESEASON"] != fire["FIRESEASON"]:
            raise ValueError("Fire and tree records disagree on season.")
        if int(row["fireid"]) >= 1587 or fire["FIRESEASON"] != "DRY":
            continue
        if not 0.5 <= float(row["HT"]) <= 3.5:
            continue
        if row["killbin"] not in {"0", "1"}:
            raise ValueError("Missing or nonbinary recorded fate.")
        result.append([int(row[""]), int(row["fireid"]), fire["Location"],
                       row["SPECIES"], row["HT"], 1 - int(row["killbin"])])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(sorted(result))
    return len(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--zip", type=Path, help="Previously downloaded data.zip")
    args = parser.parse_args()
    if args.zip:
        data = args.zip.read_bytes()
    else:
        with urlopen(DATA_URL, timeout=60) as response:
            data = response.read()
    print(extract(data, args.output), "source records in the extended height range")
