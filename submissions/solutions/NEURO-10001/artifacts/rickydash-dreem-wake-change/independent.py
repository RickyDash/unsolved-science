"""Verify the aggregate report from original MAT v5 bytes, independently of SciPy."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean
import struct
import zlib

import numpy as np


def mat_vectors(path):
    data = path.read_bytes()
    if data[124:128] != b"\x00\x01IM":
        raise ValueError("Expected a little-endian MATLAB v5 header")
    out = {}
    outer = 128
    while outer < len(data):
        kind, count = struct.unpack_from("<II", data, outer)
        assert kind == 15
        matrix = zlib.decompress(data[outer + 8:outer + 8 + count])
        outer += 8 + count  # miCOMPRESSED entries have no alignment padding.
        assert struct.unpack_from("<II", matrix) == (14, len(matrix) - 8)
        fields = []
        i = 8
        while i < len(matrix):
            fmt, size = struct.unpack_from("<II", matrix, i)
            assert 1 <= fmt <= 18
            fields.append((fmt, matrix[i + 8:i + 8 + size]))
            i += 8 + (size + 7) // 8 * 8
        assert len(fields) == 4 and [v[0] for v in fields[:3]] == [6, 5, 1]
        name = fields[2][1].decode("ascii")
        value = fields[3][1]
        dim = struct.unpack("<ii", fields[1][1])
        assert 1 in dim and len(value) == dim[0] * dim[1]
        if name in ("expert_label", "dreem_label"):
            assert fields[3][0] == 2 and max(value) <= 5
            out[name] = value
        elif name == "recStart":
            assert fields[3][0] == 16
            out[name] = datetime.fromisoformat(value.decode("ascii"))
        else:
            raise ValueError("Unexpected MAT array")
    assert len(out) == 3
    return out


def close(a, b):
    assert isclose(a, b, rel_tol=1e-11, abs_tol=1e-11), (a, b)


def check(root, result):
    manifest = (root / "SHA256SUMS.txt").read_bytes()
    assert sha256(manifest).hexdigest() == "13333dff4d4640167435188bc6019c1782684b96d09838cb7e7b3ad005a51460"
    staged = Counter()
    readers = defaultdict(dict)
    mismatches = []
    nights = 0
    for line in manifest.decode().splitlines():
        digest, path = line.split()
        if not path.endswith("/labels.mat"):
            continue
        file = root / path
        assert sha256(file.read_bytes()).hexdigest() == digest
        v = mat_vectors(file)
        automatic = v["dreem_label"]
        expert = v["expert_label"]
        person, index, _ = path.split("/")
        equal = len(automatic) == len(expert)
        if not equal:
            mismatches.append([len(automatic), len(expert)])
        common = Counter(zip(automatic, expert))
        if equal:
            staged.update(common)
        n = sum(value for (a, e), value in common.items() if 5 not in (a, e))
        na = sum(common[0, e] for e in range(5))
        ne = sum(common[a, 0] for a in range(5))
        # Error extremes allow either scorer's unknowns to be sleep or wake.
        total = sum(common.values())
        lo = sum(((a == 0) - (e in (0, 5))) * v for (a, e), v in common.items()) * 100 / total
        hi = sum(((a in (0, 5)) - (e == 0)) * v for (a, e), v in common.items()) * 100 / total
        readers[person][int(index)] = (
            [Fraction(100 * na, n), Fraction(100 * ne, n)], [Fraction(na, 2), Fraction(ne, 2)],
            (v["recStart"] - timedelta(hours=12)).date(), equal, (lo, hi),
        )
        nights += 1
    assert sorted(mismatches) == result["unequal_label_lengths_auto_expert"]
    assert result["people"] == len(readers) and result["nights"] == nights
    assert [[staged[a, e] for e in range(6)] for a in range(6)] == result["stage_table_auto_rows_expert_columns"]
    for mode, variants in result["analyses"].items():
        for idx, field in enumerate(("wake_percent", "wake_minutes")):
            expected = variants[field]
            signs = Counter()
            totals = []
            extents = []
            pairs = 0
            for person in sorted(readers):
                seq = sorted(readers[person].items())
                possible = list(combinations(seq, 2))
                errors, zeros, auto_power, inner_products, lower, upper = [], [], [], [], [], []
                indices = [i for i, _ in seq]
                for (i, u), (j, v) in possible:
                    if mode != "shared_prefix" and not (u[3] and v[3]):
                        continue
                    if mode == "first_last":
                        if (i, j) != (indices[0], indices[-1]):
                            continue
                    elif mode != "all" and indices.index(j) - indices.index(i) != 1:
                        continue
                    if mode == "overnight_day" and (v[2] - u[2]).days != 1:
                        continue
                    a, e = (y - x for x, y in zip(u[idx], v[idx]))
                    zeros.append(e * e)
                    errors.append(a - e)
                    auto_power.append(a * a)
                    inner_products.append(a * e)
                    if a and e:
                        outcome = "same" if a * e > 0 else "opposite"
                    elif a:
                        outcome = "expert_tied"
                    elif e:
                        outcome = "device_tied"
                    else:
                        outcome = "both_tied"
                    signs[outcome] += 1
                    diff_lo, diff_hi = v[4][0] - u[4][1], v[4][1] - u[4][0]
                    lower.append(max(diff_lo, 0, -diff_hi) ** 2)
                    upper.append(max(-diff_lo, diff_hi) ** 2)
                if errors:
                    totals.append([mean(v * v for v in errors), mean(zeros), mean(abs(v) for v in errors),
                                   mean(auto_power), mean(inner_products)])
                    extents.append([mean(lower), mean(upper)])
                    pairs += len(errors)
            assert expected["pairs"] == pairs and expected["people"] == len(totals)
            assert signs == expected["direction_pairs"]
            mse, zero_mse, mae, power, covariance = map(mean, zip(*totals))
            rmse, no_change = sqrt(mse), sqrt(zero_mse)
            close(expected["device_rmse"], rmse)
            close(expected["zero_change_rmse"], no_change)
            close(expected["mae"], float(mae))
            close(expected["rmse_improvement"], no_change - rmse)
            close(expected["rms_device_change"], sqrt(power))
            close(expected["reference_perturbation_radius"], float(covariance - power / 2) / sqrt(power))
            if mode == "adjacent":
                if idx == 0:
                    for k, col in enumerate(zip(*extents)):
                        close(sqrt(mean(col)), result["all_epoch_change_rmse_outer_bounds_pp"][k])
                moments = np.array([row[:2] for row in totals], dtype=float)
                draws = np.random.Generator(np.random.PCG64(20772))
                samples = []
                for _ in range(10000):
                    counts = np.bincount(draws.integers(len(totals), size=len(totals)), minlength=len(totals))
                    d, z = (counts @ moments / len(totals)) ** 0.5
                    samples.append((d, z, z - d))
                for col, key in zip(zip(*samples), ("device_rmse", "zero_change_rmse", "rmse_improvement")):
                    values = sorted(col)
                    for prob, target in zip([0.025, 0.975], expected[key + "_interval95"]):
                        pos = (len(values) - 1) * prob
                        k = int(pos)
                        close(values[k] + (pos - k) * (values[k + 1] - values[k]), target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    check(args.data, json.loads(args.results.read_bytes()))
    print("Independent MAT reader, aggregate stage table, all change comparisons, sensitivity bounds and paired intervals passed.")
