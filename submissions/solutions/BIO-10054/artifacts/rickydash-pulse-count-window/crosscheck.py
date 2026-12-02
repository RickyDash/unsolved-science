"""Reconstruct pulse events, count their timestamps, and verify trial-table and bootstrap results."""

import argparse
import csv
import json
import math
import statistics
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import CubicSpline
from scipy.signal import find_peaks
from systole.detection import rr_artefacts


def detect(samples):
    """Rebuild the published rolling-threshold detector; share the pinned RR artefact rule."""
    native = np.arange(len(samples)) * (1/75)
    clock = np.arange(0, len(samples)/75, 0.001)
    value = np.interp(clock, native, samples)
    tail = clock > native[-1]
    value[tail] = samples[-1] + (clock[tail]-native[-1]) * (samples[-1]-samples[-2])/(native[-1]-native[-2])
    for edge in (0, -1):
        if value[edge] == 255:
            value[edge] = 254
    clipped = value == 255
    if clipped.any():
        good = np.flatnonzero(~clipped)
        value[clipped] = CubicSpline(good, value[good])(np.flatnonzero(clipped))
    enhanced = pd.Series(value).rolling(50, center=True).mean().pow(2)
    window = enhanced.rolling(750, center=True)
    centered = enhanced - (window.mean() + window.std())
    loc = find_peaks(centered.to_numpy(), height=0, distance=300)[0]
    extra = rr_artefacts(np.diff(loc))["extra"]
    return len(value), loc[np.r_[True, ~extra]]


