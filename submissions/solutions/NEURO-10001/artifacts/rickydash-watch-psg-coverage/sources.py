"""Versioned inputs to the Michigan Apple Watch and PSG coverage check."""
import argparse
import hashlib
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
DOCUMENTS = json.loads((HERE / "sources.json").read_text())

def file_hash(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def prepare(cache, fetch=False):
    cache.mkdir(parents=True, exist_ok=True)
    for name, spec in DOCUMENTS.items():
        file = cache / name
        if fetch and (not file.exists() or file_hash(file) != spec["sha256"]):
            tmp = file.with_suffix(file.suffix + ".partial")
            with urllib.request.urlopen(spec["url"], timeout=120) as response, tmp.open("wb") as stream:
                shutil.copyfileobj(response, stream, length=1024*1024)
            if file_hash(tmp) != spec["sha256"]:
                raise ValueError(f"Downloaded {name} fails its source hash")
            tmp.replace(file)
        if file_hash(file) != spec["sha256"]:
            raise ValueError(f"{name} fails its source hash")

class Nights:
    def __init__(self, cache):
        self.archive = zipfile.ZipFile(cache / "sleep-accel.zip")
        sums = (cache / "checksums.txt").read_bytes()
        self.names = {str(PurePosixPath(*PurePosixPath(path).parts[1:])): path for path in self.archive.namelist()}
        if self.archive.read(self.names["SHA256SUMS.txt"]) != sums:
            raise ValueError("Archive and repository SHA-256 manifests differ")
        self.hashes = dict((name, checksum) for checksum, name in (line.split() for line in sums.decode().splitlines()))
        self.subjects = sorted(name.split("/")[1].split("_")[0] for name in self.hashes if name.startswith("labels/"))
        if len(set(self.subjects)) != 31:
            raise ValueError("Unexpected number of published nights")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.archive.close()

    def read(self, group, subject):
        suffix = {"labels": "labeled_sleep", "motion": "acceleration", "heart_rate": "heartrate"}[group]
        relative = f"{group}/{subject}_{suffix}.txt"
        body = self.archive.read(self.names[relative])
        if hashlib.sha256(body).hexdigest() != self.hashes[relative]:
            raise ValueError(f"{group} file fails its PhysioNet version-1 checksum")
        return body

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    args = cli.parse_args()
    prepare(args.cache, fetch=True)
    print("Verified study, analysis-source files and PhysioNet archive.")
