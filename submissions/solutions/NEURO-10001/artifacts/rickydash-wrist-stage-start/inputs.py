"""Fetch and verify the exact study documents, data and prior readers used here."""
import argparse
from hashlib import file_digest
import importlib.util
import json
from pathlib import Path
import shutil
import time
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
INPUTS = json.loads((HERE / "inputs.json").read_text())


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def prepare(cache, fetch=False):
    for name, spec in INPUTS.items():
        path = cache / name
        if path.is_file() and digest(path) == spec["sha256"]:
            continue
        if not fetch:
            raise ValueError(f"Missing or incorrect input {name}. Use --fetch.")
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(path.suffix + ".partial")
        for attempt in range(3):
            try:
                with urlopen(spec["url"], timeout=90) as response, temp.open("wb") as output:
                    shutil.copyfileobj(response, output, 1024 * 1024)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        if digest(temp) != spec["sha256"]:
            raise ValueError(f"Source checksum mismatch for {name}")
        temp.replace(path)
    provider = load_module(cache / "bid_inputs.py", "bid_inputs")
    return provider.label_files(cache / "bidsleep", fetch)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    print(f"Verified all sources and {len(prepare(args.cache, args.fetch))} BIDSleep label files.")
