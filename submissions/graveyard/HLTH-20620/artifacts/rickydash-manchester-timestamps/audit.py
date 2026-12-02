"""Audit the timing and identifiability of the pinned Manchester glucose tables."""

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
import hashlib
from io import BytesIO, TextIOWrapper
from itertools import combinations
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
from urllib.request import Request, urlopen
from zipfile import ZipFile


RECORD = "https://zenodo.org/api/records/15806142"
FILE_KEY = "sharpic/ManchesterCSCoordinatedDiabetesStudy-V1.0.3.zip"
SHA256 = "ceb8f69025e44a21ad93f7ef559735e27c6d4acd14f88b3edfbc2519e33a41ca"
STAMP = re.compile(r"[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}")
VALUE = re.compile(r"[0-9]+(?:\.[0-9]{1,9})?")


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "Manchester-glucose-audit/1"}), timeout=45) as response:
        return response.read()


def source_archive(path):
    if path is None:
        record = json.loads(fetch(RECORD))
        item, = [f for f in record["files"] if f["key"] == FILE_KEY]
        payload = fetch(item["links"]["self"])
    else:
        payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != SHA256:
        raise ValueError("Archive SHA-256 differs from the pinned Zenodo release")
    return ZipFile(BytesIO(payload))


def table_rows(archive, name):
    with archive.open(name) as binary, TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows) != ["bg_ts", "value"]:
            raise ValueError("Unexpected glucose column names")
        for stamp, glucose in rows:
            if not STAMP.fullmatch(stamp) or not VALUE.fullmatch(glucose):
                raise ValueError("Unexpected timestamp or decimal format")
            yield stamp, glucose


@dataclass
class Counts:
    dates: Counter = field(default_factory=Counter)
    histogram: Counter = field(default_factory=Counter)
    equal_pairs: int = 0
    unequal_pairs: int = 0


def python_counts(rows):
    counts = Counts()
    minutes = defaultdict(list)
    for stamp, glucose in rows:
        day_first = datetime.strptime(stamp, "%d/%m/%Y %H:%M")
        try:
            month_first = datetime.strptime(stamp, "%m/%d/%Y %H:%M")
        except ValueError:
            counts.dates["invalid"] += 1
        else:
            counts.dates["same" if day_first == month_first else "different"] += 1
        minutes[day_first].append(Decimal(glucose))
    for values in minutes.values():
        counts.histogram[len(values), len(set(values))] += 1
        for left, right in combinations(values, 2):
            if left == right:
                counts.equal_pairs += 1
            else:
                counts.unequal_pairs += 1
    return counts


def sql_counts(rows):
    # Each table is a separate participant. SQLite works with raw strings and
    # canonical decimal text, so no binary floating-point comparison is needed.
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE readings (stamp TEXT, glucose TEXT)")
        db.executemany("INSERT INTO readings VALUES (?, ?)", rows)
        counts = Counts()
        n, valid_days, valid_months, same = db.execute("""
            WITH dates AS (
                SELECT substr(stamp,7,4) || '-' || substr(stamp,4,2) || '-' ||
                       substr(stamp,1,2) || ' ' || substr(stamp,12,5) AS day_first,
                       substr(stamp,7,4) || '-' || substr(stamp,1,2) || '-' ||
                       substr(stamp,4,2) || ' ' || substr(stamp,12,5) AS month_first
                FROM readings
            )
            SELECT count(*),
                   count(CASE WHEN strftime('%Y-%m-%d %H:%M', day_first, '+0 seconds') = day_first THEN 1 END),
                   count(CASE WHEN strftime('%Y-%m-%d %H:%M', month_first, '+0 seconds') = month_first THEN 1 END),
                   sum(day_first = month_first)
            FROM dates
        """).fetchone()
        if valid_days != n:
            raise ValueError("Day-first interpretation contains an impossible date or time")
        counts.dates.update(invalid=n - valid_months, same=same, different=valid_months - same)
        for size, distinct, minutes, equal, total in db.execute("""
            WITH normalized AS (
                SELECT stamp, ltrim(CASE WHEN instr(glucose, '.') > 0
                       THEN rtrim(rtrim(glucose, '0'), '.') ELSE glucose END, '0') AS value
                FROM readings
            ), frequencies AS (
                SELECT stamp, value, count(*) AS hits FROM normalized GROUP BY stamp, value
            ), per_minute AS (
                SELECT stamp, sum(hits) AS size, count(*) AS distinct_values,
                       sum(hits * (hits - 1) / 2) AS equal_pairs FROM frequencies GROUP BY stamp
            )
            SELECT size, distinct_values, count(*), sum(equal_pairs), sum(size * (size - 1) / 2)
            FROM per_minute GROUP BY size, distinct_values
        """):
            counts.histogram[size, distinct] = minutes
            counts.equal_pairs += equal
            counts.unequal_pairs += total - equal
        return counts
    finally:
        db.close()


def audit(archive, engine):
    names = [PurePosixPath(i.filename) for i in archive.infolist() if not i.is_dir()]
    tables = [p for p in names if p.parent.name == "Glucose Data" and p.suffix.lower() == ".csv"]
    if not tables or any(not re.fullmatch(r"UoMGlucose[0-9]+\.csv", p.name) for p in tables):
        raise ValueError("Unexpected participant glucose filenames")
    if len(tables) != len({p.name for p in tables}):
        raise ValueError("Duplicated participant table name")
    dates, histogram = Counter(), Counter()
    conflict_files = order_files = equal_pairs = unequal_pairs = 0
    for table in tables:
        result = engine(table_rows(archive, str(table)))
        dates.update(result.dates)
        histogram.update(result.histogram)
        conflict_files += any(k > 1 for _, k in result.histogram)
        order_files += result.dates["invalid"] > 0
        equal_pairs += result.equal_pairs
        unequal_pairs += result.unequal_pairs
    raw_rows = sum(size * n for (size, _), n in histogram.items())
    if raw_rows != sum(dates.values()):
        raise ValueError("Row totals disagree across time and value counts")
    return {
        "record": "https://zenodo.org/records/15806142",
        "archive_sha256": SHA256,
        "archive_files": len(names), "glucose_csv_files": len(tables),
        "columns_in_each_glucose_file": ["bg_ts", "value"],
        "rows": raw_rows, "day_first_minute_valid_rows": raw_rows,
        "rows_matching_readme_format_with_seconds": 0,  # STAMP rejects seconds in either engine.
        "files_with_day_first_only_dates": order_files,
        "month_first_minute_rows": dict(dates),
        "distinct_participant_minutes": sum(histogram.values()),
        "repeated_participant_minutes": sum(n for (s, _), n in histogram.items() if s > 1),
        "rows_beyond_first_per_minute": raw_rows - sum(histogram.values()),
        "minutes_with_conflicting_values": sum(n for (_, d), n in histogram.items() if d > 1),
        "files_with_conflicting_minutes": conflict_files,
        "minute_histogram": [{"rows": s, "distinct_values": d, "minutes": n}
                             for (s, d), n in sorted(histogram.items())],
        "unordered_pairs_within_participant_and_minute": {
            "equal": equal_pairs, "unequal": unequal_pairs, "total": equal_pairs + unequal_pairs
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="use a local copy of the pinned ZIP")
    parser.add_argument("--engine", choices=("python", "sqlite"), default="python")
    args = parser.parse_args()
    with source_archive(args.archive) as source:
        result = audit(source, python_counts if args.engine == "python" else sql_counts)
    print(json.dumps(result, indent=2, sort_keys=True))
