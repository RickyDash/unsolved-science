"""Independently read these two SPSS files and verify the aggregate calculations."""
import argparse
import hashlib
import json
import math
import statistics
import struct
from collections import defaultdict
from pathlib import Path

import numpy as np  # Only the seeded bootstrap index sequence is shared.


def read_columns(path, expected_hash, requested):
    """Decode selected numeric slots in the two pinned SPSS $FL2 bytecode files.

    The format is documented at
    https://www.gnu.org/software/pspp/pspp-dev/html_node/System-File-Format.html
    """
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_hash:
        raise ValueError(f"Unexpected file digest for {path.name}")
    layout, width, compression, _, cases = struct.unpack_from("<5i", data, 64)
    bias, = struct.unpack_from("<d", data, 84)
    assert data[:4] == b"$FL2" and layout == 2 and compression == 1
    offset = 176
    short_names = []
    long_names = {}

    def integer():
        nonlocal offset
        value, = struct.unpack_from("<i", data, offset)
        offset += 4
        return value

    while True:
        kind = integer()
        if kind == 2:  # Variable dictionary.
            _, labelled, missing, _, _, short = struct.unpack_from("<5i8s", data, offset)
            offset += 28
            short_names.append(short.rstrip().decode("ascii"))
            if labelled:
                length = integer()
                offset += (length + 3) // 4 * 4
            offset += abs(missing) * 8
        elif kind == 3:  # Value labels, padded to eight-byte boundaries.
            for _ in range(integer()):
                length = data[offset + 8]
                offset += 8 + (length + 8) // 8 * 8
        elif kind == 4:  # Variable indices attached to those labels.
            count = integer()
            offset += 4 * count
        elif kind == 7:  # Extension record, including the long-name map.
            subtype, size, count = struct.unpack_from("<3i", data, offset)
            offset += 12
            end = offset + size * count
            if subtype == 13:
                pairs = data[offset:end].decode().split("\t")
                long_names.update(pair.split("=", 1) for pair in pairs if pair)
            offset = end
        elif kind == 999:
            assert integer() == 0
            break
        else:
            raise ValueError(f"Unexpected dictionary record {kind}")
    assert len(short_names) == width
    names = [long_names.get(s, s) for s in short_names]
    columns = {names.index(name): name for name in requested}
    values = {name: [] for name in requested}
    total = cases * width
    consumed = 0
    while consumed < total:
        instructions = data[offset:offset + 8]
        assert len(instructions) == 8
        offset += 8
        for opcode in instructions:
            if opcode == 0:
                continue
            if opcode == 252:
                raise ValueError("End of data before all cases were read")
            slot = consumed % width
            if opcode == 253:
                value, = struct.unpack_from("<d", data, offset)
                offset += 8
            elif opcode in (254, 255):
                value = math.nan
            else:
                value = opcode - bias
            if slot in columns:
                values[columns[slot]].append(value)
            consumed += 1
            if consumed == total:
                break
    return values, cases


def close(label, computed, reported, tolerance=1e-7):
    if not math.isclose(computed, reported, rel_tol=0, abs_tol=tolerance):
        raise ValueError(f"{label}: computed {computed}, report {reported}")


def derive(train, test):
    # Each pair is ECG-only and the archive's stored within-person difference.
    y1, d1 = zip(*train)
    x1 = [y + d for y, d in train]
    y2, d2 = zip(*test)
    offset = statistics.fmean(d1)
    mean_gap = statistics.fmean(d2)
    mean_squared_gap = statistics.fmean(d * d for d in d2)
    raw = math.sqrt(mean_squared_gap)
    corrected = math.sqrt(mean_squared_gap - 2 * offset * mean_gap + offset ** 2)
    baseline = statistics.fmean(y1)
    constant = math.sqrt(statistics.fmean((y - baseline) ** 2 for y in y2))
    lin = statistics.linear_regression(x1, y1)
    fitted = math.sqrt(statistics.fmean((lin.intercept + lin.slope * (y + d) - y) ** 2
                                        for y, d in test))
    # Individual reduction in squared error has the same sign as improvement in absolute error.
    reductions = [offset * (2 * d - offset) for d in d2]
    mae = statistics.fmean(map(abs, d2))
    corrected_mae = statistics.fmean(abs(d - offset) for d in d2)
    return {
        "training_offset": offset, "raw_rmse": raw, "offset_rmse": corrected,
        "rmse_gain": raw - corrected, "raw_mae": mae, "offset_mae": corrected_mae,
        "mae_gain": mae - corrected_mae, "raw_bias": mean_gap, "offset_bias": mean_gap - offset,
        "fraction_closer": sum(v > 0 for v in reductions) / len(test),
        "fraction_equal": sum(v == 0 for v in reductions) / len(test),
        "fraction_further": sum(v < 0 for v in reductions) / len(test),
        "constant_rmse": constant, "offset_gain_over_constant": constant - corrected,
        "slope": lin.slope, "intercept": lin.intercept, "fitted_rmse": fitted,
        "fitted_gain_over_offset": corrected - fitted,
        "negative_offset_predictions": sum(y + d < offset for y, d in test),
        "zero_floored_offset_rmse": math.sqrt(statistics.fmean(
            (max(y + d - offset, 0) - y) ** 2 for y, d in test)),
    }


