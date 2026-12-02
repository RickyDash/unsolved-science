"""Fetch versioned summaries and only the public ZIP ranges used in the check."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen


LOCK = json.loads(Path(__file__).with_name("source-lock.json").read_text())
RECORD = "https://zenodo.org/api/records/8220096/files/"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ensure_file(path, url, sha, archive_size=None):
    if path.exists() and digest(path.read_bytes()) == sha:
        return
    headers = {"User-Agent": "Reactive-balance-replication/1.0"}
    count = LOCK["range_bytes"]
    if archive_size is not None:
        headers["Range"] = f"bytes=-{count}"
    with urlopen(Request(url, headers=headers), timeout=60) as response:
        if archive_size is None:
            data = response.read()
        else:
            expected = f"bytes {archive_size-count}-{archive_size-1}/{archive_size}"
            if response.status != 206 or response.headers.get("Content-Range") != expected:
                raise ValueError("Archive server did not return the requested byte range")
            data = response.read(count + 1)
            if len(data) != count:
                raise ValueError("Incomplete archive directory")
    if digest(data) != sha:
        raise ValueError(f"Source checksum mismatch for {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def prepare(cache):
    for f in LOCK["files"]:
        ensure_file(cache / f["name"], f["url"], f["sha256"])

    def fetch_tail(f):
        name = f["file"]
        ensure_file(cache / "tails" / (name + ".tail"), RECORD + name + "/content",
                    f["tail_sha256"], f["bytes"])

    (cache / "tails").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(fetch_tail, LOCK["archives"]))
