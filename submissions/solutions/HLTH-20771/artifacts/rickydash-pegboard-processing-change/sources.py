"""Read the pinned public sources. No participant records are written to the output."""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "sources.json").read_text())


def source_bytes(cache, name):
    item = next(entry for entry in SOURCES if entry["name"] == name)
    cached = None if cache is None else Path(cache) / name
    if cached is not None and cached.exists():
        data = cached.read_bytes()
    else:
        request = Request(item["url"], headers={"User-Agent": "Unsolved-Science-replication/1"})
        with urlopen(request, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != item["sha256"]:
        raise ValueError(f"Unexpected SHA-256 for {name}")
    if cached is not None and not cached.exists():
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(data)
    return data
