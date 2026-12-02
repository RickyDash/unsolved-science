"""Check annotations and compile the arithmetic directly from the pinned device sketch."""
import argparse
import collections
import ctypes
import hashlib
import json
import math
import re
import statistics as st
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np


def annotated(path):
    """Read the MIT annotation format without WFDB. Return contiguous normal-beat windows."""
    codes = {1: "N", 5: "V", 9: "S", 13: "Q", 18: "s", 28: "+", 30: "?", 41: "r"}
    data = path.read_bytes()
    counts = collections.Counter()
    buf = collections.deque(maxlen=5)
    windows = []
    pos = stamp = 0
    while pos < len(data):
        word, = struct.unpack_from("<H", data, pos)
        pos += 2
        if word == 0:
            break
        code, delta = divmod(word, 1024)
        if code == 59:  # signed long time skip, high 16-bit word first
            hi, lo = struct.unpack_from("<HH", data, pos)
            pos += 4
            skip = (hi << 16) + lo
            stamp += skip - (1 << 32) if skip >= 1 << 31 else skip
            continue
        if code == 63:  # padded auxiliary string
            pos += delta + delta % 2
            continue
        if code in (60, 61, 62):  # subtype, channel and number
            continue
        stamp += delta
        sym = codes[code]
        counts[sym] += 1
        if sym in ("+", "s"):
            continue
        if sym != "N":
            buf.clear()
            continue
        buf.append(stamp)
        if len(buf) == 5:
            windows.append(tuple(buf))
    return np.asarray(windows, dtype=np.int64), counts


def timer_function(sketch, label):
    # Only the small, hash-pinned tone callback is compiled here.
    function = re.search(r"void ToneFunction\(\)\s*\{.*?\n\}", sketch, re.S).group()
    tick = int(re.search(r"Tone\.begin\(ToneFunction, (\d+)\)", sketch)[1])
    return f"""
namespace {label} {{
constexpr int LOW=0, HIGH=1, OUTPUT_PIN_AO=0;
int ToneState=LOW, toneWaveCount=0;
bool finished=false;
struct Timer {{ void end() {{ finished=true; }} }} Tone;
void digitalWriteFast(int, int) {{}}
{function}
}}
extern "C" int {label}_duration_us() {{
    int callbacks=0;
    while (!{label}::finished && callbacks < 10000) {{
        {label}::ToneFunction();
        callbacks++;
    }}
    return callbacks * {tick};
}}
"""


def compile_source(directory, tmp):
    archived = (directory / "release.ino").read_bytes()
    later = (directory / "later.ino").read_bytes()
    assert hashlib.sha256(archived).hexdigest() == "24e27365881898599894f2c461cebb33da7bd1983d34fb8d007511e3b0772931"
    assert hashlib.sha256(later).hexdigest() == "36e307bf23713c20f2b43696a1dd77552a84652ab7e47e571f8787ee46e0469e"
    old_text, new_text = [b.decode().replace("\r\n", "\n") for b in (archived, later)]
    start = old_text.index("HRP_Vals[HRP_DataPoints] = HRP_Interval;")
    end = old_text.index("prevTime = startTime;", start)
    # The early-arrival clock loop is represented separately by the measured next R timestamp.
    code = """
#include <algorithm>
#include <cstdint>
inline void readEncoder() {}  // Hold the dial at a preset position.
extern "C" void replay(int n, int encoderValue, const int32_t* rr, int32_t* out) {
    const int HRP_DataPoints=3;
    for (int row=0; row<n; ++row) {
        unsigned HRP_Vals[7]={0,1000,1000,1000};
        unsigned AveHRP=0, HRP_Vals_Total=0;
        int32_t toneDelayTime=0;
        for (int i=0; i<3; ++i) {
            unsigned HRP_Interval=rr[4*row+i];
""" + old_text[start:end] + """
        }
        out[4*row]=AveHRP;
        out[4*row+1]=(encoderValue * AveHRP) / 8192;
        out[4*row+2]=toneDelayTime;
        out[4*row+3]=std::min(toneDelayTime, rr[4*row+3]);
    }
}
""" + timer_function(old_text, "archive") + timer_function(new_text, "october")
    source, lib = tmp / "replay.cpp", tmp / "replay.so"
    source.write_text(code)
    subprocess.run(["c++", "-std=c++11", "-O2", "-shared", "-fPIC", str(source), "-o", str(lib)], check=True)
    compiled = ctypes.CDLL(str(lib))
    int_array = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
    compiled.replay.argtypes = [ctypes.c_int, ctypes.c_int, int_array, int_array]
    compiled.replay.restype = None
    return compiled


def quantile(values, probability):
    ordered = sorted(values)
    pos = probability * (len(ordered) - 1)
    i = math.floor(pos)
    return ordered[i] + (pos - i) * (ordered[math.ceil(pos)] - ordered[i])


