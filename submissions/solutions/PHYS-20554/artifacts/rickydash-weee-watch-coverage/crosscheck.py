#!/usr/bin/env python3
"""Recount the primary WEEE result by indexing every scheduled second."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta
import json
from pathlib import Path
from zipfile import ZipFile

from numpy import median

# Share source decoders; reconstruct windows, eligibility and counting independently.
from audit import STAGES, WATCHES, csv_rows, load_reference, load_watches


def check(path, expected):
    with ZipFile(path) as z:
        starts = {r["Participant"]: [datetime.fromisoformat(r["Start_" + stage]) for stage in STAGES]
                  for r in csv_rows(z, "dataset/Study_Information.csv")}
        ref = load_reference(z, starts)
        watches = load_watches(z)
    membership = defaultdict(list)
    for person, times in starts.items():
        for phase, t in enumerate(times):
            for sec in range(300):
                membership[t + timedelta(seconds=sec)].append((person, phase, sec // 60))
    bins = defaultdict(list)
    for t, labels in membership.items():
        if len(labels) == 1:
            bins[labels[0]].append(t)
    entries = []
    for (pid, phase, _), times in bins.items():
        times_for_person = starts[pid]
        if len(times) != 60 or sorted(set(times_for_person)) != times_for_person:
            continue
        observed = []
        for t in times:
            if t in ref[pid]:
                values = [hr for hr, conf in ref[pid][t] if conf >= 0]
                if values:
                    observed.append(median(values))
        if len(observed) < 45:
            continue
        values = {}
        for name in WATCHES:
            hr = [watches[name][t] for t in times if t in watches[name]]
            values[name] = abs(median(hr) - median(observed)) if hr else None
        entries.append((phase, values))
    groups = [(entries, expected["all_eligible"]),
              ([row for row in entries if None not in row[1].values()], expected["both_watches_reported"])]
    groups.extend(([r for r in entries if r[0] == i], expected["by_stage"][stage])
                  for i, stage in enumerate(STAGES))
    for group, outputs in groups:
        for name in WATCHES:
            paired = [v[name] for phase, v in group if v[name] is not None]
            out = outputs[name]
            assert len(group) == out["eligible_minutes"]
            assert len(paired) == out["reported_minutes"]
            assert sum(e <= 5 for e in paired) == out["within_5_bpm_minutes"]
            assert (median(paired) if paired else None) == out["median_absolute_difference_bpm"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("result", type=Path)
    a = p.parse_args()
    check(a.archive, json.loads(a.result.read_text()))
    print("Second-by-second recount passed for both watches, six stages and common minutes.")
