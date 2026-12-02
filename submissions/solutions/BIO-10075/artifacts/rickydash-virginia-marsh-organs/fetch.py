"""Fetch pinned source files and verify the bundled numeric model transcription."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen


def fetch(out):
    here = Path(__file__).resolve().parent
    out.mkdir(parents=True, exist_ok=True)
    for dataset in json.loads((here / "sources.json").read_text()):
        if dataset["kind"] == "included_transcription":
            raw = (here / "input" / dataset["name"]).read_bytes()
        else:
            req = Request(
                dataset["url"],
                headers={"User-Agent": "Field ecology source reproduction"},
            )
            with urlopen(req, timeout=60) as response:
                raw = response.read()
        if hashlib.sha256(raw).hexdigest() != dataset["sha256"]:
            raise ValueError(
                "Source version differs from the manifest: " + dataset["name"]
            )
        (out / dataset["name"]).write_bytes(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    fetch(parser.parse_args().output)
