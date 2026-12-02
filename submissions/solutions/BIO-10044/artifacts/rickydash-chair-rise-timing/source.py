"""Obtain and checksum the authors' versioned, de-identified REMAP open archive."""
import hashlib
import json
import os
from pathlib import Path
from shutil import copyfileobj
import tempfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


def verified_archive(path):
    item = json.loads((ROOT / "sources.json").read_text())[0]
    path = Path(path)
    if path.exists():
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        if digest != item["sha256"]:
            raise ValueError(f"Unexpected SHA-256 for {path}")
        return path
    path.parent.mkdir(exist_ok=True, parents=True)
    request = Request(item["url"], headers={"User-Agent": "Unsolved-Science-replication/1"})
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        scratch = Path(tmp.name)
    try:
        with urlopen(request, timeout=180) as response, scratch.open("wb") as output:
            copyfileobj(response, output)
        with scratch.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != item["sha256"]:
                raise ValueError("Downloaded archive differs from its pinned SHA-256")
        os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)
    return path
