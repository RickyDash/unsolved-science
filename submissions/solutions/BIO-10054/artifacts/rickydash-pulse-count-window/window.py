"""Quantify the effect of whole-second start rounding on the Aarhus pulse-count reference."""

import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
from collections import Counter, defaultdict
from importlib.metadata import distribution
from pathlib import Path

import numpy as np
from systole.detection import oxi_peaks

COMMIT = "2dc7db717612259b332fa3ef15e1630bb9f6aa0b"
REPO = "https://github.com/embodied-computation-group/CardioceptionPaper.git"
INPUT_DIGEST = "c05a9977ae1a4985fc7ebc683f3490b6592ce65c178790607a13e1d0b449df06"
SEED = 30128000
BOOTSTRAPS = 9999


def fetch_sources(target):
    if target.exists() and any(target.iterdir()):
        # analyze() verifies every used file, including the source notebook, before computation.
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        checkout = Path(staging) / "source"
        subprocess.run(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout",
                        "--depth=1", REPO, str(checkout)], check=True)
        def git(*args):
            return subprocess.run(["git", "-C", str(checkout), *args], check=True)
        git("fetch", "--quiet", "--depth=1", "--filter=blob:none", "origin", COMMIT)
        git("sparse-checkout", "init", "--no-cone")
        git("sparse-checkout", "set", "--no-cone", "/data/raw/HBC/", "/data/hbc.txt",
            "/code/HeartBeatCounting.ipynb")
        git("checkout", "--quiet", "--detach", COMMIT)
        checkout.replace(target)


def sources(root):
    with (root / "data/hbc.txt").open() as f:
        rows = list(csv.DictReader(f))
    paths = ["data/hbc.txt", "code/HeartBeatCounting.ipynb"]
    for row in rows:
        if row["Condition"] != "Count":
            raise ValueError("Unexpected task condition")
        paths.append(f"data/raw/HBC/{row['Subject']}/trial_{int(row['nTrial'])}.npy")
    if len(paths) != len(set(paths)):
        raise ValueError("Duplicate raw trial path")
    digest = hashlib.sha256()
    for name in sorted(paths):
        file_hash = hashlib.sha256((root / name).read_bytes()).hexdigest()
        digest.update(f"{file_hash}  {name}\n".encode())
    if digest.hexdigest() != INPUT_DIGEST:
        raise ValueError("Raw waveforms, trial table or preprocessing version differ")
    return list(zip(rows, paths[2:], strict=True))


def counting_score(reported, detected):
    return 1 - 2*abs(detected-reported)/(reported+detected)


def fmt(value):
    return round(float(value), 8)


def linked_tracking_sensitivity(people, draws):
    """Apply the previously checked count-versus-duration estimator to all three references."""
    products, squares = [], []
    for rows in people:
        values = np.asarray(rows)
        duration, reported = values[:, 2], values[:, 3]
        predictors = np.column_stack((np.ones(len(rows)), duration))
        references = values[:, 4:7]  # released, original-window replay, nominal-window replay
        residual = references - predictors @ np.linalg.lstsq(predictors, references, rcond=None)[0]
        products.append(reported @ residual)
        squares.append(np.sum(residual**2, axis=0))
    products, squares = np.asarray(products), np.asarray(squares)
    slopes = products.sum(axis=0) / squares.sum(axis=0)
    sampled = products[draws].sum(axis=1) / squares[draws].sum(axis=1)
    return {
        "published_count_slope": fmt(slopes[0]),
        "replay_count_slope": fmt(slopes[1]),
        "nominal_count_slope": fmt(slopes[2]),
        "nominal_minus_replay_slope": fmt(slopes[2]-slopes[1]),
        "slope_change_paired_bootstrap_95": [fmt(k) for k in np.quantile(sampled[:, 2]-sampled[:, 1], [0.025, 0.975])],
    }


