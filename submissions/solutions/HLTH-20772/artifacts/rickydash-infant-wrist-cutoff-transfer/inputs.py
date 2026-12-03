"""Retrieve and check the two archived source files. The figures stay in the cache."""
from hashlib import md5, sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen


def check_file(path, spec):
    data = path.read_bytes()
    if len(data) != spec["size"] or sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError(f"Unexpected version of {spec['name']}")
    if "md5" in spec and md5(data).hexdigest() != spec["md5"]:
        raise ValueError("The supplement differs from the depositor's MD5")


def source_files(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    spec = json.loads(Path(__file__).with_name("sources.json").read_bytes())
    paths = []
    for item in spec["files"]:
        target = directory / item["name"]
        if not target.exists():
            request = Request(item["url"], headers={"User-Agent": "InfantWristStudyReplay/1.0"})
            with NamedTemporaryFile(dir=directory, delete=False) as tmp:
                part = Path(tmp.name)
            try:
                with urlopen(request, timeout=80) as response:
                    part.write_bytes(response.read(item["size"] + 1))
                check_file(part, item)
                part.replace(target)
            finally:
                part.unlink(missing_ok=True)
        check_file(target, item)
        paths.append(target)
    return spec, paths


def save_json(data, path):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
