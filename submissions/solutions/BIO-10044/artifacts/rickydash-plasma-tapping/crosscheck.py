"""Verify the released MAT measurements and both validations by direct row-level SVD fits."""

import argparse
import hashlib
import json
import re
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path

import numpy as np

SOURCE = "https://modeldb.science/download/261624"
FILES_DIGEST = "f19f7fff7faad37de8263ec6ec96e2a6bda2d461b3be2405b6a719d5edb4e482"
MAT_TYPES = {1: "i1", 2: "u1", 3: "<i2", 4: "<u2", 5: "<i4", 6: "<u4",
             7: "<f4", 9: "<f8", 12: "<i8", 13: "<u8"}


def elements(blob):
    """Iterate padded MAT v5 subelements, including compact tags."""
    offset = 0
    while offset < len(blob):
        tag, = struct.unpack_from("<I", blob, offset)
        small_length = tag >> 16
        if small_length:
            yield tag & 0xffff, blob[offset + 4:offset + 4 + small_length]
            offset += 8
        else:
            length, = struct.unpack_from("<I", blob, offset + 4)
            yield tag, blob[offset + 8:offset + 8 + length]
            offset += 8 + (length + 7) // 8 * 8


def mat_arrays(raw):
    """Decode the four real column vectors in these compressed little-endian MAT files."""
    assert raw.startswith(b"MATLAB 5.0 MAT-file") and raw[126:128] == b"IM"
    offset = 128
    decoded = {}
    while offset < len(raw):
        tag, length = struct.unpack_from("<II", raw, offset)
        assert tag == 15
        body = zlib.decompress(raw[offset + 8:offset + 8 + length])
        offset += 8 + length
        ((matrix_tag, matrix),) = elements(body)
        assert matrix_tag == 14
        flags, dims, name, data = elements(matrix)
        assert flags[0] == 6 and dims[0] == 5 and name[0] == 1
        shape = struct.unpack("<ii", dims[1])
        values = np.frombuffer(data[1], dtype=MAT_TYPES[data[0]]).astype(float)
        assert shape[0] * shape[1] == len(values) and min(shape) == 1
        decoded[name[1].decode()] = values
    assert set(decoded) == {"tfreq", "t_dop", "Tapping_f", "y"}
    return decoded


def read_deposit(path):
    files = {}
    with zipfile.ZipFile(path) as z:
        for item in z.namelist():
            pattern = r"(?:^|/)graphic/(pazienteG([12])S(\d+)\.mat)$"
            match = re.search(pattern, item)
            if match:
                files[match[1]] = (int(match[2]), int(match[3]), z.read(item))
    hashes = "".join(f"{hashlib.sha256(files[k][2]).hexdigest()}  {k}\n" for k in sorted(files))
    assert len(files) == 26 and hashlib.sha256(hashes.encode()).hexdigest() == FILES_DIGEST
    return [mat_arrays(blob) for _, _, blob in sorted(files.values())]


def observation_matrix(cohort, lag):
    rows = []
    for subject, data in enumerate(cohort):
        tap_times, blood_times = data["tfreq"], data["t_dop"]
        baseline, = data["Tapping_f"][tap_times == 0]
        for minute, taps in zip(tap_times, data["Tapping_f"], strict=True):
            current = data["y"][blood_times == minute]
            chosen = data["y"][blood_times == minute - lag]
            if (0 < minute <= 180 and len(current) and len(chosen)
                    and np.isfinite([taps, current.item(), chosen.item()]).all()):
                rows.append((subject, minute, baseline, chosen.item(), taps))
    return np.array(rows)


def fits(rows, n, weights):
    person = rows[:, 0].astype(int)
    minutes, baseline, concentration, target = rows[:, 1:].T
    times = np.unique(minutes)
    # Explicit intercept and reference-category coding. Fit raw rows by weighted SVD.
    base = np.column_stack((np.ones(len(rows)), baseline, minutes[:, None] == times[1:]))
    augmented = np.column_stack((base, concentration))
    root_w = np.sqrt(weights[person] / np.bincount(person, minlength=n)[person])
    selected = np.flatnonzero(weights)
    squares, absolutes = [], []
    for subject in selected:
        test = person == subject
        train = (root_w > 0) & ~test
        errors = []
        for x in (base, augmented):
            coef, _, rank, _ = np.linalg.lstsq(x[train] * root_w[train, None],
                                               target[train] * root_w[train], rcond=None)
            assert rank == x.shape[1]
            errors.append(x[test] @ coef - target[test])
        squares.append(np.mean(np.square(errors), axis=1))
        absolutes.append(np.mean(np.abs(errors), axis=1))
    squares = np.array(squares)
    rmse = np.sqrt(np.average(squares, axis=0, weights=weights[selected]))
    mae = np.average(absolutes, axis=0, weights=weights[selected])
    return rmse, mae, int(np.count_nonzero(squares[:, 1] < squares[:, 0]))


def verify(path, expected):
    data = read_deposit(path)
    n = len(data)
    assert expected["seed"] == 250619 and expected["refitted_participant_bootstrap_replicates"] == 1999
    draws = np.random.default_rng(250619).multinomial(n, np.full(n, 1/n), 1999)
    for lag, label in ((0, "primary"), (30, "earlier_plasma_sensitivity")):
        actual = expected[label]
        rows = observation_matrix(data, lag)
        minute, counts = np.unique(rows[:, 1], return_counts=True)
        assert dict(zip(map(str, minute.astype(int)), counts, strict=True)) == actual["by_time_minutes"]
        frequencies = np.bincount(rows[:, 0].astype(int))
        assert [min(frequencies), max(frequencies)] == actual["paired_observations_per_participant_range"]
        assert len(frequencies) == n == actual["participants"] and len(rows) == actual["observations"]
        assert actual["plasma_lag_minutes"] == lag
        rmse, mae, better = fits(rows, n, np.ones(n))
        assert better == actual["participants_with_lower_mse_adding_plasma"]
        changes = []
        for weights in draws:
            values, _, _ = fits(rows, n, weights)
            changes.append(values[0] - values[1])
        ci = np.quantile(changes, [0.025, 0.975])
        observed = [*rmse, *mae, rmse[0] - rmse[1], *ci]
        reference = [actual["rmse_clock_and_baseline"], actual["rmse_adding_plasma"],
                     actual["mae_clock_and_baseline"], actual["mae_adding_plasma"],
                     actual["rmse_reduction"], *actual["rmse_reduction_percentile_95"]]
        np.testing.assert_allclose(observed, reference, rtol=0, atol=1e-8)
    print("PASS: original ModelDB measurements, independent MAT decoding, direct held-out fits "
          "and refitted bootstrap intervals for both comparisons.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("expected", type=Path)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        subprocess.run(["curl", "-fLsS", "--retry", "2", "--max-time", "60",
                        SOURCE, "-o", str(args.archive)], check=True)
    verify(args.archive, json.loads(args.expected.read_text()))
