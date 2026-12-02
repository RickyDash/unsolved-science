"""Replay the archived PAT-ECG onset arithmetic against independently annotated ECG."""
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import numpy as np
import wfdb

from sources import sources


SEED = 10054
DRAWS = 9999
ADMIN = {"+", "s"}
INTERRUPT = {"V", "S", "r", "Q", "?"}


def windows(path):
    ann = wfdb.rdann(str(path), "ecg")
    fs = wfdb.rdheader(str(path)).fs
    if fs != int(fs) or ann.fs != fs:
        raise ValueError(f"Header/annotation clock mismatch for {path.name}")
    symbols = np.asarray(ann.symbol)
    extra = set(symbols) - ADMIN - INTERRUPT - {"N"}
    if extra:
        raise ValueError(f"Review unrecognized annotation codes {extra}")
    keep = ~np.isin(symbols, list(ADMIN))
    times, normal = ann.sample[keep], symbols[keep] == "N"
    if not np.all(np.diff(times) > 0):
        raise ValueError(f"Unordered beat or uncertain annotations in {path.name}")
    valid = np.lib.stride_tricks.sliding_window_view(normal, 5).all(axis=1)
    rr_samples = np.lib.stride_tricks.sliding_window_view(np.diff(times), 4)[valid]
    clock_ms = times * 1000 // int(fs)
    rr_ms = np.lib.stride_tricks.sliding_window_view(np.diff(clock_ms), 4)[valid]
    return rr_samples, rr_ms, int(fs), Counter(ann.symbol)


def subject(path):
    rr, clock, fs, annotations = windows(path)
    current = rr[:, 3]
    prior = clock[:, :3].sum(axis=1) // 3
    last = clock[:, 2]
    current_ms = clock[:, 3]
    plausible = ((1000 * rr >= 400 * fs) & (1000 * rr <= 1500 * fs)).all(axis=1)
    assert plausible.any()
    per_angle = {}
    commands = []
    counts = {"eligible": len(current), "restricted": int(plausible.sum())}
    for k in (1, 2, 3):
        encoder = k * 2048
        scheduled = prior * encoder // 8192
        first_cap = np.minimum(scheduled, last)
        effective = np.minimum(first_cap, current_ms)
        commands.append(effective)
        # Numerators in units of 1/(4*fs) milliseconds avoid threshold rounding.
        error_num = effective * (4 * fs) - k * 1000 * current
        error = error_num / (4 * fs)
        absolute_num = np.abs(error_num)
        as_fractions = absolute_num > 30 * 4 * fs
        name = str(k * 90)
        per_angle[name] = {
            "fraction_over_30ms": float(as_fractions.mean()),
            "median_signed_ms": float(np.median(error)),
            "median_absolute_ms": float(np.median(np.abs(error))),
            "p90_absolute_ms": float(np.quantile(np.abs(error), 0.90)),
        }
        counts[name] = {"over_30ms": int(as_fractions.sum()),
                        "previous_rr_caps": int((scheduled > last).sum()),
                        "next_rwave_caps": int((first_cap > current_ms).sum())}
        if k == 2:
            persistence = np.minimum(last * encoder // 8192, current_ms)
            baseline_num = np.abs(persistence * (4 * fs) - k * 1000 * current)
            baseline_miss = float((baseline_num > 30 * 4 * fs).mean())
            midpoint = {
                "last_rr_fraction_over_30ms": baseline_miss,
                "three_minus_last_rr_fraction": float(as_fractions.mean()) - baseline_miss,
                "restricted_fraction_over_30ms": float(as_fractions[plausible].mean()),
                "period_median_signed_ms": float(np.median(prior - 1000 * current / fs)),
            }
            for t in (20, 26, 34, 200):
                midpoint[f"fraction_over_{t}ms"] = float((absolute_num > t * 4 * fs).mean())
    return {"angle": per_angle, "midpoint": midpoint, "counts": counts,
            "fs": fs, "annotations": annotations,
            "digest": hashlib.sha256(np.column_stack(commands).astype("<i4").tobytes()).digest()}


def group(members, rng):
    angles = {}
    counts = {"eligible": sum(row["counts"]["eligible"] for row in members),
              "restricted": sum(row["counts"]["restricted"] for row in members)}
    for angle in ("90", "180", "270"):
        angles[angle] = {key: float(np.mean([row["angle"][angle][key] for row in members]))
                         for key in members[0]["angle"][angle]}
        counts[angle] = {key: sum(row["counts"][angle][key] for row in members)
                         for key in members[0]["counts"][angle]}
    mid = {key: float(np.mean([row["midpoint"][key] for row in members]))
           for key in members[0]["midpoint"]}
    n = len(members)
    idx = rng.integers(n, size=(DRAWS, n))
    data = {key: [row["angle"]["180"][key] for row in members]
            for key in ("fraction_over_30ms", "median_absolute_ms")}
    data["three_minus_last_rr_fraction"] = [row["midpoint"]["three_minus_last_rr_fraction"]
                                            for row in members]
    ci = {key: np.quantile(np.asarray(values)[idx].mean(axis=1), [0.025, 0.975]).tolist()
          for key, values in data.items()}
    # Each record is a separate participant and receives the same weight.
    return {"participants": n,
            "onset_digest": hashlib.sha256(b"".join(row["digest"] for row in members)).hexdigest(),
            "annotation_counts": dict(sum(
                (row["annotations"] for row in members), Counter())),
            "sampling_hz_records": dict(Counter(str(row["fs"]) for row in members)),
            "cycle_counts": counts, "equal_subject_mean": angles,
            "midpoint_checks": mid, "midpoint_participant_bootstrap_95": ci}


def tone_durations(directory):
    root = ET.parse(directory / "article.xml")
    notes = " ".join(" ".join("".join(n.itertext()).split()) for n in root.findall(".//fn"))
    pair = re.search(r"used a (\d+) ms tone duration, but we have reduced this to (\d+) ms", notes)
    if pair is None:
        raise ValueError("Missing demonstration and release durations in paper footnote 2")
    result = {"paper_demonstration": int(pair[1]), "paper_described_release": int(pair[2])}
    for name, key in (("release.ino", "zenodo_v2_1_0"), ("later.ino", "october_2026_sketch")):
        source = (directory / name).read_text()
        tick = int(re.search(r"Tone\.begin\(ToneFunction, (\d+)\)", source)[1])
        count = int(re.search(r"toneWaveCount >= (\d+)", source)[1])
        assert "toneWaveCount += 1;" in source and "ToneState = HIGH;" in source
        result[key] = 2 * count * tick / 1000
    return result


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(v) for v in value]
    return round(value, 8) if isinstance(value, float) else value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = sources(args.directory, args.fetch)
    strata = {"young": [], "older": []}
    for record in records:
        stratum = {"y": "young", "o": "older"}[record[2]]
        strata[stratum].append(subject(args.directory / record))
    assert all(len(rows) == 20 for rows in strata.values())
    rng = np.random.default_rng(SEED)
    result = {"strata": {k: group(v, rng) for k, v in strata.items()},
              "tone_durations_ms": tone_durations(args.directory), "seed": SEED, "bootstrap_draws": DRAWS}
    args.out.write_text(json.dumps(rounded(result), sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
