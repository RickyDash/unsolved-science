"""Fetch and verify the two public Losso et al. source files."""
import argparse
import hashlib
from pathlib import Path
from urllib.request import Request, urlopen

SOURCES = {
    "losso-table.docx": (
        "https://pmc-oa-opendata.s3.amazonaws.com/PMC9751299.1/41598_2022_24833_MOESM1_ESM.docx",
        "c47d1f5bf6fab3896302f6793797577fd20342cd721ab2739f5f423e3e033810",
    ),
    "losso-article.xml": (
        "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC9751299/fullTextXML",
        "96dc37b0db1d86e5d2533f1f9388ad358a69dfc334b3bafb78da1d41bb5b4ed8",
    ),
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    target = parser.parse_args().directory
    target.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in SOURCES.items():
        with urlopen(Request(url, headers={"User-Agent": "field-ecology-repro/1.0"}), timeout=35) as response:
            raw = response.read()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != expected:
            raise ValueError(f"{name} changed: SHA-256 {digest}")
        (target / name).write_bytes(raw)
        print(name, len(raw), digest)
