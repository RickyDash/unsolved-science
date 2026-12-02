"""Download the three public source files and enforce their content hashes."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen


def fetch(dest):
    dest.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path(__file__).with_name("sources.json").read_text())
    for item in manifest["files"]:
        target = dest / item["name"]
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == item["sha256"]:
            print(f"Verified {target.name}")
            continue
        request = Request(item["url"], headers={"User-Agent": "Unsolved Science field ecology source replay"})
        with urlopen(request, timeout=60) as response:
            data = response.read()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Source content changed for {item['url']}")
        target.write_bytes(data)
        print(f"Retrieved and verified {target.name} ({len(data)} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    fetch(parser.parse_args().dest)
