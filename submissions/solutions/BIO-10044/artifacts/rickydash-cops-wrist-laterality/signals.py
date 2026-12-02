"""Bilateral 5-minute activity windows from the original COPS 100 Hz wrist recordings."""

from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.signal import butter, sosfiltfilt

RATE = 100
MINUTE = 60 * RATE
WINDOW = 5 * MINUTE
GRID = 60 * MINUTE
BANDS = ((4, 8), (0.1, 3))
FILTERS = [butter(4, band, btype="bandpass", fs=RATE, output="sos") for band in BANDS]


def clock_ms(series):
    raw = np.asarray(series, dtype="S12")
    c = raw.view(np.uint8).reshape(-1, 12).astype(np.int32)
    if not (np.all(c[:, [2, 5]] == ord(":")) and np.all(c[:, 8] == ord("."))):
        raise ValueError("Unexpected timestamp layout")
    digits = c[:, [0, 1, 3, 4, 6, 7, 9, 10, 11]] - ord("0")
    if np.any((digits < 0) | (digits > 9)):
        raise ValueError("Nonnumeric timestamp")
    multipliers = np.array([36_000_000, 3_600_000, 600_000, 60_000, 10_000, 1000, 100, 10, 1])
    return digits @ multipliers


def wrist_windows(path, end_hour):
    with ZipFile(path) as archive:
        members = [name for name in archive.namelist() if Path(name).suffix.lower() == ".csv"]
        if len(members) != 1:
            raise ValueError("Expected one CSV per wrist-hour ZIP")
        with archive.open(members[0]) as stream:
            frame = pd.read_csv(
                stream,
                sep=";",
                usecols=["Time", "X", "Y", "Z"],
                dtype={"Time": str, "X": float, "Y": float, "Z": float},
            )
    elapsed = (clock_ms(frame["Time"]) - (end_hour - 1) * 3_600_000) % 86_400_000
    # Files label their first 10 ms bin by its right edge, including 00:00 at midnight.
    keep = (elapsed > 0) & (elapsed <= 3_600_000)
    ticks = elapsed[keep]
    result = np.full((len(BANDS), 56), np.nan)
    if len(ticks) == 0 or np.any(ticks % 10) or np.any(np.diff(ticks) <= 0):
        return result
    slots = ticks // 10 - 1
    xyz = np.full((GRID, 3), np.nan)
    xyz[slots] = frame.loc[keep, ["X", "Y", "Z"]].to_numpy()
    valid = np.isfinite(xyz).all(axis=1)
    edges = np.flatnonzero(np.diff(np.r_[False, valid, False]))
    starts = np.arange(56) * MINUTE
    for lo, hi in edges.reshape(-1, 2):
        good = (starts >= lo) & (starts + WINDOW <= hi)
        if not np.any(good):
            continue
        for index, filt in enumerate(FILTERS):
            filtered = sosfiltfilt(filt, xyz[lo:hi], axis=0)
            norm = np.sqrt(np.sum(filtered**2, axis=1))
            summed = np.r_[0.0, np.cumsum(norm)]
            within = starts[good] - lo
            result[index, good] = (summed[within + WINDOW] - summed[within]) / WINDOW
    return result


def bilateral(directory, hour):
    windows = np.stack(
        [wrist_windows(directory / name, hour.end) for name in (hour.left, hour.right)]
    )
    aligned = np.all(np.isfinite(windows), axis=(0, 1))
    if sum(aligned) < 50:
        return int(sum(aligned)), None
    medians = np.median(windows[:, :, aligned], axis=-1)
    if np.any(medians <= 0):
        return int(sum(aligned)), None
    return int(sum(aligned)), np.log2(medians[1] / medians[0])
