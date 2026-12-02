"""Fetch only the public plot, article and numeric fold summaries used in this check."""
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen


def verify_sources(cache, fetch=False):
    sources = json.loads(Path(__file__).with_name("sources.json").read_text())
    for name, item in sources.items():
        target = Path(cache) / name
        if not target.exists() and fetch:
            target.parent.mkdir(parents=True, exist_ok=True)
            with urlopen(Request(item["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError(f"Unexpected downloaded bytes for {name}")
            with NamedTemporaryFile(dir=target.parent, delete=False) as f:
                f.write(data)
            Path(f.name).replace(target)
        if hashlib.sha256(target.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"Unexpected cached bytes for {name}")
