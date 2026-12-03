"""Reconstruct the leave-one-child-out test from an alternate PDF rendering."""

import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
from itertools import groupby
import json
from math import sqrt
from pathlib import Path
import random
from statistics import mean, median, stdev
import subprocess
import tempfile
from urllib.request import Request, urlopen

from PIL import Image

HERE = Path(__file__).resolve().parent
SETTINGS = (2, 25, 50, 75, 100, 125, 150)


def pdf_image(local, source):
    if local:
        data = local.read_bytes()
    else:
        request = Request(
            source["url"], headers={"User-Agent": "IndependentVideoRatio/1.0"}
        )
        with urlopen(request, timeout=45) as response:
            data = response.read(source["bytes"] + 1)
    assert len(data) == source["bytes"] and sha256(data).hexdigest() == source["sha256"]
    with tempfile.TemporaryDirectory() as folder:
        pdf = Path(folder) / "article.pdf"
        pdf.write_bytes(data)
        subprocess.run(
            [
                "pdfimages",
                "-f",
                "7",
                "-l",
                "7",
                "-j",
                str(pdf),
                str(Path(folder) / "fig"),
            ],
            check=True,
        )
        (jpeg,) = Path(folder).glob("fig-*.jpg")
        picture = jpeg.read_bytes()
    assert sha256(picture).hexdigest() == source["jpeg_sha256"]
    image = Image.open(BytesIO(picture)).convert("RGB")
    assert image.size == (1979, 2312)
    return image


def bands(rows):
    grouped = groupby(enumerate(rows), key=lambda pair: pair[1] - pair[0])
    return [[y for _, y in group] for _, group in grouped]


def observed_pairs(image):
    pixel = image.load()

    def black(x, y):
        return max(pixel[x, y]) < 100

    rows = [(40, 430), (500, 900), (965, 1370), (1410, 1820), (1855, 2250)]
    records = []
    for row_index, (top, bottom) in enumerate(rows):
        approximate_axes = (129, 837, 1505) if row_index < 4 else (483, 1199)
        for location in approximate_axes:
            # Identify the longest near-vertical frame segment. No PNG coordinates enter here.
            _, axis = max(
                (sum(black(x, y) for y in range(top, bottom)), x)
                for x in range(location - 10, location + 11)
            )
            long_rows = [
                y
                for y in range(top, bottom)
                if sum(black(x, y) for x in range(axis + 300, axis + 330)) >= 24
            ]
            video_rows, baseline_rows = bands(long_rows)
            origin = median(baseline_rows)
            # Set scale from printed 0 and 1. The three intervening tick locations check the fit.
            ticks = []
            for quarter in range(5):
                nearby = round(origin - 56.3 * quarter)
                hits = [
                    y
                    for y in range(nearby - 5, nearby + 6)
                    if sum(black(x, y) for x in range(axis - 5, axis - 1)) >= 3
                ]
                ticks.append(median(hits))
            pixels_per_unit = origin - ticks[-1]
            assert 220 <= pixels_per_unit <= 230
            assert (
                max(
                    abs((origin - y) / pixels_per_unit - k / 4)
                    for k, y in enumerate(ticks)
                )
                < 0.006
            )
            video = (origin - median(video_rows)) / pixels_per_unit
            wrist = []
            for count in SETTINGS:
                # 1.85 native PDF pixels per activity count locates a window around each red circle.
                col = round(axis + count * 1.85)
                red_rows = []
                for x in range(col - 10, col + 11):
                    for y in range(round(origin) - 260, round(origin) + 5):
                        r, g, b = pixel[x, y]
                        if r > 180 and g < 44 and r - b > 140 and r - g > 142:
                            red_rows.append(y)
                assert len(red_rows) >= 35 and max(red_rows) - min(red_rows) <= 12
                # Use the centroid of the red pixels instead of the PNG bounding box midpoint.
                wrist.append((origin - mean(red_rows)) / pixels_per_unit)
            records.append((video, wrist))
    assert len(records) == 14
    return records