def analyze(root):
    detector = distribution("systole")
    code = Path(detector.locate_file("systole/detection.py")).read_bytes()
    if detector.version != "0.1.3" or hashlib.sha256(code).hexdigest() != "26185147f2a15d6fd1071adc9453d6d34b579694462c3fe7ffdc865ec965d8c1":
        raise ValueError("Use the pinned Systole 0.1.3 detector from PyPI")
    people = defaultdict(list)
    extents, removed, published, replay, nominal, matches = [], [], [], [], [], []
    for row, filename in sources(root):
        signal = np.load(root / filename, allow_pickle=False)
        resampled, peaks = oxi_peaks(signal, clean_extra=True)
        duration = int(row["Duration"])
        archived = int(row["Counts"])
        report = int(row["Reported"])
        if abs(counting_score(report, archived) - float(row["Score"])) > 1e-12:
            raise ValueError("Released score disagrees with the released counts")
        seconds = len(resampled)/1000
        start = int(seconds-(3+duration))*1000
        end = int((seconds-3)*1000)
        fixed_start = end - duration*1000
        if not (0 <= start <= fixed_start < end <= len(peaks)):
            raise ValueError("Unexpected ordering of source window endpoints")
        old = int(peaks[start:end].sum())
        new = int(peaks[fixed_start:end].sum())
        old_score, new_score = counting_score(report, old), counting_score(report, new)
        people[row["Subject"]].append((old-new, new_score-old_score, duration, report, archived, old, new))
        extents.append(fixed_start-start)
        removed.append(old-new)
        published.append(float(row["Score"]))
        replay.append(old_score)
        nominal.append(new_score)
        matches.append(old-archived)

    delta = np.asarray(nominal) - replay
    matched = np.asarray(matches) == 0
    changed = np.asarray(removed) != 0
    per_person = [people[k] for k in sorted(people)]
    if any(len(rows) != 6 for rows in per_person):
        raise ValueError("Six trials expected per person")
    removed_per_person = np.array([np.mean([v[0] for v in rows]) for rows in per_person])
    score_change = np.array([np.mean([v[1] for v in rows]) for rows in per_person])
    draws = np.random.default_rng(SEED).integers(len(people), size=(BOOTSTRAPS, len(people)))
    def bootstrap(values):
        return [fmt(x) for x in np.quantile(values[draws].mean(axis=1), [0.025, 0.975])]
    return {
        "source_commit": COMMIT, "input_digest_sha256": INPUT_DIGEST,
        "seed": SEED, "participant_bootstrap_replicates": BOOTSTRAPS,
        "participants": len(people), "trials": len(removed),
        "matched_archived_counts": int(matched.sum()),
        "replay_minus_archived_count_histogram": dict(sorted(Counter(map(str, matches)).items())),
        "start_extension_ms": {
            "min": min(extents), "median": fmt(np.median(extents)), "mean": fmt(np.mean(extents)), "max": max(extents),
            "positive_duration_trials": sum(x > 0 for x in extents),
        },
        "peaks_removed_histogram": dict(sorted(Counter(map(str, removed)).items())),
        "peaks_removed": int(sum(removed)),
        "changed_trials": int(changed.sum()), "matched_and_changed_trials": int(np.sum(matched & changed)),
        "participants_with_any_change": int(np.sum(removed_per_person > 0)),
        "replay_minus_nominal_peaks_per_trial": fmt(np.mean(removed)),
        "mean_peaks_removed_bootstrap_95": bootstrap(removed_per_person),
        "published_mean_counting_score": fmt(np.mean(published)),
        "replayed_mean_counting_score": fmt(np.mean(replay)),
        "nominal_mean_counting_score": fmt(np.mean(nominal)),
        "nominal_minus_replay_mean_score": fmt(delta.mean()),
        "mean_score_change_bootstrap_95": bootstrap(score_change),
        "nominal_minus_archived_mean_score_on_matched_trials": fmt(delta[matched].mean()),
        "linked_excess_beat_sensitivity": linked_tracking_sensitivity(per_person, draws),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", type=Path)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.fetch:
        fetch_sources(args.sources)
    args.out.write_text(json.dumps(analyze(args.sources), indent=2, allow_nan=False) + "\n")
