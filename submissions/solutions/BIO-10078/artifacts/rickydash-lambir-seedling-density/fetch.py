"""Fetch the published CC0 Lambir workbook and codebook, checking the Dryad hashes."""

import argparse
import gzip
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen


RECORD = "https://zenodo.org/api/records/7374929/files/"
SOURCES = [
    (
        "Segnitz_2021_EcoEvo_DataDryad_30NOV21.xlsx",
        "seedlings.xlsx",
        "c9757f4c74369f4df34eac51f4dd32814413e5f8c44651cdd799b0d1b6c7768d",
    ),
    (
        "Segnitz_2021_EcoEvo_DataDryad_30NOV21_README.csv",
        "codebook.csv.gz",
        "64607d26b0c7a912aef1865bd72e8d6a497ea810681c7022272b139975e110b2",
    ),
]


def fetch(output):
    files = {}
    for original, dest, digest in SOURCES:
        request = Request(
            RECORD + original + "/content", headers={"User-Agent": "Lambir-field-data-replay"}
        )
        with urlopen(request, timeout=45) as response:
            raw = response.read()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Archive checksum mismatch for {original}")
        files[dest] = gzip.compress(raw, mtime=0) if dest.endswith(".gz") else raw
    output.mkdir(parents=True, exist_ok=True)
    for name, contents in files.items():
        (output / name).write_bytes(contents)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    fetch(parser.parse_args().output)
