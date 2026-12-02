"""Fetch and verify the versioned Tartu and Cologne inputs; never export participant rows."""
import argparse
import csv
import hashlib
import http.client
import json
import shutil
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "sources.json").read_text())
with (HERE / "waveforms.tsv").open(newline="") as stream:
    MEMBERS = list(csv.DictReader(stream, delimiter="\t"))

def digest(data):
    return hashlib.sha256(data).hexdigest()

def disk_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def receive(url, target):
    temporary = target.with_suffix(target.suffix + ".part")
    for attempt in range(2):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Public-research-replay/1.0"})
            with urllib.request.urlopen(request, timeout=180) as source, temporary.open("wb") as sink:
                shutil.copyfileobj(source, sink, length=1024 * 1024)
            temporary.replace(target)
            return
        except (OSError, EOFError, http.client.IncompleteRead):
            temporary.unlink(missing_ok=True)
            if attempt == 1:
                raise
            time.sleep(2)

def clinical_rows(cache, split):
    document = SOURCES["collections"][split]["metadata"]
    with (cache / document).open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream, delimiter=";"))

def member_plan(cache, split):
    rows = clinical_rows(cache, split)
    plan = []
    for entry in MEMBERS:
        if entry["split"] == split:
            index = int(entry["row"]) - 1
            name = PurePosixPath(rows[index]["WristAccelerometry"]).name
            plan.append((index, name, entry["osf_file_id"], entry["sha256"]))
    expected = {i for i, row in enumerate(rows) if row["WristAccelerometry"] and row["Disease"] == "PD"}
    if {p[0] for p in plan} != expected or len(plan) != len(expected):
        raise ValueError("Waveform manifest does not match the eligible clinical rows")
    return plan

def check_collection(cache, split):
    spec = SOURCES["collections"][split]
    plan = member_plan(cache, split)
    lines = []
    with zipfile.ZipFile(cache / (split + "-wrist.zip")) as archive:
        if len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError("Duplicate source filename")
        for _, name, _, checksum in plan:
            if digest(archive.read(name)) != checksum:
                raise ValueError(f"Version-1 {split} waveform checksum mismatch")
            lines.append(name + "\t" + checksum + "\n")
    if len(lines) != spec["traces"] or digest("".join(sorted(lines)).encode()) != spec["member_digest"]:
        raise ValueError(f"{split} waveform set does not match the pinned collection")

def rebuild_from_versions(cache, split):
    """Recover even when a folder ZIP is unavailable or the latest member version changes."""
    plan = member_plan(cache, split)
    individual = cache / (split + "-v1")
    individual.mkdir(exist_ok=True)
    def fetch(entry):
        _, _, file_id, checksum = entry
        dest = individual / file_id
        if not dest.exists() or disk_hash(dest) != checksum:
            url = f"https://files.de-1.osf.io/v1/resources/mp5ha/providers/osfstorage/{file_id}?version=1"
            receive(url, dest)
        if disk_hash(dest) != checksum:
            raise ValueError("Individual OSF version-1 checksum mismatch")
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(fetch, plan))
    final = cache / (split + "-wrist.zip")
    temporary = final.with_suffix(".zip.part")
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for _, name, file_id, _ in plan:
            archive.write(individual / file_id, arcname=name)
    temporary.replace(final)

def prepare(cache, fetch=False):
    cache.mkdir(parents=True, exist_ok=True)
    for name, spec in SOURCES["documents"].items():
        path = cache / name
        if fetch and (not path.exists() or disk_hash(path) != spec["sha256"]):
            receive(spec["url"], path)
        if disk_hash(path) != spec["sha256"]:
            raise ValueError(f"{name} source checksum mismatch")
    def folder(split):
        target = cache / (split + "-wrist.zip")
        try:
            if fetch and not target.exists():
                receive(SOURCES["collections"][split]["archive"], target)
            check_collection(cache, split)
        except (OSError, EOFError, http.client.IncompleteRead, zipfile.BadZipFile, KeyError, ValueError):
            if not fetch:
                raise
            rebuild_from_versions(cache, split)
            check_collection(cache, split)
    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(folder, SOURCES["collections"]))

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("--fetch", action="store_true")
    options = cli.parse_args()
    prepare(options.cache, options.fetch)
    print("Verified versioned documents and all 194 held-out Cologne PD wrist recordings.")
