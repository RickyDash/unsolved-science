"""Recount the Figure 5C reconstruction with integer thresholds and row loops."""
from collections import Counter
import json
import sys

import pyreadstat


def main(archive, result_file):
    data, _ = pyreadstat.read_sav(archive, output_format="dict")
    sessions = data["Source.Name"]
    activities = data["activities"]
    reference = data["ecg"]
    sensor = data["device"]
    peaks = {}
    for session, activity, ecg in zip(sessions, activities, reference):
        if activity == "treadmill_running" and ecg is not None and ecg == ecg:
            assert ecg.is_integer()
            peaks[session] = max(peaks.get(session, 0), int(ecg))

    counts = Counter()
    for session, ecg, device in zip(sessions, reference, sensor):
        if session not in peaks or ecg is None or device is None or ecg != ecg or device != device:
            continue
        peak = peaks[session]
        low, high = (77 * peak + 50) // 100, (95 * peak + 50) // 100
        ecg_vigorous = low <= ecg <= high
        device_vigorous = low <= device <= high
        counts[ecg_vigorous, device_vigorous] += 1

    with open(result_file, encoding="utf-8") as source:
        expected = json.load(source)["full_day1_rounded_cutoffs"]["pooled_counts"]
    actual = {
        "tp": counts[True, True], "fp": counts[False, True],
        "fn": counts[True, False], "tn": counts[False, False],
    }
    if actual != expected:
        raise SystemExit(f"Independent count {actual} differs from {expected}")
    print(json.dumps(actual))


if __name__ == "__main__":
    main(*sys.argv[1:])
