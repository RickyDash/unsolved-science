"""Extract Losso et al. supplementary Table S1, preserving the reported precision."""
import argparse
import csv
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
FIELDS = ["region", "site", "species", "plc", "plc_se", "plc_n", "initial", "initial_se", "later", "later_se"]


def parse_cell(value):
    if value == "-":
        return "", "", ""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)(?:\s*±\s*(\d+(?:\.\d+)?))?(?:\s*\((\d+)\))?", value)
    if not match:
        raise ValueError(f"Unrecognized source cell {value!r}")
    return tuple(item or "" for item in match.groups())


def extract(path):
    with ZipFile(path) as doc:
        root = ET.fromstring(doc.read("word/document.xml"))
    table = root.find(".//w:tbl", NS)
    rows = table.findall("./w:tr", NS)
    region = site = ""
    found = set()
    result = []
    for index, row in enumerate(rows):
        values = ["".join(t.text or "" for t in c.findall(".//w:t", NS)).strip()
                  for c in row.findall("w:tc", NS)]
        if index == 0:
            assert values[:3] == ["Geographic area", "Site", "Species"]
            assert "drought" in values[3] and "post" in values[8] and "Dead canopy" in values[7]
            continue
        if not any(values):
            continue
        assert len(values) == 9 and values[2]
        region, site = values[0] or region, values[1] or site
        species = values[2]
        key = (region, site, species)
        if not all(key) or key in found:
            raise ValueError(f"Invalid field key {key}")
        found.add(key)
        plc, se, count = parse_cell(values[3])
        initial, initial_se, _ = parse_cell(values[7])
        later, later_se, _ = parse_cell(values[8])
        result.append(dict(zip(FIELDS, [*key, plc, se, count, initial, initial_se, later, later_se], strict=True)))
    if len(result) != 46:
        raise ValueError(f"Expected 46 published rows, found {len(result)}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(extract(args.docx))
