"""Download the two original Iler et al. field CSVs from the published Zenodo release."""

import argparse
import gzip
import hashlib
import io
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://zenodo.org/api/records/4959606/files/"
FILES = {
    "history": (
        "HEQU_demography%20data_JEcol_Dryad.csv",
        "05341fbe13d59098ad2cd42d7382f479",
        "df99bc35732d62ec28a047d758d456d731f7ee950c1ca70b875eba7c41572653",
        1235520,
    ),
    "experiment": (
        "snow.removal.experiment.DATA_Dryad.csv",
        "66ea6a38ce54f8026ef3c4cbf360db17",
        "9ddff604a392b5389f990ab248866c4b06eb5f99c35d4fc5ba5e60cf4d1004bb",
        23733,
    ),
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("input"))
    p.add_argument("--raw", type=Path, help="Also save the original uncompressed source bytes")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.raw:
        args.raw.mkdir(parents=True, exist_ok=True)
    for name, (filename, expected_md5, expected_sha256, size) in FILES.items():
        req = Request(
            BASE + filename + "/content", headers={"User-Agent": "Field-ecology-reproduction/1.0"}
        )
        with urlopen(req, timeout=40) as r:
            if r.status != 200:
                raise ValueError(f"Full {name} source returned HTTP {r.status}")
            b = r.read()
        checksum = hashlib.sha256(b).hexdigest()
        if len(b) != size or hashlib.md5(b).hexdigest() != expected_md5 or checksum != expected_sha256:
            raise ValueError(f"Release checksum mismatch for {name}")
        if args.raw:
            (args.raw / (name + ".csv")).write_bytes(b)
        out = io.BytesIO()
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as stream:
            stream.write(b)
        (args.out / (name + ".csv.gz")).write_bytes(out.getvalue())
        print(name, len(b), checksum)


if __name__ == "__main__":
    main()