def read_trials(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    return {int(r["nTrial"]): r for r in rows if r["Condition"] == "Count"}


def equal(calc, saved):
    np.testing.assert_allclose(calc, saved, rtol=0, atol=1e-8)


def median_interval(draws):
    cuts = statistics.quantiles(draws, n=40, method="inclusive")
    return [cuts[0], cuts[-1]]


def verify(root, saved):
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    assert commit == saved["source_commit"] == "2dc7db717612259b332fa3ef15e1630bb9f6aa0b"
    with (root/"data/hbc.txt").open() as f:
        summary = {(r["Subject"], int(r["nTrial"])): r for r in csv.DictReader(f)}
    subjects = sorted({p for p, _ in summary})
    by_person = []
    cohort_numerators, cohort_denominators = [], []
    ext, old_scores, new_scores, archived_scores, discrepancies, losses = [], [], [], [], [], []
    integer_edge_differences = 0
    for subject in subjects:
        folder = root/"data/raw/HBC"/subject
        ratings = read_trials(folder/"ratings.txt")
        published = read_trials(folder/"processed.txt")
        assert set(ratings) == set(published) == set(range(6))
        changes = []
        tracking_rows = []
        for i in sorted(ratings):
            measured = int(published[i]["Counts"])
            report = int(ratings[i]["Reported"])
            duration = int(ratings[i]["Duration"])
            merged = summary[subject, i]
            assert (measured, report, duration) == tuple(int(merged[k]) for k in ("Counts", "Reported", "Duration"))
            n, events = detect(np.load(folder/f"trial_{i}.npy", allow_pickle=False))
            # Count by stabbing a sorted list of event times, independently of array slicing.
            stop = math.trunc((n / 1000 - 3)*1000)
            start = math.floor(n / 1000 - (duration + 3))*1000
            nominal = stop - 1000*duration
            left, right = np.searchsorted(events, [start, stop])
            at_nominal = np.searchsorted(events, nominal)
            old, new = right-left, right-at_nominal
            exact_end = n-3000
            sample_bounds = [((exact_end-duration*1000)//1000)*1000, exact_end-duration*1000, exact_end]
            l, fixed, e = np.searchsorted(events, sample_bounds)
            integer_edge_differences += int((e-l, e-fixed) != (old, new))

            def score(count):
                return 1 - abs(report-count)/((report+count)/2)
            equal(score(measured), float(published[i]["Score"]))
            archived_scores.append(score(measured))
            old_scores.append(score(old))
            new_scores.append(score(new))
            ext.append(nominal-start)
            discrepancies.append(int(old-measured))
            losses.append(int(old-new))
            changes.append((old-new, score(new)-score(old)))
            tracking_rows.append((duration, report, measured, old, new))
        by_person.append(np.mean(changes, axis=0))
        centered = np.asarray(tracking_rows) - np.mean(tracking_rows, axis=0)
        time, reported, *references = centered.T
        tx = np.array([time @ ref for ref in references])
        cohort_numerators.append([reported @ ref for ref in references] - tx * (reported @ time) / (time @ time))
        cohort_denominators.append([ref @ ref for ref in references] - tx**2 / (time @ time))
    matrix = np.asarray(by_person)
    matched = np.asarray(discrepancies) == 0
    difference = np.asarray(new_scores) - old_scores
    n = len(subjects)
    assert n == saved["participants"] and len(losses) == saved["trials"]
    assert int(sum(matched)) == saved["matched_archived_counts"]
    assert Counter(map(str, discrepancies)) == saved["replay_minus_archived_count_histogram"]
    assert Counter(map(str, losses)) == saved["peaks_removed_histogram"]
    assert sum(losses) == saved["peaks_removed"]
    assert sum(x != 0 for x in losses) == saved["changed_trials"]
    assert sum(matched & (np.asarray(losses) != 0)) == saved["matched_and_changed_trials"]
    assert sum(matrix[:, 0] > 0) == saved["participants_with_any_change"]
    e = saved["start_extension_ms"]
    equal([min(ext), statistics.median(ext), statistics.mean(ext), max(ext), sum(x > 0 for x in ext)],
          [e[k] for k in ("min", "median", "mean", "max", "positive_duration_trials")])
    equal(np.mean(archived_scores), saved["published_mean_counting_score"])
    equal(np.mean(old_scores), saved["replayed_mean_counting_score"])
    equal(np.mean(new_scores), saved["nominal_mean_counting_score"])
    equal(np.mean(difference), saved["nominal_minus_replay_mean_score"])
    equal(np.mean(difference[matched]), saved["nominal_minus_archived_mean_score_on_matched_trials"])
    equal(statistics.mean(losses), saved["replay_minus_nominal_peaks_per_trial"])
    assert saved["seed"] == 30128000 and saved["participant_bootstrap_replicates"] == 9999
    rng = np.random.default_rng(30128000)
    draws = rng.integers(n, size=(9999, n))
    multiplicities = np.array([np.bincount(draw, minlength=n) for draw in draws])
    replicate = multiplicities @ matrix / n
    equal(median_interval(replicate[:, 0]), saved["mean_peaks_removed_bootstrap_95"])
    equal(median_interval(replicate[:, 1]), saved["mean_score_change_bootstrap_95"])
    numer, denom = np.array(cohort_numerators), np.array(cohort_denominators)
    slopes = numer.sum(axis=0)/denom.sum(axis=0)
    sx = saved["linked_excess_beat_sensitivity"]
    equal(slopes, [sx["published_count_slope"], sx["replay_count_slope"], sx["nominal_count_slope"]])
    equal(slopes[2]-slopes[1], sx["nominal_minus_replay_slope"])
    resampled = (multiplicities @ numer)/(multiplicities @ denom)
    equal(median_interval(resampled[:, 2]-resampled[:, 1]), sx["slope_change_paired_bootstrap_95"])
    print(f"PASS: per-participant files, independent peak reconstruction and timestamp search, all counts, "
          f"scores and intervals. Integer-only endpoint arithmetic changed {integer_edge_differences} trial count pairs.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", type=Path)
    cli.add_argument("result", type=Path)
    args = cli.parse_args()
    verify(args.sources, json.loads(args.result.read_text()))
