"""Read a pinned public source from a supplied file or its original URL."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

SOURCES = json.loads(Path(__file__).with_name("sources.json").read_text())

def source_bytes(name, file=None):
    source = SOURCES[name]
    if file is None:
        request = Request(source["url"], headers={"User-Agent": "WristVideoAgreement/1.0"})
        with urlopen(request, timeout=75) as response:
            data = response.read()
    else:
        data = Path(file).read_bytes()
    if hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {name}; expected the version in sources.json")
    return data
