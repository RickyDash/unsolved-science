"""Rebuild the USW00013743 February–May extract from the pinned NOAA releases."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import subprocess
from pathlib import Path

STATION = "USW00013743"
COLUMNS = ["ID", "DATE", "ELEMENT", "DATA_VALUE", "M_FLAG", "Q_FLAG", "S_FLAG", "OBS_TIME"]

def build(cache, output, download=False):
    import duckdb
    sources = json.loads((Path(__file__).resolve().parent / "input" / "weather-objects.json").read_bytes())
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    with duckdb.connect(":memory:") as db:
        for source in sources:
            target = cache / source["name"]
            if download and not target.exists():
                subprocess.run(["curl", "-fsSL", "--retry", "2", "--max-time", "90", source["url"],
                                "-o", str(target)], check=True)
            if hashlib.sha256(target.read_bytes()).hexdigest() != source["sha256"]:
                raise ValueError(f"NOAA source revision mismatch for {target.name}")
            if source["role"] == "station":
                with target.open(newline="") as f:
                    rows.extend(row for row in csv.DictReader(f) if row["ID"] == STATION
                                and row["ELEMENT"] in ("TMIN", "TMAX") and "2004" <= row["DATE"][:4] <= "2024"
                                and "02" <= row["DATE"][4:6] <= "05")
            else:
                yr, element = source["role"].split("-")
                records = db.execute("""
                    SELECT ID, DATE, DATA_VALUE, M_FLAG, Q_FLAG, S_FLAG, OBS_TIME
                    FROM read_parquet(?) WHERE ID=? AND DATE BETWEEN ? AND ?
                """, [str(target), STATION, yr+"0201", yr+"0531"]).fetchall()
                for sid, date, value, m, q, s, time in records:
                    rows.append(dict(zip(COLUMNS, (sid, date, element, str(value), m or "", q or "", s or "", time or ""))))
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(rows, key=lambda r: (r["DATE"], r["ELEMENT"])))
    output.write_bytes(gzip.compress(stream.getvalue().encode(),mtime=0))
    return len(rows)

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--download",action="store_true")
    a=p.parse_args()
    print("Selected NOAA rows",build(a.cache,a.output,a.download))