def percentile(values, probability):
    ordered = sorted(values)
    location = probability * (len(ordered) - 1)
    i = math.floor(location)
    return ordered[i] + (location - i) * (ordered[i + 1] - ordered[i])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    reported = json.loads(args.result.read_text())
    specifications = [
        ("study1", "PulseOX_ACC", "PO_minus_ECG_ACC", 67,
         "285cca831cd7ad6e81b8393d3e659eb41e99ebc6a87b0d888c79fdb2e520e2b7"),
        ("study2", "HardClip_ACC", "HardClip_minus_ECG_ACC", 31,
         "68de723817640c9cfb6f8ba99d8a8419cc69281d8c9cf96654fa132a8c31a3b2"),
    ]
    samples = []
    for name, clip, gap, expected, checksum in specifications:
        wanted = [clip, "ECG_ACC", gap]
        if name == "study2":
            wanted.append("Softclip_ACC")
        cols, n = read_columns(args.source_dir / (name + ".sav"), checksum, wanted)
        pairs = []
        for x, y, d in zip(cols[clip], cols["ECG_ACC"], cols[gap], strict=True):
            assert all(map(math.isfinite, (x, y, d)))
            close("stored gap", x - y, d, 1e-10)
            pairs.append((y, d))
        assert n == len(pairs) == expected == reported[name]["source_rows"] == reported[name]["paired_n"]
        samples.append(pairs)
        gaps = cols[gap]
        dz = statistics.mean(gaps) / statistics.stdev(gaps)
        computed = {
            "clip_mean": statistics.mean(cols[clip]), "ecg_only_mean": statistics.mean(cols["ECG_ACC"]),
            "mean_gap": statistics.mean(gaps), "sd_gap": statistics.stdev(gaps),
            "paired_dz": dz, "paired_t": dz * math.sqrt(n),
            "spearman": statistics.correlation(cols[clip], cols["ECG_ACC"], method="ranked"),
        }
        for k, v in computed.items():
            close(name + " " + k, v, reported[name][k])
        if name == "study2":
            hard_soft = [x - s for x, s in zip(cols[clip], cols["Softclip_ACC"], strict=True)]
            hard_soft_dz = statistics.mean(hard_soft) / statistics.stdev(hard_soft)
            close("published adjacent hard-soft d", hard_soft_dz, 0.66, 0.0051)
    train, test = samples
    point = derive(train, test)
    assert point.keys() == reported["held_out"].keys()
    for k, v in point.items():
        close(k, v, reported["held_out"][k])
    for k in ("closer", "equal", "further"):
        assert round(point["fraction_" + k] * len(test)) == reported["people"][k]

    # Rounded means (Tables 1 and 2) and paired t (section 6.3) give an external check.
    paper_offset = 51.50 - 38.25
    paper_gap = 56.89 - 39.19
    paper_sd = paper_gap * math.sqrt(31) / 3.85
    paper_var = paper_sd ** 2 * 30 / 31
    paper_raw = math.sqrt(paper_var + paper_gap ** 2)
    paper_corrected = math.sqrt(paper_var + (paper_gap - paper_offset) ** 2)
    close("published-table raw RMSE", paper_raw, point["raw_rmse"], 0.05)
    close("published-table corrected RMSE", paper_corrected, point["offset_rmse"], 0.05)
    close("published paired t, Study One", reported["study1"]["paired_t"], 4.53, 0.0051)
    close("published paired t, Study Two", reported["study2"]["paired_t"], 3.85, 0.0051)

    draws = reported["bootstrap_draws"]
    assert draws == 9999 and reported["seed"] == 20772
    rng = np.random.Generator(np.random.PCG64(20772))
    train_ids = rng.integers(len(train), size=(draws, len(train)))
    test_ids = rng.integers(len(test), size=(draws, len(test)))
    series = defaultdict(list)
    for a, b in zip(train_ids, test_ids, strict=True):
        estimates = derive([train[i] for i in a], [test[i] for i in b])
        for key in reported["two_sample_percentile_95"]:
            series[key].append(estimates[key])
    for k, values in series.items():
        for p, endpoint in zip((0.025, 0.975), reported["two_sample_percentile_95"][k], strict=True):
            close(k + " bootstrap", percentile(values, p), endpoint)
    print(f"Verified two SPSS decodes, all 98 score pairs, published t values, all point estimates "
          f"and {len(series)} intervals from {draws} two-sample refits.")
    print(f"Rounded publication tables recover RMSE {paper_raw:.3f} to {paper_corrected:.3f}. "
          f"The adjacent Study Two hard-soft paired d_z is {hard_soft_dz:.3f}.")


if __name__ == "__main__":
    main()
