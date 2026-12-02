"""Fetch the pinned FDA temperature tables and the independent UCI distribution."""

import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen


FILES = json.loads(Path(__file__).with_name("sources.json").read_text())


def prepare(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for record in FILES:
        path = cache / record["name"]
        if path.is_file():
            data = path.read_bytes()
        else:
            req = Request(record["url"], headers={"User-Agent": "Oral-mode-replication/1.0"})
            with urlopen(req, timeout=60) as stream:
                data = stream.read()
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"Checksum failed for {path.name}")
        if not path.is_file():
            path.write_bytes(data)


def cents(value):
    scaled = Decimal(value) * 100
    if not scaled.is_finite() or scaled != scaled.to_integral_value():
        raise ValueError("Unexpected oral temperature precision")
    return int(scaled)


def read_table(path, mirror=False):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        if not mirror:
            next(rows)
            next(rows)
        header = next(rows)
        key, fast, monitor, ambient = [
            header.index(x) for x in ("SubjectID", "aveOralF", "aveOralM", "T_atm")
        ]
        day = None if mirror else header.index("Date")
        records = {}
        for row in rows:
            if not row or not row[key].strip():
                continue
            participant = row[key].strip()
            assert participant not in records
            date = "" if mirror else row[day].strip()
            if not mirror and not date:
                raise ValueError("Missing collection day in pinned release")
            records[participant] = (date, cents(row[fast]), cents(row[monitor]), cents(row[ambient]))
        return records


def cohorts(cache):
    prepare(cache)
    frames = {}
    for camera in ("FLIR", "ICI"):
        a, b = [read_table(cache / f"{camera}_group{g}.csv") for g in (1, 2)]
        assert a.keys().isdisjoint(b)
        assert (a | b) == read_table(cache / f"{camera}_groups1and2.csv")
        frames[camera] = (a, b)
    primary = frames["FLIR"][0] | frames["FLIR"][1]
    mirror = read_table(cache / "uci.csv", mirror=True)
    assert {k: v[1:] for k, v in primary.items()} == {k: v[1:] for k, v in mirror.items()}
    union = []
    overlap = []
    for g in (0, 1):
        a, b = frames["FLIR"][g], frames["ICI"][g]
        both = a.keys() & b.keys()
        assert all(a[i] == b[i] for i in both)
        assert a.keys().isdisjoint(frames["ICI"][1-g])
        union.append(a | b)
        overlap.append(len(both))
    frames["union"] = tuple(union)
    return frames, overlap, len(mirror)
