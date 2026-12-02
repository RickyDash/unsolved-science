"""Retrieve the original Lamto workbook and verify its release bytes."""

import argparse
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen

URL = "https://silvafennica.fi/supp_files/article10617/S2.xls"
SHA256 = "3be58f102a297d6842502233c70f9dbb1a47b2b915f19f518bd3dd63cf1a05c5"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    out = parser.parse_args().out
    with urlopen(Request(URL, headers={"User-Agent": "Lamto-field-reproduction"}), timeout=45) as response:
        data = response.read()
    if len(data) != 211456 or hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Release size or SHA-256 differs")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(SHA256, len(data), out)


if __name__ == "__main__":
    main()
