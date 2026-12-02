"""Download the three public products and preserve only the selected original columns."""
import argparse
import csv
from datetime import date, datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
SENSORS = ("c3", "b2", "c2", "e3", "f3", "f2")
FIELDS = {
    "above": ["datetime", "par.29"],
    "under": ["datetime"] + [f"par_{s}_ave" for s in SENSORS],
    "camera": ["date", "image_count", "gcc_90", "snow_flag", "outlierflag_gcc_90"],
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract(kind, path):
    buffer = io.StringIO(newline="")
    cols = FIELDS[kind]
    out = csv.writer(buffer, lineterminator="\n")
    out.writerow(cols)
    count = 0
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(line for line in stream if not line.startswith("#"))
        if not set(cols).issubset(rows.fieldnames):
            raise ValueError(f"Unexpected fields for {kind}: {rows.fieldnames}")
        for row in rows:
            key = row[cols[0]]
            if not "2015" <= key[:4] <= "2023":
                continue
            day = date.fromisoformat(key[:10]).timetuple().tm_yday
            if not 88 <= day <= 212:
                continue
            if kind != "camera" and not ("09" <= key[11:13] <= "15" and key[14:16] in ("00", "30")):
                continue
            if key in seen:
                raise ValueError(f"Duplicate {kind} source timestamp {key}")
            seen.add(key)
            out.writerow([row[c] for c in cols])
            count += 1
    return buffer.getvalue().encode(), count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sources", type=Path, default=HERE / "sources.json")
    parser.add_argument("--existing", action="store_true", help="Use the raw directory without downloading")
    args = parser.parse_args()
    args.raw.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    specs = json.loads(args.sources.read_text())
    for kind, spec in specs.items():
        raw = args.raw / (kind + ".csv")
        if not args.existing:
            request = Request(spec["url"], headers={"User-Agent": "Field-ecology-prior-art/1.0"})
            tmp = raw.with_suffix(".part")
            with urlopen(request, timeout=90) as response, tmp.open("wb") as dest:
                if response.status != 200:
                    raise RuntimeError(f"{kind}: expected full download, HTTP {response.status}")
                shutil.copyfileobj(response, dest)
            tmp.replace(raw)
        content, rows = extract(kind, raw)
        hash_content = hashlib.sha256(content).hexdigest()
        if spec.get("selected_sha256", hash_content) != hash_content:
            raise ValueError(f"The selected observations have changed for {kind}")
        # Fix gzip MTIME and OS header for portable byte-identical snapshots.
        b = io.BytesIO()
        with gzip.GzipFile(filename="", fileobj=b, mode="wb", mtime=0) as out:
            out.write(content)
        (args.out / (kind + ".csv.gz")).write_bytes(b.getvalue())
        raw_hash = digest(raw)
        if "raw_sha256" in spec and raw_hash != spec["raw_sha256"]:
            print(f"{kind}: full public product has changed; selected source records match.")
        spec.update(raw_sha256=raw_hash, raw_bytes=raw.stat().st_size, rows=rows,
                    selected_sha256=hash_content)
        print(kind, rows, raw.stat().st_size, hash_content, flush=True)
    (args.out / "download-record.json").write_text(json.dumps({
        "retrieved_utc":datetime.now(timezone.utc).isoformat(),"sources":specs
    },indent=2, ensure_ascii=False)+"\n")


if __name__ == "__main__":
    main()
