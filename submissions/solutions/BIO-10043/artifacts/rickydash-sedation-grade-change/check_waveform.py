"""Independent raw waveform and text-clock check of waveform-result.json."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from verify import close, near, verify_results


def frequency(volts):
    spec = np.fft.fft(volts - np.mean(volts))[66:247]
    weights = (spec.real**2 + spec.imag**2) ** 0.2
    if np.sum(weights) == 0:
        index = 66
    else:
        reached = np.cumsum(weights) >= 0.5 * np.sum(weights)
        index = int(np.flatnonzero(reached)[0]) + 67
    return index * (125 / 1024)


def at_assessments(raw_table, dates, marks):
    # First bracket raw wall-clock rows, then find the valid 125-Hz samples for each channel.
    centers = pd.DatetimeIndex(marks.Time.dt.floor("s").unique()) - pd.Timedelta(seconds=10)
    src = dates.to_numpy(dtype="datetime64[ns]").view("int64") // 1_000_000
    center_ms = centers.to_numpy(dtype="datetime64[ns]").view("int64") // 1_000_000
    waves = raw_table[["Intellivue/EEG_1", "Intellivue/EEG_2"]].to_numpy(float)
    values = []
    for center in center_ms:
        start = center - 4000
        lo, hi = np.searchsorted(src, [start, start + 8263])
        available = []
        for channel in waves[lo:hi].T:
            finite = np.flatnonzero(np.isfinite(channel))[:1024]
            if finite.size < 1024:
                continue
            stamps = src[lo:hi][finite]
            delta = np.diff(stamps)
            if (
                stamps[0] > start + 12
                or stamps[-1] - stamps[0] > 8250
                or not np.all((delta > 0) & (delta <= 12))
            ):
                continue
            x = channel[finite]
            if np.any(np.abs(x) > 187.49):
                continue
            available.append(frequency(x))
        values.append(
            float(format(sum(available) / len(available), ".3f")) if available else np.nan
        )
    return pd.DataFrame({"Time": centers, "direct": values})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("expected", type=Path)
    args = parser.parse_args()
    expected = json.loads(args.expected.read_text())
    values = {}
    duplicate_totals = []
    coverage = np.zeros((2, 2), int)
    errors = []
    with ZipFile(args.cache / "data.zip") as raw, ZipFile(args.cache / "pEEG.zip") as p:
        for path in sorted(n for n in raw.namelist() if n.endswith(".csv")):
            code = Path(path).stem
            with raw.open(path) as f:
                table = pd.read_csv(
                    f,
                    usecols=["Time", "Intellivue/EEG_1", "Intellivue/EEG_2", "EVENT"],
                    dtype={"EVENT": str},
                )
            dates = pd.to_datetime(table.Time, format="ISO8601")
            assert dates.is_monotonic_increasing
            duplicate_totals.append(int(table.Time.eq(table.Time.shift()).sum()))
            labels = table.EVENT.str.extract(r"MOAAS([1-5])", expand=False).dropna().astype(int)
            marks = pd.DataFrame(
                {"Time": dates.loc[labels.index].to_numpy(), "grade": labels.to_numpy()}
            )
            derived = at_assessments(table, dates, marks)
            values[int(code[-3:])] = near(marks, derived, "direct", 10)
            look = marks.Time - pd.Timedelta(seconds=10)
            directly = derived.set_index("Time").direct.reindex(look.dt.floor("s")).values
            with p.open(f"pEEG/pEEG/{code}_pEEG.csv") as f:
                published = pd.read_csv(f, usecols=["Time", "WSMF30"])
            published.Time = pd.to_datetime(published.Time, format="ISO8601")
            release = (
                published.set_index("Time")
                .WSMF30.reindex(look, method="ffill", tolerance=pd.Timedelta(milliseconds=1100))
                .values
            )
            have_release = np.isfinite(release)
            have_raw = np.isfinite(directly)
            for i in range(2):
                for j in range(2):
                    coverage[i, j] += np.sum((have_release == i) & (have_raw == j))
            common = have_release & have_raw
            errors.extend(np.abs(directly[common] - release[common]))
    close(
        [sum(duplicate_totals), np.count_nonzero(duplicate_totals)],
        [
            expected["duplicate_adjacent_raw_timestamps"],
            expected["records_with_duplicate_adjacent_raw_timestamps"],
        ],
    )
    close(coverage, expected["assessment_availability_rows_release_cols_raw_absent_present"])
    close(len(errors), expected["common_readings"])
    close(np.mean(errors), expected["mean_abs_difference_hz"])
    close(np.median(errors), expected["median_abs_difference_hz"])
    close(
        (np.asarray(errors) <= 125 / 1024 + 0.001).sum(),
        expected["within_one_fft_bin_plus_rounding"],
    )
    order = sorted(
        values,
        key=lambda i: hashlib.sha256(("DOSE-I-ordinal-v1|" + str(i).zfill(3)).encode()).hexdigest(),
    )
    verify_results(values, expected["raw_sensitivity"], order, True)
    print(
        "Verified the raw clock duplicates by exact source strings, waveform-derived scores, paired coverage, and held-out sensitivity intervals."
    )


if __name__ == "__main__":
    main()
