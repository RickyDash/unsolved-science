"""Download the four public Forest Service reports and check the content digests."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for info in json.loads(Path(__file__).with_name("sources.json").read_text()):
        dest = folder / info["name"]
        if dest.exists():
            data = dest.read_bytes()
        else:
            request = Request(info["url"], headers={"User-Agent": "Douglas-fir field report replay"})
            with urlopen(request, timeout=90) as reply:
                data = reply.read()
        if hashlib.sha256(data).hexdigest() != info["sha256"]:
            raise ValueError(f"Report changed: {info['name']}")
        if not dest.exists():
            dest.write_bytes(data)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    fetch(parser.parse_args().folder)
