"""Verify the analysis inputs, the registered protocol and NOAA object inventory locally."""
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path


def verify(root):
    sources = json.loads((root / "sources.json").read_bytes())
    for record in sources["inputs"]:
        path = root / record["local"]
        data = path.read_bytes()
        if path.suffix == ".gz":
            data = gzip.decompress(data)
        assert len(data) == record["bytes"] and hashlib.sha256(data).hexdigest() == record["sha256"], path
    assert hashlib.sha256((root/"protocol.md").read_bytes()).hexdigest() == sources["protocol"]["sha256"]
    objects = json.loads((root / sources["station"]["source_objects"]).read_bytes())
    parts = Counter(r["role"] for r in objects)
    assert set(parts) == {"station","2025-TMIN","2025-TMAX","2026-TMIN","2026-TMAX"}
    assert parts["station"] == 1 and len(objects) == 33 and len({r["url"] for r in objects}) == len(objects)
    with gzip.open(root/"input/ghcn-daily.csv.gz","rt",newline="") as f:
        observations = list(csv.DictReader(f))
    keys = {(r["DATE"], r["ELEMENT"]) for r in observations}
    assert len(keys) == len(observations) == 5532 and all(not r["Q_FLAG"] for r in observations)
    print(f"{len(sources['inputs'])} versioned inputs, registered protocol, {len(objects)} NOAA object records and {len(keys)} station extremes verified")


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent)