def describe(predictions, actual):
    deltas = [p - v for p, v in zip(predictions, actual)]
    losses = list(map(abs, deltas))
    return {
        "mean_absolute_error": mean(losses),
        "median_absolute_error": median(losses),
        "root_mean_squared_error": sqrt(mean(d * d for d in deltas)),
        "mean_signed_error": mean(deltas),
        "within_0_10": sum(d <= 0.10 for d in losses),
        "within_0_10_range_at_same_choices": [
            sum(d + 0.02 <= 0.10 for d in losses),
            sum(max(0, d - 0.02) <= 0.10 for d in losses),
        ],
    }


def interval_loss(left, right):
    if left[0] <= right[1] and right[0] <= left[1]:
        smallest = 0.0
    else:
        smallest = min(abs(a - b) for a in left for b in right)
    return smallest, max(abs(a - b) for a in left for b in right)


def independent_bounds(records):
    # Two pixels of the PDF also fit inside the fixed .01 ratio-unit guard.
    def span(value):
        return (value - 0.01, value + 0.01)

    loss = [
        [interval_loss(span(value), span(reference)) for value in sensor]
        for reference, sensor in records
    ]
    base_lo, base_hi, wrist_lo, wrist_hi = [], [], [], []
    for i, (reference, _) in enumerate(records):
        training = [k for k in range(len(records)) if k != i]
        risks = [
            (
                mean(loss[k][j][0] for k in training),
                mean(loss[k][j][1] for k in training),
            )
            for j in range(len(SETTINGS))
        ]
        possible = [
            j
            for j, (lower, _) in enumerate(risks)
            if lower <= min(hi for _, hi in risks) + 1e-12
        ]
        wrist_lo.append(min(loss[i][j][0] for j in possible))
        wrist_hi.append(max(loss[i][j][1] for j in possible))
        median_limits = tuple(
            median(span(records[k][0])[end] for k in training) for end in (0, 1)
        )
        lo, hi = interval_loss(median_limits, span(reference))
        base_lo.append(lo)
        base_hi.append(hi)
    return [
        mean(x - y for x, y in zip(base_lo, wrist_hi)),
        mean(x - y for x, y in zip(base_hi, wrist_lo)),
    ]


def enumerated_contrast(first, second, target):
    """Enumerate all possible extrema of the paired interval loss on each segment."""
    references = set(target)
    for a, b in (first, second):
        references.update(x for x in (a, b, (a + b) / 2) if target[0] < x < target[1])
    values = []
    for r in references:
        a_options = (*first, min(max(r, first[0]), first[1]))
        b_options = (*second, min(max(r, second[0]), second[1]))
        values.extend(abs(a - r) - abs(b - r) for a in a_options for b in b_options)
    return min(values), max(values)


def independent_shared_bounds(records):
    def band(x):
        return x - 0.01, x + 0.01

    each = []
    for reference, sensor in records:
        each.append(
            [
                [
                    enumerated_contrast(band(lhs), band(rhs), band(reference))[0]
                    if j != k
                    else 0
                    for k, rhs in enumerate(sensor)
                ]
                for j, lhs in enumerate(sensor)
            ]
        )
    gains = []
    for i, (reference, values) in enumerate(records):
        keep = [h for h in range(len(records)) if h != i]
        baseline = (
            median(records[h][0] - 0.01 for h in keep),
            median(records[h][0] + 0.01 for h in keep),
        )
        possibilities = []
        for j, value in enumerate(values):
            if all(
                sum(each[h][j][k] for h in keep) <= 1e-12 for k in range(len(SETTINGS))
            ):
                possibilities.append(
                    enumerated_contrast(baseline, band(value), band(reference))
                )
        gains.append(
            (min(x for x, _ in possibilities), max(x for _, x in possibilities))
        )
    return [mean(bounds[k] for bounds in gains) for k in (0, 1)]


def quantile(sorted_values, p):
    index = (len(sorted_values) - 1) * p
    lo = int(index)
    return sorted_values[lo] + (index - lo) * (
        sorted_values[min(lo + 1, len(sorted_values) - 1)] - sorted_values[lo]
    )


