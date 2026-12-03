"""Read the pediatric wrist and video ratios from the publisher's figure."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image

from validation import COUNTS, evaluate

HERE = Path(__file__).resolve().parent


def pinned(record, local):
    limit = 6_000_000 if "rgb_sha256" in record else record["bytes"]
    if local is None:
        request = Request(
            record["url"], headers={"User-Agent": "WristVideoValidation/1.0"}
        )
        with urlopen(request, timeout=45) as response:
            payload = response.read(limit + 1)
    else:
        payload = local.read_bytes()
    if len(payload) > limit:
        raise ValueError("Unexpected source size")
    if (
        len(payload) == record["bytes"]
        and sha256(payload).hexdigest() == record["sha256"]
    ):
        return payload
    # The publisher also serves a losslessly re-encoded PNG. Require identical RGB pixels.
    if "rgb_sha256" in record:
        with Image.open(BytesIO(payload)) as figure:
            if figure.format == "PNG" and figure.size == (3680, 4416):
                if (
                    sha256(figure.convert("RGB").tobytes()).hexdigest()
                    == record["rgb_sha256"]
                ):
                    return payload
    raise ValueError("Source content does not match its versioned digest")


def runs(locations):
    if len(locations) == 0:
        return []
    groups = np.split(locations, np.flatnonzero(np.diff(locations) > 1) + 1)
    return [(int(group[0]), int(group[-1])) for group in groups]


def centers(bands):
    return np.array([(first + last) / 2 for first, last in bands])


def panel_windows():
    # Published layout, read left to right. Exclude the legend at lower right.
    rows = (0, 865, 1790, 2700, 3605, 4416)
    for i, (top, bottom) in enumerate(zip(rows, rows[1:])):
        columns = ((0, 1160), (1370, 2485), (2640, 3679))
        if i == 4:
            columns = ((640, 1840), (2150, 3110))
        for left, right in columns:
            yield top, bottom, left, right


def extract_panel(tile):
    red, green, blue = tile.transpose(2, 0, 1)
    dots = (red > 220) & (green < 42) & (blue < 42)
    black = np.max(tile, axis=2) < 75
    groups = runs(np.flatnonzero(dots.any(axis=0)))
    if len(groups) != len(COUNTS):
        raise ValueError(
            "Expected one red circle for each of seven activity-count settings"
        )
    x_centers = centers(groups)
    x_scale, x_origin = np.polyfit(COUNTS, x_centers, 1)
    x_residual = float(np.max(np.abs(x_centers - (x_scale * COUNTS + x_origin))))
    assert x_residual < 1.5

    y_marks = []
    for left, right in groups:
        occupied = np.flatnonzero(dots[:, left : right + 1].any(axis=1))
        assert 15 <= len(occupied) <= 23
        y_marks.append((int(occupied[0]) + int(occupied[-1])) / 2)

    # Farther right than the last marker, only the video line and baseline span this strip.
    x_low, x_high = np.rint(x_origin + np.array([162, 184]) * x_scale).astype(int)
    horizontal = runs(np.flatnonzero(black[:, x_low:x_high].mean(axis=1) > 0.90))
    if len(horizontal) != 2:
        raise ValueError("The video line and horizontal axis cannot be separated")
    video_row, bottom_row = centers(horizontal)
    tick_col = round(x_origin) - 8
    tick_rows = np.flatnonzero(black[:, tick_col])
    ticks = centers(runs(tick_rows[tick_rows <= bottom_row + 3]))
    if len(ticks) != 5:
        raise ValueError("Expected printed y ticks at 1, .75, .5, .25 and 0")
    levels = np.array([1, 0.75, 0.50, 0.25, 0])
    slope, intercept = np.polyfit(levels, ticks, 1)
    residual = float(np.max(np.abs(ticks - (intercept + slope * levels))))
    assert slope < 0 and residual < 2 and abs(intercept - bottom_row) < 2
    scale = -slope
    sensor = (intercept - np.array(y_marks)) / scale
    reference = (intercept - video_row) / scale
    return sensor, reference, max(0.01, 2 / scale), (scale, residual, x_residual)


def figure_readings(data):
    rgb = np.asarray(Image.open(BytesIO(data)).convert("RGB"))
    if rgb.shape != (4416, 3680, 3):
        raise ValueError("Unexpected publisher image size")
    panels = [
        extract_panel(rgb[top:bottom, left:right])
        for top, bottom, left, right in panel_windows()
    ]
    sensor, reference, guard, calibration = map(np.asarray, zip(*panels))
    assert sensor.shape == (14, 7)
    return (
        sensor,
        reference,
        guard,
        {
            "pediatric_panels": len(reference),
            "red_one_second_markers": int(sensor.size),
            "pixels_per_ratio_unit": [
                float(calibration[:, 0].min()),
                float(calibration[:, 0].max()),
            ],
            "max_y_calibration_residual_pixels": float(calibration[:, 1].max()),
            "max_x_calibration_residual_pixels": float(calibration[:, 2].max()),
            "guard_ratio_units": [float(guard.min()), float(guard.max())],
        },
    )


def article_readings(data):
    root = ET.fromstring(data)
    tables = {}
    for table in root.findall(".//table-wrap"):
        tables[table.findtext("label")] = [
            [" ".join("".join(cell.itertext()).split()) for cell in row]
            for row in table.findall(".//tr")
        ]
    (mean_sd,) = [
        row[-1]
        for row in tables["Table 1"]
        if row[0].startswith("Use ratio based on video")
    ]
    reference_mean, reference_sd = map(float, re.split(r"\s*±\s*", mean_sd))
    one_second = tables["Table 2"][2:9]
    assert [int(row[-5]) for row in one_second] == list(COUNTS)
    biases = [float(row[-2].replace("−", "-")) for row in one_second]
    return {
        "video_mean": reference_mean,
        "video_sd": reference_sd,
        "group_signed_bias": biases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figure", type=Path)
    parser.add_argument("--article", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sources = json.loads((HERE / "sources.json").read_text())
    sensor, reference, guard, geometry = figure_readings(
        pinned(sources["figure"], args.figure)
    )
    published = article_readings(pinned(sources["article"], args.article))
    observed = {
        "video_mean": float(reference.mean()),
        "video_sd": float(reference.std(ddof=1)),
        "group_signed_bias": (sensor - reference[:, None]).mean(axis=0).tolist(),
    }
    discrepancy = float(
        np.max(
            np.abs(
                np.array(observed["group_signed_bias"]) - published["group_signed_bias"]
            )
        )
    )
    assert (
        discrepancy < 0.012
        and abs(observed["video_mean"] - published["video_mean"]) < 0.012
    )
    assert abs(observed["video_sd"] - published["video_sd"]) < 0.012
    result = {
        "geometry": geometry,
        "published": published,
        "from_figure": observed,
        "maximum_group_bias_discrepancy": discrepancy,
        **evaluate(sensor, reference, guard),
    }
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
