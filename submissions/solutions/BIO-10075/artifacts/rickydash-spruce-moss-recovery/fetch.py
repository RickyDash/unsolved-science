"""Fetch the official snapshots and check the exact file and archive-member hashes."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile
import io


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_write(path, content, sha):
    if digest(content) != sha:
        raise ValueError(f"Source checksum changed for {path.name}")
    path.write_bytes(content)


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    lock = json.loads(Path(__file__).with_name("sources.json").read_text())
    for item in lock["downloads"]:
        with urlopen(Request(item["url"], headers={"User-Agent":"Open ecological data reproduction"}),
                     timeout=120) as response:
            data = response.read()
        if "members" in item:
            # ZIP wrappers can be rebuilt by the host. Validate the dated scientific files individually.
            with ZipFile(io.BytesIO(data)) as archive:
                for name, expected in item["members"].items():
                    member = archive.read(name)
                    if digest(member) != expected:
                        raise ValueError(f"Source checksum changed for {name}")
                    if name in item["extract"]:
                        (folder/name).write_bytes(member)
            (folder / item["file"]).write_bytes(data)
        else:
            checked_write(folder/item["file"], data, item["sha256"])
        print(item["file"], len(data), digest(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    fetch(parser.parse_args().directory)
