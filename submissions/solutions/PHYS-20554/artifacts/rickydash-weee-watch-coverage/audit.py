#!/usr/bin/env python3
"""Coverage and conditional one-minute HR agreement in WEEE's scheduled tasks."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import math
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile


STAGES = ("Sit", "Stand", "Cycle1", "Cycle2", "Run1", "Run2")
WATCHES = ("Apple", "Fitbit")
SECOND = timedelta(seconds=1)
MINUTE = timedelta(minutes=1)


def csv_rows(archive, name):
    with archive.open(name) as stream, io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
        yield from csv.DictReader(text)


def load_protocol(archive):
    schedule = {}
    for row in csv_rows(archive, "dataset/Study_Information.csv"):
        pid = row["Participant"]
        if pid in schedule:
            raise ValueError("Duplicate protocol key")
        schedule[pid] = [datetime.fromisoformat(row["Start_" + s]) for s in STAGES]
    phases = [(pid, stage, start, start + 5 * MINUTE) for pid, starts in schedule.items()
              for stage, start in zip(STAGES, starts)]
    minutes = []
    for pid, stage, origin, end in phases:
        starts = schedule[pid]
        ordered = all(a < b for a, b in zip(starts, starts[1:]))
        for i in range(5):
            start = origin + i * MINUTE
            finish = start + MINUTE
            overlaps = sum(left < finish and start < right for _, _, left, right in phases)
            minutes.append((pid, stage, start, ordered, overlaps == 1))
    return schedule, minutes


def load_reference(archive, schedule):
    data = {}
    for pid in schedule:
        paths = [p for p in archive.namelist() if p.startswith(f"dataset/{pid}/ZEPHYR/") and p.endswith("_Summary.csv")]
        if len(paths) != 1:
            raise ValueError("Expected one Zephyr summary per participant")
        values = defaultdict(list)
        for row in csv_rows(archive, paths[0]):
            t = datetime.strptime(row["Time"], "%d/%m/%Y %H:%M:%S.%f").replace(microsecond=0)
            hr = float(row["HR"])
            if math.isfinite(hr) and hr > 0:
                values[t].append((hr, float(row["HRConfidence"])))
        data[pid] = dict(values)
    return data


def load_watches(archive):
    streams = {name: defaultdict(list) for name in WATCHES}
    with archive.open("dataset/Apple watch/HealthAutoExport.json") as stream:
        metrics = [m for m in json.load(stream)["data"]["metrics"] if m["name"] == "heart_rate"]
    if len(metrics) != 1 or metrics[0]["units"] != "count/min":
        raise ValueError("Unexpected Apple heart-rate export")
    for row in metrics[0]["data"]:
        dt = datetime.strptime(row["date"], "%Y-%m-%d %H:%M:%S %z")
        if dt.utcoffset() != timedelta(0):
            raise ValueError("Unexpected Apple time offset")
        t = dt.astimezone(timezone.utc).replace(tzinfo=None)
        hr = float(row["Avg"])
        if math.isfinite(hr) and hr > 0:
            streams["Apple"][t].append(hr)
    for name in archive.namelist():
        if not (name.startswith("dataset/Fitbit/Physical Activity/heart_rate-") and name.endswith(".json")):
            continue
        with archive.open(name) as stream:
            for row in json.load(stream):
                t = datetime.strptime(row["dateTime"], "%m/%d/%y %H:%M:%S")
                hr = float(row["value"]["bpm"])
                if math.isfinite(hr) and hr > 0:
                    streams["Fitbit"][t].append(hr)
    return {name: {t: median(nums) for t, nums in vals.items()} for name, vals in streams.items()}


def evaluate(minutes, reference, watches, *, ordered_only=True, min_ref=45, confidence=0,
             min_watch=1, watch_offset=0):
    audit = Counter()
    errors = []
    for pid, stage, start, ordered, unique in minutes:
        audit["planned_minutes"] += 1
        if ordered_only and not ordered:
            audit["removed_nonchronological_session"] += 1
            continue
        if not unique:
            audit["removed_overlapping_phase"] += 1
            continue
        times = [start + s * SECOND for s in range(60)]
        ref = []
        for t in times:
            nums = [hr for hr, conf in reference[pid].get(t, ()) if conf >= confidence]
            if nums:
                ref.append(median(nums))
        if len(ref) < min_ref:
            audit["removed_insufficient_reference"] += 1
            continue
        ref_hr = median(ref)
        row = {"pid": pid, "stage": stage}
        for name, stream in watches.items():
            samples = [stream[t - watch_offset * SECOND] for t in times if t - watch_offset * SECOND in stream]
            row[name] = (median(samples) - ref_hr) if len(samples) >= min_watch else None
        errors.append(row)
    audit["eligible_minutes"] = len(errors)
    return dict(audit), errors


def stats(rows, name):
    observed = [r for r in rows if r[name] is not None]
    err = [abs(r[name]) for r in observed]
    return {
        "eligible_minutes": len(rows), "reported_minutes": len(observed),
        "participants_reporting": len({r["pid"] for r in observed}),
        "within_5_bpm_minutes": sum(e <= 5 for e in err),
        "median_absolute_difference_bpm": median(err) if err else None,
        "mean_absolute_difference_bpm": round(mean(err), 4) if err else None,
    }


def overview(rows):
    return {name: stats(rows, name) for name in WATCHES}


def within_person(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["pid"]].append(row)
    differences = {"conditional": [], "all_eligible": []}
    for group in groups.values():
        a, f = (stats(group, name) for name in WATCHES)
        for label, denominator in (("conditional", "reported_minutes"), ("all_eligible", "eligible_minutes")):
            if min(a[denominator], f[denominator]) > 0:
                differences[label].append(100 * (a["within_5_bpm_minutes"] / a[denominator]
                                                 - f["within_5_bpm_minutes"] / f[denominator]))
    return {k: {"paired_participants": len(v), "mean_apple_minus_fitbit_pp": round(mean(v), 4),
                "apple_higher": sum(x > 0 for x in v), "tied": sum(x == 0 for x in v),
                "fitbit_higher": sum(x < 0 for x in v)} for k, v in differences.items()}


def analyze(path):
    manifest = json.loads(Path(__file__).with_name("repro.json").read_text())
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != manifest["datasets"][0]["sha256"]:
            raise ValueError("Unexpected WEEE archive SHA-256")
    with ZipFile(path) as z:
        schedule, minutes = load_protocol(z)
        reference = load_reference(z, schedule)
        watches = load_watches(z)
    audit, rows = evaluate(minutes, reference, watches)
    common = [r for r in rows if all(r[n] is not None for n in WATCHES)]
    result = {
        "scheduled_participants": len(schedule),
        "strictly_ordered_sessions": sum(all(a < b for a,b in zip(t,t[1:])) for t in schedule.values()),
        "minute_accounting": audit, "participants_with_eligible_minutes": len({r["pid"] for r in rows}),
        "all_eligible": overview(rows), "both_watches_reported": overview(common),
        "equal_participant_contrasts": within_person(rows),
        "by_stage": {s: overview([r for r in rows if r["stage"] == s]) for s in STAGES},
        "sensitivities": {},
    }
    for label, settings in [
            ("allow_out_of_order_sessions_unique_minutes", {"ordered_only": False}),
            ("require_all_60_reference_seconds", {"min_ref": 60}),
            ("require_reference_confidence_80", {"confidence": 80}),
            ("require_two_watch_seconds", {"min_watch": 2}),
            ("watch_clocks_plus_5_seconds", {"watch_offset": 5}),
            ("watch_clocks_minus_5_seconds", {"watch_offset": -5}),
            ("watch_clocks_plus_one_hour", {"watch_offset": 3600}),
            ("watch_clocks_minus_one_hour", {"watch_offset": -3600})]:
        _, other = evaluate(minutes, reference, watches, **settings)
        result["sensitivities"][label] = overview(other)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    a = p.parse_args()
    print(json.dumps(analyze(a.archive), indent=2, allow_nan=False))
