"""Download only the label files named by the pinned PhysioNet manifest."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
import time
from urllib.request import urlopen

ROOT = "https://physionet.org/files/bidsleep-dataset/1.0.1/"
MANIFEST_SHA = "13333dff4d4640167435188bc6019c1782684b96d09838cb7e7b3ad005a51460"
MANIFEST = "SHA256SUMS.txt"


def verified_file(directory, relative, expected, fetch):
    path = directory / relative
    if path.is_file() and sha256(path.read_bytes()).hexdigest() == expected:
        return path
    if not fetch:
        raise ValueError(f"Missing or incorrect file: {relative}. Run with --fetch.")
    for attempt in range(4):
        try:
            with urlopen(ROOT + relative, timeout=35) as response:
                data = response.read()
            if sha256(data).hexdigest() != expected:
                raise ValueError(f"Source checksum mismatch: {relative}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return path
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def label_files(directory, fetch=False):
    manifest = verified_file(directory, MANIFEST, MANIFEST_SHA, fetch)
    rows = []
    for line in manifest.read_text().splitlines():
        digest, name = line.split()
        if re.fullmatch(r"Bidslab[0-9]+/[0-9]+/labels\.mat", name):
            rows.append((name, digest))
    if len(rows) != 253 or len({name for name, _ in rows}) != 253:
        raise ValueError("The versioned manifest must contain 253 distinct label files.")
    with ThreadPoolExecutor(max_workers=6) as pool:
        files = list(pool.map(lambda item: verified_file(directory, *item, fetch), rows))
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    files = label_files(args.directory, args.fetch)
    print(f"Verified {len(files)} original MATLAB files.")
