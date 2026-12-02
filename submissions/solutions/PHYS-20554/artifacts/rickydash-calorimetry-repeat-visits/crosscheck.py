#!/usr/bin/env python3
"""Recount the primary findings directly from the XLSX XML, using only the standard library."""
import argparse
from collections import defaultdict
from decimal import Decimal
import json
from pathlib import Path
import re
from statistics import median
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def sheet_path(archive):
    book = ET.fromstring(archive.read("xl/workbook.xml"))
    sheet = next(s for s in book.findall(".//{*}sheet") if s.attrib["name"] == "Energy_Expenditure")
    relationship = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    target = next(r.attrib["Target"] for r in rels if r.attrib["Id"] == relationship)
    return target.lstrip("/") if target.startswith("/") else "xl/" + target


def check(workbook, expected):
    with ZipFile(workbook) as archive:
        root = ET.fromstring(archive.read(sheet_path(archive)))
    cells = {}
    for cell in root.findall(".//{*}c"):
        value = cell.find("{*}v")
        if value is not None and cell.get("t", "n") == "n":
            cells[cell.attrib["r"]] = Decimal(value.text)
    columns = {"Apple": "BCD", "Fitbit": "EFG", "Samsung": "HIJ", "Alpha": "KLM"}
    rows = sorted(int(key[1:]) for key in cells if re.fullmatch("A[0-9]+", key))
    reference = defaultdict(set)
    for row in rows:
        for watch, ref, trial in columns.values():
            reference[row, cells[f"{trial}{row}"]].add(cells[f"{ref}{row}"])
    assert len(rows) == expected["participants"]
    assert len(reference) == expected["two_entry_concordant_visits"]
    assert all(len(values) == 1 for values in reference.values())
    repeat = {r: abs(min(reference[r, 1]) - min(reference[r, 2])) for r in rows}
    assert median(repeat.values()) == expected["median_absolute_metamax_visit_difference_kcal"]
    for name, (watch, ref, trial) in columns.items():
        differences = [
            abs(cells[f"{watch}{r}"] - cells[f"{ref}{r}"]) - repeat[r]
            for r in rows if f"{watch}{r}" in cells
        ]
        result = expected["by_device"][name]
        assert len(differences) == result["n_paired"]
        assert sum(d > 0 for d in differences) == result["strict_exceedances"]
        assert differences.count(0) == result["ties"]
        assert median(differences) == result["median_paired_excess_kcal"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workbook", type=Path)
    p.add_argument("result", type=Path)
    a = p.parse_args()
    check(a.workbook, json.loads(a.result.read_text()))
    print("Independent XML recount passed for four watches and the paired MetaMax contrast.")
