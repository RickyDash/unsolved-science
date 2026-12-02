"""Download the checksum-pinned Oregon FIA ZIPs and preserve the columns used."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
from urllib.request import Request, urlopen
import zipfile

HERE = Path(__file__).resolve().parent
FIELDS = {
    "SURVEY": "CN ANN_INVENTORY",
    "PLOT": "CN SRV_CN PREV_PLT_CN STATECD UNITCD COUNTYCD PLOT MEASYEAR MEASMON MEASDAY PLOT_STATUS_CD QA_STATUS DESIGNCD MICROPLOT_LOC KINDCD REMPER",
    "COND": "PLT_CN CONDID COND_STATUS_CD STDORGCD FORTYPCD DSTRBCD1 DSTRBYR1 DSTRBCD2 DSTRBYR2 DSTRBCD3 DSTRBYR3 TRTCD1 TRTCD2 TRTCD3",
    "SUBPLOT": "CN PLT_CN PREV_SBP_CN SUBP SUBP_STATUS_CD SUBPCOND MICRCOND",
    "SUBP_COND": "PLT_CN SUBP CONDID SUBPCOND_PROP MICRCOND_PROP",
    "SEEDLING": "PLT_CN SUBP CONDID SPCD TREECOUNT_CALC",
}


def checksum(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def public_archive(folder, entry, download):
    path = folder / ("OR_" + entry["table"] + ".zip")
    if download and not path.exists():
        temp = path.with_suffix(".part")
        req = Request(entry["url"], headers={"User-Agent": "FIA-ecology-replay/1.0"})
        try:
            with urlopen(req, timeout=90) as data, temp.open("wb") as out:
                shutil.copyfileobj(data, out)
            if checksum(temp) != entry["sha256"]:
                raise ValueError("USDA source version changed: " + entry["table"])
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    if checksum(path) != entry["sha256"]:
        raise ValueError("Incorrect source ZIP: " + str(path))
    return path


def pack(folder, destination, download=False):
    folder.mkdir(parents=True, exist_ok=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    sources = json.loads((HERE / "sources.json").read_text())
    temp = destination.with_name(destination.name + ".part")
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED) as output:
            for entry in sources:
                table = entry["table"]
                path = public_archive(folder, entry, download)
                member = zipfile.ZipInfo(table + ".csv", (1980, 1, 1, 0, 0, 0))
                member.compress_type = zipfile.ZIP_DEFLATED
                with zipfile.ZipFile(path) as archive, output.open(member, "w") as sink:
                    csvname, = [n for n in archive.namelist() if n.lower().endswith(".csv")]
                    with archive.open(csvname) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as source:
                        reader = csv.reader(source)
                        header = next(reader)
                        fields = FIELDS[table].split()
                        indices = [header.index(k) for k in fields]
                        with io.TextIOWrapper(sink, encoding="utf-8", newline="") as text:
                            writer = csv.writer(text, lineterminator="\n")
                            writer.writerow(fields)
                            for row in reader:
                                writer.writerow([row[i] for i in indices])
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    pack(args.raw_dir, args.out, args.download)
