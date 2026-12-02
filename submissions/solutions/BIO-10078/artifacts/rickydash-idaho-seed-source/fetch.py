"""Extract the field variables used in the comparison from Peven's immutable Zenodo release."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

URL = "https://zenodo.org/api/records/11659544/files/springmother/springs-regeneration-V2.zip/content"
MD5 = "3b1887d92a436f2c8e578aea682adec6"
SHA256 = "b9cb63e5d91972983f985bc61a2314e4013d142e1dd3b6114498465e39b5d261"
TABLES = {
    "Sitedata_FINAL.csv": ("sites.csv", ["Spring_Name", "Fire_Names", "No_Burns", "Fire_Year",
                     "Years_Since_Fire", "Severity_sequence", "sev_1988", "sev_2000", "sev_2006", "Burn_Severity"]),
    "Transectdata_FINAL.csv": ("transects.csv", ["Spring_Name", "Transect_ID", "Transect_width_m",
                     "Average_dist_to_live_tree", "Distance_range_m", "Species", "Count", "Area_m2"]),
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--zip", type=Path, help="Read a previously downloaded copy of the Zenodo package")
    args = p.parse_args()
    if args.zip:
        data = args.zip.read_bytes()
    else:
        with urlopen(Request(URL, headers={"User-Agent":"Field-ecology-reproduction/1.0"}),timeout=35) as r:
            data = r.read()
    if hashlib.sha256(data).hexdigest() != SHA256 or hashlib.md5(data).hexdigest() != MD5:
        raise ValueError("The archive differs from the published V2 checksum.")
    args.out.mkdir(parents=True,exist_ok=True)
    with ZipFile(io.BytesIO(data)) as archive:
        for member,(dest,columns) in TABLES.items():
            path, = [n for n in archive.namelist() if n.endswith("/"+member)]
            with archive.open(path) as stream, (args.out/dest).open("w",newline="") as out:
                source=csv.DictReader(io.TextIOWrapper(stream,encoding="utf-8-sig",newline=""))
                writer=csv.DictWriter(out,columns,extrasaction="ignore",lineterminator="\n")
                writer.writeheader()
                writer.writerows(source)
            print(dest, hashlib.sha256((args.out/dest).read_bytes()).hexdigest())


if __name__=="__main__":
    main()
