"""Download the published later scatterplot and earlier workbooks with their original hashes."""

import argparse
import hashlib
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

DRYAD_MIRROR = "https://zenodo.org/api/records/4983984/files/"
OA = "https://pmc-oa-opendata.s3.amazonaws.com/PMC13640499.1/"
SOURCES = [
    (
        "ECY-107-e70546-s001.pdf",
        OA + "ECY-107-e70546-s001.pdf",
        "4ee712195b1ec23173d10eaa220e63e37dcefca37d8762affe7d0dd687784d70",
    ),
    (
        "extensive-1999.xlsx",
        DRYAD_MIRROR + quote("YNP 1999 Extensive Data Dryad.xlsx") + "/content",
        "eb8bda298ffbe7bcc871f839cf779af178fe23e1f4ebc573e8c43cc2c109a343",
    ),
    (
        "extensive-2012.xlsx",
        DRYAD_MIRROR + quote("YNP 2012 Extensive Data Dryad.xlsx") + "/content",
        "9b9975c11fa3ca0be8b576e5f8286d5816e32a80945e748ac52fb3d861e780cd",
    ),
    (
        "earlier-codebook.pdf",
        DRYAD_MIRROR + quote("README_for_YNP 2012 Extensive Data Dryad.pdf") + "/content",
        "5adec9c134e48189b08586b01ff0505bf663ed32c661ee2e6212074aece4201c",
    ),
]


def fetch(directory):
    checked = {}
    for name, url, digest in SOURCES:
        with urlopen(
            Request(url, headers={"User-Agent": "Yellowstone-field-replay"}), timeout=40
        ) as response:
            raw = response.read()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Source checksum changed: " + name)
        checked[name] = raw
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in checked.items():
        (directory / name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    fetch(parser.parse_args().directory)
