"""Verify the field release and published figure, optionally re-fetching originals."""
import argparse
import gzip
import hashlib
import json
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from analyze import read_figure


def check(download):
    base = Path(__file__).resolve().parent
    record = json.loads((base / "sources.json").read_text())
    eml_bytes = gzip.decompress((base / "input/hf106.xml.gz").read_bytes())
    root = ET.fromstring(eml_bytes)
    assert root.get("packageId") == record["field_release"]
    entities = {t.findtext("entityName"): t for t in root.iter("dataTable")}
    for source in record["files"]:
        path = base / source["local"]
        data = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == source["sha256"] and len(data) == source["bytes"]
        if "entity" in source:
            table = entities[source["entity"]]
            assert int(table.findtext("physical/size")) == len(data)
            assert table.findtext("physical/authentication") == hashlib.md5(data).hexdigest()
    assert hashlib.sha256((base / "protocol.md").read_bytes()).hexdigest() == record["protocol"]["sha256"]
    figure_path = base / "input/case-figure4.pdf"
    assert hashlib.sha256(figure_path.read_bytes()).hexdigest() == record["figure_page_sha256"]
    assert hashlib.sha256((base / "results/figure.csv").read_bytes()).hexdigest() == record["forecast_table_sha256"]
    if download:
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "source"
            for item in record["files"] + record["full_papers"]:
                subprocess.run(["curl", "-fsSL", "--max-time", "45", item["url"], "-o", str(target)],
                               check=True)
                assert hashlib.sha256(target.read_bytes()).hexdigest() == item["sha256"]
                if item in record["full_papers"]:
                    # The copies have different PDF compression/coordinate precision.
                    a, b = read_figure(target), read_figure(figure_path)
                    assert len(a) == len(b) == 48
                    for external, pinned in zip(a, b):
                        assert all(external[k] == pinned[k] for k in ("plot", "series", "step"))
                        assert abs(external["density"] - pinned["density"]) <= 2
    print("Verified HF106 version, source bytes, printed figure, forecasts and registered protocol.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download", action="store_true")
    check(p.parse_args().download)
