"""Fetch a versioned source once and verify its recorded size and file digests."""
from hashlib import md5, sha256
import json
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen


def verify(path, spec):
    strong, original = sha256(), md5()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            strong.update(block)
            original.update(block)
    if path.stat().st_size != spec["size"] or strong.hexdigest() != spec["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {path.name}")
    if "md5" in spec and original.hexdigest() != spec["md5"]:
        raise ValueError(f"Dataverse MD5 mismatch for {path.name}")


def sources(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    specs = json.loads(Path(__file__).with_name("sources.json").read_bytes())["files"]
    paths = {}
    for spec in specs:
        target = directory / spec["name"]
        if target.exists():
            verify(target, spec)
        else:
            # A partially downloaded file stays private to this call until verified.
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as temp:
                partial = Path(temp.name)
            try:
                request = Request(spec["url"], headers={"User-Agent": "HandednessReplay/1.0"})
                with urlopen(request, timeout=120) as response, partial.open("wb") as dest:
                    for block in iter(lambda: response.read(2**20), b""):
                        dest.write(block)
                verify(partial, spec)
                partial.replace(target)
            finally:
                partial.unlink(missing_ok=True)
        paths[spec["name"]] = target
    return paths