def one_record(directory, record, device):
    beat, symbols = annotated(directory / (record + ".ecg"))
    fs = int((directory / (record + ".hea")).read_text().splitlines()[0].split()[2])
    raw = np.diff(beat, axis=1)
    ms = np.ascontiguousarray(np.diff(beat * 1000 // fs, axis=1), dtype=np.int32)
    ok = ((raw.min(axis=1) * 1000 >= 400 * fs) & (raw.max(axis=1) * 1000 <= 1500 * fs))
    counts = {"eligible": len(ms), "restricted": int(sum(ok))}
    midpoint, angles, commands = {}, {}, []
    for quarter in (1, 2, 3):
        out = np.empty_like(ms)
        device.replay(len(ms), 8192 * quarter // 4, ms, out)
        avg, scheduled, capped, actual = out.T
        commands.append(actual.copy())
        time = 1000 * raw[:, 3]
        # Compare integer numerators before converting to real-valued milliseconds.
        diff = 4 * fs * actual.astype(np.int64) - quarter * time
        magnitude = abs(diff)
        err = (diff / (4 * fs)).tolist()
        abs_err = [abs(v) for v in err]
        misses = magnitude > 120 * fs
        name = str(90 * quarter)
        angles[name] = {"fraction_over_30ms": int(sum(misses)) / len(ms),
                        "median_signed_ms": st.median(err), "median_absolute_ms": st.median(abs_err),
                        "p90_absolute_ms": quantile(abs_err, 0.9)}
        counts[name] = {"over_30ms": int(sum(misses)), "previous_rr_caps": int(sum(scheduled != capped)),
                        "next_rwave_caps": int(sum(capped != actual))}
        if quarter == 2:
            persistence = np.minimum(ms[:, 2] // 2, ms[:, 3])
            baseline = int(sum(abs(4 * fs * persistence.astype(np.int64) - 2 * time) > 120 * fs)) / len(ms)
            midpoint = {"last_rr_fraction_over_30ms": baseline,
                        "three_minus_last_rr_fraction": angles[name]["fraction_over_30ms"] - baseline,
                        "restricted_fraction_over_30ms": int(sum(misses & ok)) / int(sum(ok)),
                        "period_median_signed_ms": st.median((avg.astype(np.int64) * fs - time).tolist()) / fs}
            for threshold in (20, 26, 34, 200):
                midpoint[f"fraction_over_{threshold}ms"] = int(sum(magnitude > 4 * fs * threshold)) / len(ms)
    digest = hashlib.sha256(np.column_stack(commands).astype("<i4").tobytes()).digest()
    return angles, midpoint, counts, symbols, fs, digest


def exactish(a, b):
    if not math.isclose(a, b, rel_tol=0, abs_tol=1e-7):
        raise ValueError(f"Computed {a}, archived {b}")


def check_group(rows, reported, rng):
    assert len(rows) == reported["participants"] == 20
    assert hashlib.sha256(b"".join(row[5] for row in rows)).hexdigest() == reported["onset_digest"]
    assert dict(sum((row[3] for row in rows), collections.Counter())) == reported["annotation_counts"]
    assert dict(collections.Counter(str(row[4]) for row in rows)) == reported["sampling_hz_records"]
    for k in ("eligible", "restricted"):
        assert sum(row[2][k] for row in rows) == reported["cycle_counts"][k]
    for angle, metrics in reported["equal_subject_mean"].items():
        for key, value in metrics.items():
            exactish(st.fmean(row[0][angle][key] for row in rows), value)
        for key, count in reported["cycle_counts"][angle].items():
            assert sum(row[2][angle][key] for row in rows) == count
    for key, val in reported["midpoint_checks"].items():
        exactish(st.fmean(row[1][key] for row in rows), val)
    ix = rng.integers(20, size=(9999, 20)).tolist()
    for key, interval in reported["midpoint_participant_bootstrap_95"].items():
        metric = [r[1][key] if key in r[1] else r[0]["180"][key] for r in rows]
        means = [st.fmean(metric[j] for j in sample) for sample in ix]
        for prob, val in zip((0.025, 0.975), interval, strict=True):
            exactish(quantile(means, prob), val)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    assert result["seed"] == 10054 and result["bootstrap_draws"] == 9999
    directory = args.directory
    manifest = (directory / "SHA256SUMS.txt").read_bytes()
    assert hashlib.sha256(manifest).hexdigest() == "2bb7ba43abd719ab0814061976b25117f878f2f19e0b56acf2faf6d04630165f"
    checksums = dict(reversed(s.split()) for s in manifest.decode().splitlines())
    records = sorted(p.stem for p in directory.glob("*.ecg"))
    with tempfile.TemporaryDirectory() as tmp:
        compiled = compile_source(directory, Path(tmp))
        times = result["tone_durations_ms"]
        assert compiled.archive_duration_us() == 1000 * times["zenodo_v2_1_0"] == 200000
        assert compiled.october_duration_us() == 1000 * times["october_2026_sketch"] == 20000
        assert (times["paper_demonstration"], times["paper_described_release"]) == (200, 30)
        rng = np.random.Generator(np.random.PCG64(10054))
        for group, letter in (("young", "y"), ("older", "o")):
            rows = []
            for record in (r for r in records if r[2] == letter):
                for suffix in (".ecg", ".hea"):
                    f = directory / (record + suffix)
                    assert hashlib.sha256(f.read_bytes()).hexdigest() == checksums[f.name]
                rows.append(one_record(directory, record, compiled))
            check_group(rows, result["strata"][group], rng)
    print("Verified all timing commands from the pinned Arduino arithmetic, both tone callbacks, "
          "40 independent annotation decodes, all aggregate outcomes and six bootstrap intervals.")


if __name__ == "__main__":
    main()