def independent_bootstrap(reference, loss):
    rng = random.Random(20772)
    gains = []
    n = len(reference)
    for _ in range(20000):
        ids = [rng.randrange(n) for _ in range(n)]
        frequencies = Counter(ids)
        if len(frequencies) < 2:
            continue
        totals = [sum(loss[k][j] for k in ids) for j in range(len(SETTINGS))]
        paired = 0.0
        for k, frequency in frequencies.items():
            setting = min(
                range(len(SETTINGS)), key=lambda j: totals[j] - frequency * loss[k][j]
            )
            prediction = median(reference[h] for h in ids if h != k)
            paired += frequency * (abs(prediction - reference[k]) - loss[k][setting])
        gains.append(paired / n)
    gains.sort()
    return len(gains), [quantile(gains, 0.025), quantile(gains, 0.975)]


def independent_result(records):
    actual = [r for r, _ in records]
    sensor = [s for _, s in records]
    loss = [[abs(p - r) for p in values] for r, values in records]
    medians, estimates, choices = [], [], []
    for i in range(len(records)):
        keep = [k for k in range(len(records)) if k != i]
        selection = min(
            range(len(SETTINGS)), key=lambda j: sum(loss[k][j] for k in keep)
        )
        medians.append(median(actual[k] for k in keep))
        estimates.append(sensor[i][selection])
        choices.append(SETTINGS[selection])
    gain = [abs(v - r) - abs(w - r) for v, w, r in zip(medians, estimates, actual)]
    draws, interval = independent_bootstrap(actual, loss)
    return {
        "source_people": len(records),
        "video_mean": mean(actual),
        "video_sd": stdev(actual),
        "signed_bias_by_count": [
            mean(row[j] - r for r, row in records) for j in range(len(SETTINGS))
        ],
        "methods": {
            "threshold_selected_on_other_children": describe(estimates, actual),
            "median_of_other_children": describe(medians, actual),
            **{
                f"fixed_{value}": describe(
                    [v[SETTINGS.index(value)] for v in sensor], actual
                )
                for value in (2, 50, 100)
            },
        },
        "mean_absolute_error_gain": mean(gain),
        "number_wrist_strictly_closer": sum(g > 0 for g in gain),
        "selected_folds_by_count": {str(k): choices.count(k) for k in SETTINGS},
        "pixel_gain_envelope": independent_bounds(records),
        "shared_reference_gain_envelope": independent_shared_bounds(records),
        "refitted_bootstrap_draws": draws,
        "refitted_bootstrap_gain_percentile_95": interval,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    primary = json.loads(args.result.read_text())
    source = json.loads((HERE / "sources.json").read_text())["pdf"]
    result = independent_result(observed_pairs(pdf_image(args.pdf, source)))
    assert result["source_people"] == primary["children"]
    assert (
        result["selected_folds_by_count"]
        == primary["paired"]["selected_folds_by_count"]
    )
    assert (
        result["number_wrist_strictly_closer"]
        == primary["paired"]["number_wrist_strictly_closer"]
    )
    discrepancies = []
    for method, metrics in result["methods"].items():
        for field, value in metrics.items():
            if field == "within_0_10_range_at_same_choices":
                continue
            comparator = primary["methods"][method][field]
            if field == "within_0_10":
                # A rendering can place a near-boundary case on the other side of .10.
                low, high = metrics["within_0_10_range_at_same_choices"]
                assert low <= comparator <= high, (method, value, comparator, low, high)
            else:
                discrepancies.append(abs(comparator - value))
    assert max(discrepancies) < 0.01
    assert (
        abs(
            result["mean_absolute_error_gain"]
            - primary["paired"]["median_minus_wrist_mae"]
        )
        < 0.01
    )
    for alternate, original in (
        (
            result["pixel_gain_envelope"],
            primary["reading_uncertainty"]["median_minus_wrist_mae"],
        ),
        (
            result["shared_reference_gain_envelope"],
            primary["additional_shared_reference_bounds"]["median_minus_wrist_mae"],
        ),
        (
            result["refitted_bootstrap_gain_percentile_95"],
            primary["participant_bootstrap"]["median_minus_wrist_mae_percentile_95"],
        ),
    ):
        assert max(abs(a - b) for a, b in zip(alternate, original)) < 0.01
    assert (
        result["refitted_bootstrap_draws"]
        == primary["participant_bootstrap"]["usable_draws"]
    )
    assert (
        max(
            abs(a - b)
            for a, b in zip(
                result["signed_bias_by_count"],
                primary["published"]["group_signed_bias"],
            )
        )
        < 0.012
    )
    result["largest_difference_between_method_error_statistics"] = max(discrepancies)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
