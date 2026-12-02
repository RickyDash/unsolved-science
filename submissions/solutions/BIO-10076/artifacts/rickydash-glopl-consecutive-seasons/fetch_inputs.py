"""Fetch the two pinned GloPL tables and produce the compact offline inputs."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent


def build(out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    for item in json.loads((HERE / "sources.json").read_text())["inputs"]:
        request = Request(item["url"], headers={"User-Agent": "GloPL-field-replay/1.0"})
        with urlopen(request, timeout=45) as stream:
            data = stream.read()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("Pinned input differs at " + item["url"])
        output = out_dir / item["offline_file"]
        output.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
        print(output.name, item["sha256"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out-dir", type=Path, required=True)
    build(cli.parse_args().out_dir)
