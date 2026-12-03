"""Select scored N2 windows before reading signals and compute paired nightly power changes."""

import csv
from io import StringIO
import math

import numpy as np
from scipy.signal import detrend, welch

from waveio import Recording, ShortWaveform


def rows(store, study, key):
    text = store.metadata(study, key).decode("utf-8-sig")
    return list(csv.DictReader(StringIO(text), delimiter="\t"))


def seconds_to_sample(sec, fs):
    return int(math.floor(sec * fs + 0.5))


def schedule(store, study, prefix):
    if study == "EESM19":
        scoring = rows(store, study, prefix + "scoring1_events.tsv")
        other = rows(store, study, prefix + "scoring2_events.tsv")
        second = np.array(
            [float(r["onset"]) for r in other if float(r["Scoring2"]) == 4]
        )
        score_key = "Scoring1"
    else:
        scoring = rows(store, study, prefix + "scoring_events.tsv")
        second = None
        score_key = "scoring_idx"
        if any(
            (int(float(r[score_key])) == 4) != (r["scoring"].strip() == "N2")
            for r in scoring
        ):
            raise ValueError("N2 code and label disagree")
    if any(float(r["duration"]) != 30 for r in scoring):
        raise ValueError("Expected 30-second PSG epochs")
    onset = np.array([float(r["onset"]) for r in scoring])
    labels = np.array([int(float(r[score_key])) for r in scoring])
    if np.any(np.diff(onset) <= 0):
        raise ValueError("Non-increasing PSG scores")
    sleep = onset[np.isin(labels, [2, 3, 4, 5])]
    if not len(sleep):
        return float(onset[0]), ([], []), (0, 0)
    start, end = sleep[0], sleep[-1] + 30
    third = (end - start) / 3
    candidates = [[], []]
    for t in onset[labels == 4]:
        left, right = t + 9, t + 21
        if second is not None and not np.any(
            (second <= left + 1e-6) & (second + 30 >= right - 1e-6)
        ):
            continue
        if right <= start + third + 1e-6:
            candidates[0].append(float(left))
        elif left >= end - third - 1e-6:
            candidates[1].append(float(left))
    sizes = tuple(map(len, candidates))
    if min(sizes) < 8:
        return float(onset[0]), ([], []), sizes
    selected = [
        [ts[(2 * i + 1) * len(ts) // 16] for i in range(8)] for ts in candidates
    ]
    return float(onset[0]), selected, sizes


def synchrony(store, study, prefix, scoring_start, selected):
    if study == "EESM19":
        return None, 0.0, []
    # The trigger TSVs store sample indices (250 samples/s), unlike the scoring
    # and dropout onsets, which store seconds. The shared scoring-start marker
    # supplies an independent cross-check on both the units and the time origin.
    files = ["PSGtrigger_events.tsv", "earEEGtrigger_events.tsv"]
    triggers = [
        np.array([float(r["onset"]) / 250 for r in rows(store, study, prefix + f)])
        for f in files
    ]
    scalp, ear = triggers
    if (
        len(scalp) < 3
        or len(scalp) != len(ear)
        or any(np.any(np.diff(x) <= 0) for x in triggers)
    ):
        return False, None, []
    anchor = np.argmin(np.abs(scalp - scoring_start))
    differences = ear - scalp
    max_drift = float(max(abs(differences - differences[anchor])))
    if (
        max(abs(scalp[anchor] - scoring_start), abs(ear[anchor] - scoring_start)) > 1
        or max_drift > 5
    ):
        return False, max_drift, []
    flat = [t for half in selected for t in half]
    if flat and (min(flat) < scalp[0] or max(flat) + 12 > scalp[-1]):
        return False, max_drift, []
    drops = [
        (float(r["onset"]), float(r["duration"]))
        for r in rows(store, study, prefix + "earEEGRecordingFailures_events.tsv")
    ]
    return (scalp, ear), max_drift, drops


def power(trace, fs):
    if not np.all(np.isfinite(trace)):
        return None
    if not 0.2 <= np.ptp(detrend(trace)) <= 250:
        return None
    frequencies, density = welch(
        trace,
        fs=fs,
        window="hann",
        nperseg=4 * fs,
        noverlap=2 * fs,
        detrend="linear",
        scaling="density",
    )
    value = float(density[(frequencies >= 0.5) & (frequencies <= 4)].sum() / 4)
    return value if value > 0 and math.isfinite(value) else None


def night(store, study, subject, session):
    prefix = subject + "/" + session + "/"
    origin, times, available = schedule(store, study, prefix)
    sync, drift, drops = synchrony(store, study, prefix, origin, times)
    report = {"status": "alignment", "available": available, "drift_seconds": drift}
    if sync is False:
        return report
    if not times[0]:
        report["status"] = "too_few_scored_N2"
        return report

    segments = []
    for half in times:
        for start in half:
            ear_start = (
                start
                if sync is None
                else float(np.interp(start + 6, sync[0], sync[1]) - 6)
            )
            failed = any(ear_start < t + d and t < ear_start + 12 for t, d in drops)
            segments.append((start, ear_start, failed))
    excluded_drop = sum(failed for _, _, failed in segments)
    report.update(scheduled_windows=len(segments), scheduled_drop_windows=excluded_drop)

    def channel_list(key):
        channels = rows(store, study, key)
        if any(r["units"] != "uV" for r in channels):
            raise ValueError("The amplitude quality rule requires microvolt units")
        return [r["name"] for r in channels]

    try:
        if study == "EESM19":
            scalp = ear = Recording(
                store, study, prefix, "PSG", channel_list("acq-PSG_channels.tsv")
            )
            left_names, right_names = ("ELB", "ELT"), ("ERB", "ERT")
        else:
            scalp = Recording(
                store, study, prefix, "PSG", channel_list(prefix + "PSG_channels.tsv")
            )
            ear = Recording(
                store,
                study,
                prefix,
                "earEEG",
                channel_list(prefix + "earEEG_channels.tsv"),
            )
            left_names, right_names = ("LB", "LT"), ("RB", "RT")
            if (scalp.fs, ear.fs) != (250, 250):
                raise ValueError(
                    "Trigger sample rate differs from the released protocol"
                )
    except ShortWaveform as exc:
        report.update(
            status="incomplete_waveform", actual_expected_bytes=list(exc.args)
        )
        return report
    left = [ear.channels.index(name) for name in left_names]
    right = [ear.channels.index(name) for name in right_names]
    electrodes = [scalp.channels.index(name) for name in ("F3", "M2", "F4", "M1")]
    waves = []
    used_start = []
    for start, ear_start, failed in segments:
        ear_pos = seconds_to_sample(ear_start, ear.fs)
        scalp_pos = seconds_to_sample(start, scalp.fs)
        used_start.append((scalp_pos, ear_pos))
        if failed:
            waves.append(None)
            continue
        x = scalp.segment(scalp_pos)
        y = x if ear is scalp else ear.segment(ear_pos)
        waves.append((x, y))

    def stable(i):
        okay = [
            pair is not None
            and np.isfinite(pair[1][:, i]).all()
            and np.ptp(pair[1][:, i]) > 0
            for pair in waves
        ]
        return min(sum(okay[:8]), sum(okay[8:])) >= 6

    left, right = [i for i in left if stable(i)], [i for i in right if stable(i)]
    report.update(
        {
            "sample_starts": used_start,
            "drop_windows": excluded_drop,
            "ear_leads": [[ear.channels[i] for i in q] for q in (left, right)],
        }
    )
    if not left or not right:
        report["status"] = "no_stable_ear"
        return report
    powers = np.full((16, 3), np.nan)
    for i, pair in enumerate(waves):
        if pair is None:
            continue
        x, y = pair
        signals = (
            y[:, left].mean(axis=1) - y[:, right].mean(axis=1),
            x[:, electrodes[0]] - x[:, electrodes[1]],
            x[:, electrodes[2]] - x[:, electrodes[3]],
        )
        for j, trace in enumerate(signals):
            value = power(trace, ear.fs if j == 0 else scalp.fs)
            if value is not None:
                powers[i, j] = value

    def change(cols, step, required):
        pair = powers[::step, cols]
        halves = np.split(pair, 2)
        clean = [q[np.isfinite(q).all(axis=1)] for q in halves]
        counts = tuple(map(len, clean))
        if min(counts) < required:
            return None, counts
        a, b = [np.median(q, axis=0) for q in clean]
        return np.log2(b / a).tolist(), counts

    primary, counts = change([0, 1], 1, 5)
    alternate, _ = change([0, 1], 2, 3)
    frontal, _ = change([0, 1, 2], 1, 5)
    report.update(
        {
            "status": "accepted"
            if primary is not None
            else "insufficient_paired_signal",
            "paired_counts": counts,
            "primary": primary,
            "alternate": alternate,
            "frontal": frontal,
        }
    )
    return report
