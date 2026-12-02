"""Additional time-locked WSMF sensitivity computed directly from raw DOSE-I EEG."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from grades import analyze, pair_record, sources


BIN_WIDTH = 125 / 1024


def milliseconds(column):
    stamps = pd.to_datetime(column, format="ISO8601").to_numpy(dtype="datetime64[ms]")
    return (stamps - np.datetime64("2022-01-01", "ms")).astype("int64")


def raw_feature(stamps, samples, centers):
    keep = np.isfinite(samples)
    t = stamps[keep]
    x = samples[keep]
    assert np.all(np.diff(t) >= 0), "Reversed EEG timestamps in a channel"
    out = np.full(len(centers), np.nan)
    for i, center in enumerate(centers):
        start = center - 4000
        left = t.searchsorted(start)
        ts = t[left : left + 1024]
        window = x[left : left + 1024]
        if (
            len(ts) != 1024
            or ts[0] - start > 12
            or ts[-1] - ts[0] > 8250
            or np.min(np.diff(ts)) <= 0
            or np.max(np.diff(ts)) > 12
        ):
            continue
        if np.max(np.abs(window)) > 187.49:
            continue
        amplitude = np.abs(np.fft.rfft(window - window.mean()))[66:247] ** 0.4
        # The reference C loop reports the bin after crossing the target (bin 66 for zero power).
        half = amplitude.sum() / 2
        bin_number = 66 if half == 0 else 67 + np.searchsorted(np.cumsum(amplitude), half)
        out[i] = bin_number * BIN_WIDTH
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    sources(a.cache, False)
    case_tables = {}
    errors = []
    repeated_stamps = []
    availability = np.zeros((2, 2), dtype=int)
    with ZipFile(a.cache / "data.zip") as raw, ZipFile(a.cache / "pEEG.zip") as feat:
        for name in sorted(n for n in raw.namelist() if n.endswith(".csv")):
            key = Path(name).stem
            with raw.open(name) as f:
                data = pd.read_csv(
                    f, usecols=["Time", "Intellivue/EEG_1", "Intellivue/EEG_2", "MOAAS"]
                )
            t = milliseconds(data.Time)
            gaps = np.diff(t)
            assert np.all(gaps >= 0), "Reversed source timestamps"
            repeated_stamps.append(int((gaps == 0).sum()))
            assessed = data.MOAAS.notna().to_numpy()
            times = t[assessed]
            grades = data.MOAAS[assessed].to_numpy(int)
            centers, inv = np.unique(times // 1000 * 1000 - 10000, return_inverse=True)
            channels = np.array(
                [
                    raw_feature(t, data[column].to_numpy(float), centers)
                    for column in ["Intellivue/EEG_1", "Intellivue/EEG_2"]
                ]
            )
            number = np.isfinite(channels).sum(axis=0)
            direct = np.divide(
                np.nansum(channels, axis=0),
                number,
                out=np.full(len(centers), np.nan),
                where=number > 0,
            ).round(3)
            with feat.open(f"pEEG/pEEG/{key}_pEEG.csv") as f:
                pre = pd.read_csv(f, usecols=["Time", "WSMF30"])
            ts = milliseconds(pre.Time)
            ix = ts.searchsorted(times - 10000, side="right") - 1
            valid = (ix >= 0) & (times - 10000 - ts[ix] <= 1100)
            stored = np.where(valid, pre.WSMF30.to_numpy(float)[ix], np.nan)
            r = direct[inv]
            np.add.at(
                availability, (np.isfinite(stored).astype(int), np.isfinite(r).astype(int)), 1
            )
            both = np.isfinite(stored) & np.isfinite(r)
            errors.extend(r[both] - stored[both])
            case_tables[int(key[-3:])] = pair_record(times, grades, centers, direct, 10)
    order = sorted(
        case_tables, key=lambda i: hashlib.sha256(f"DOSE-I-ordinal-v1|{i:03d}".encode()).digest()
    )
    dif = np.asarray(errors)
    result = {
        "assessment_availability_rows_release_cols_raw_absent_present": availability.tolist(),
        "common_readings": len(dif),
        "duplicate_adjacent_raw_timestamps": sum(repeated_stamps),
        "records_with_duplicate_adjacent_raw_timestamps": sum(n > 0 for n in repeated_stamps),
        "mean_abs_difference_hz": float(np.abs(dif).mean()),
        "median_abs_difference_hz": float(np.median(np.abs(dif))),
        "within_one_fft_bin_plus_rounding": int((np.abs(dif) <= BIN_WIDTH + 0.001).sum()),
        "raw_sensitivity": analyze([case_tables[i] for i in order], True),
    }
    a.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
