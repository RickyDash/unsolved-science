"""Count paired seconds of agreement on the two released surgical temperature traces."""
import argparse
from bisect import bisect_right
from collections import deque
from io import BytesIO
import json
from math import fsum, isfinite
from pathlib import Path

from openpyxl import load_workbook

from inputs import workbook_bytes


# Approximate active-heating spike locations read from the publisher's Figure 7.
# The lower skin-sensor temperature refines these without using the esophageal value.
ANCHORS = {
    "Fig. 7d": (1470, 3190, 4900, 6660),
    "Fig. 7e": (600, 2350, 4060, 5800, 7540, 9250, 11000, 12720, 14475),
}
HEADERS = ("Time (s)", "Ttop", "Tbottom", "Tcore_esti", "Tesophagus")
EPSILON = 1e-10  # Inclusive published thresholds, guarding floating-point equality.


def read_pairs(sheet):
    rows = sheet.iter_rows(max_col=5, values_only=True)
    if tuple(next(rows)) != HEADERS:
        raise ValueError(f"Unexpected headers in {sheet.title}")
    result = []
    for expected, (time, _, bottom, device, reference) in enumerate(rows, 1):
        if time != expected or any(v is None or not isfinite(v) for v in (bottom, device, reference)):
            raise ValueError(f"Incomplete pair or change in 1 s grid at {sheet.title} row {expected+1}")
        result.append((time, bottom, device, reference))
    return result


def windows(length):
    return {
        "primary": (532, 120, 270),
        "after_30_min": (1800, 120, 270),
        "after_60_min": (3600, 120, 270),
        "last_60_min": (length - 3600, 120, 270),
        "double_heater_margins": (532, 240, 540),
    }


def device_plateaus(rows, peaks):
    history = deque(maxlen=300)
    counts = {width: {"endpoints_s": 0, "within_0_1_s": 0} for width in (0.05, 0.10, 0.20)}
    for t, _, device, reference in rows:
        if t <= 532 or any(p - 120 <= t < p + 270 for p in peaks):
            history.clear()
            continue
        history.append(device)
        if len(history) == history.maxlen:
            span = max(history) - min(history)
            for width, values in counts.items():
                if span <= width + EPSILON:
                    values["endpoints_s"] += 1
                    values["within_0_1_s"] += int(abs(device - reference) <= 0.1 + EPSILON)
    return {f"{width:.2f}": value for width, value in counts.items()}


def summarize(rows, peaks, start, lead, recovery):
    after_start = [row for row in rows if row[0] > start]
    retained = [
        row for row in after_start
        if all(not (peak - lead <= row[0] < peak + recovery) for peak in peaks)
    ]
    errors = [device - reference for _, _, device, reference in retained]
    abs_errors = sorted(map(abs, errors))
    post_start_count = len(after_start)
    retained_count = len(retained)
    within = bisect_right(abs_errors, 0.1 + EPSILON)
    all_within = sum(abs(row[2] - row[3]) <= 0.1 + EPSILON for row in after_start)
    table = {"both_below": 0, "device_only_below": 0, "reference_only_below": 0, "neither_below": 0}
    labels = {(True, True): "both_below", (True, False): "device_only_below",
              (False, True): "reference_only_below", (False, False): "neither_below"}
    for _, _, device, reference in retained:
        table[labels[device < 36, reference < 36]] += 1
    return {
        "start_exclusive_s": start,
        "lead_s": lead,
        "recovery_s": recovery,
        "post_start_s": post_start_count,
        "excluded_after_start_s": post_start_count - retained_count,
        "retained_s": retained_count,
        "retained_fraction_of_full_trace": round(retained_count / len(rows), 9),
        "within_0_05_s": bisect_right(abs_errors, 0.05 + EPSILON),
        "within_0_1_s": within,
        "within_0_15_s": bisect_right(abs_errors, 0.15 + EPSILON),
        "within_0_1_fraction": round(within / retained_count, 9),
        "mean_device_minus_reference_c": round(fsum(errors) / retained_count, 9),
        "mae_c": round(fsum(abs_errors) / retained_count, 9),
        "below_36_c_seconds": table,
        "post_start_within_0_1_s_before_heater_exclusions": all_within,
        "maximum_within_0_1_fraction_at_same_retained_time": round(min(retained_count, all_within) / retained_count, 9),
    }


def analyze(data):
    book = load_workbook(BytesIO(data), read_only=True, data_only=True)
    records = {}
    for sheet, anchors in ANCHORS.items():
        rows = read_pairs(book[sheet])
        # On a tied maximum the time-ordered slice selects the earliest peak.
        peaks = [max(rows[a - 121:a + 120], key=lambda row: row[1])[0] for a in anchors]
        records[sheet] = {
            "paired_s": len(rows),
            "lower_sensor_peak_s": peaks,
            "esophageal_range_c": [min(r[3] for r in rows), max(r[3] for r in rows)],
            "windows": {name: summarize(rows, peaks, *config) for name, config in windows(len(rows)).items()},
            "exploratory_device_plateaus": device_plateaus(rows, peaks),
        }
    book.close()
    return {"temperature_units": "degrees Celsius", "records": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Local copy of the pinned workbook (otherwise fetched from Zenodo)")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(workbook_bytes(args.source))
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
