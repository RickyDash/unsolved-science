"""Fetch the pinned Cecala et al. watermelon workbook and verify the release checksums."""

import argparse
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen

URL = "https://zenodo.org/api/records/5005636/files/watermelon.data.xlsx/content"
SHA256 = "f4a5cae6d02005616eeb9c0df76496c8530496a054e2eb6b116ffc9e19bda314"
MD5 = "a554e9cdd6883ecbb6a5ea92ca526e2d"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("input/watermelon.data.xlsx"))
    args = p.parse_args()
    req = Request(URL, headers={"User-Agent": "Field-ecology-reproduction/1.0"})
    with urlopen(req, timeout=45) as response:
        if response.status != 200:
            raise ValueError(f"Workbook returned HTTP {response.status}")
        data = response.read()
    if (
        len(data) != 53128
        or hashlib.sha256(data).hexdigest() != SHA256
        or hashlib.md5(data).hexdigest() != MD5
    ):
        raise ValueError("Unexpected bytes for the pinned field workbook")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print(len(data), SHA256)


if __name__ == "__main__":
    main()
