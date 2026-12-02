"""Retrieve the three CC0 files from the published Movebank record."""

import argparse
import gzip
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen


BASE = "https://datarepository.movebank.org/server/api/core/bitstreams"
SOURCES = {
    "events.csv": (
        "7ee5e326-944d-45c0-b73a-615376283a19",
        "ab4308fb3b2d1e042dc94a5e0508dd5003227124ee7dd9ebc9c691d463b77244",
    ),
    "reference.csv": (
        "c7e4b0fa-6c0b-42ee-843f-6a3551d803da",
        "03bd79d8b9bf328f94ab6b7176d88a96a198099ea088c1be24b1b560bf6cf09e",
    ),
    "archive-readme.txt": (
        "b8790ab3-f443-4a5a-9078-ef99bf151540",
        "d6991c869cdbe5802a7313322f1aa3a1aca7e18cf54032c04fcb45ae2c6c2c9b",
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outdir", type=Path)
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    for name, (uuid, checksum) in SOURCES.items():
        req = Request(f"{BASE}/{uuid}/content", headers={"User-Agent": "Field-ecology-archive/1.0"})
        with urlopen(req, timeout=45) as response:
            raw = response.read()
        if hashlib.sha256(raw).hexdigest() != checksum:
            raise ValueError(f"Source checksum differs for {name}")
        if name.endswith(".csv"):
            (args.outdir / (name + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
        else:
            (args.outdir / name).write_bytes(raw)
        print(f"{name}  {len(raw)} bytes  {checksum}")


if __name__ == "__main__":
    main()
