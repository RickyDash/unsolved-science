"""Independently read the plots with Poppler, sparse pixel tracing and a two-tick calibration."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import statistics
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from scipy.stats import beta

HERE = Path(__file__).resolve().parent
# Values printed at the outer unobscured gridlines in each original panel.
PANELS = [
    ("vigor_cp_preferred", 9, -11),
    ("vigor_cp_nonpreferred", 15, -15),
    ("vigor_control_preferred", 15, -10),
    ("vigor_control_nonpreferred", 10, -10),
    ("myo_cp_preferred", 2, -2),
    ("myo_cp_nonpreferred", 2, -2),
    ("myo_control_preferred", 2, -4),
    ("myo_control_nonpreferred", 1, -3),
]


def table_from_poppler(path):
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    rows = []
    for line in text.splitlines():
        if re.match(r"^\s*(?:Preferred|Non-preferred) hand ", line) and line.rstrip().endswith("%"):
            n, icc, _, _, sdc, _ = line.split()[-6:]
            rows.append((int(n), float(icc), float(sdc)))
    return {panel[0]: row for panel, row in zip(PANELS, rows, strict=True)}


def line_positions(mask):
    rows = np.flatnonzero(mask)
    groups = np.split(rows, np.flatnonzero(np.diff(rows) != 1) + 1)
    return [(section[0] + section[-1]) / 2 for section in groups if len(section)]


def axes(rgb, top_value, bottom_value):
    # Read eleven narrow columns. Majority agreement tolerates symbols on a line.
    stripes = rgb[:, np.linspace(160, 780, 11).astype(int)]
    red, green, blue = stripes.transpose(2, 0, 1)
    gray = (red == green) & (green == blue) & (red > 90) & (red < 245)
    grid = line_positions(np.count_nonzero(gray, axis=1) >= 9)
    grid = [row for row in grid if 70 <= row < rgb.shape[0] - 65]
    scale = (bottom_value - top_value) / (grid[-1] - grid[0])
    origin = grid[0] - top_value / scale
    yellow = (red > 185) & (green > 170) & (blue < 100)
    mean = (red >= 80) & (blue > red + 65) & (green > red + 25)
    top, bottom = line_positions(yellow.sum(axis=1) >= 9)
    (middle,) = line_positions(mean.sum(axis=1) >= 9)
    return scale, origin, top, middle, bottom


def digitize(rgb):
    red, green, blue = rgb.transpose(2, 0, 1)
    # Trace the bright marker interior, including antialiased edges. Each run
    # is found from the sparse pixel set without a component-labeling package.
    points = set(zip(*np.where((blue > 230) & (red < 63) & (green > 140))))
    blocks = []
    while points:
        start = points.pop()
        blob, pending = [start], [start]
        while pending:
            y, x = pending.pop()
            neighbors = {(y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)}
            found = points.intersection(neighbors)
            points.difference_update(found)
            pending.extend(found)
            blob.extend(found)
        ys, xs = zip(*blob)
        blocks.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(ys), max(ys)))
    blocks.sort()
    merged = []
    for x, y, low, high in blocks:
        # A horizontal plot line sometimes covers the middle of a circular mark.
        for i, (px, py, a, b) in enumerate(merged):
            if abs(px - x) <= 1.5 and abs(py - y) <= 5.5:
                bottom, top = max(b, high), min(a, low)
                merged[i] = (px, (bottom + top) / 2, top, bottom)
                break
        else:
            merged.append((x, y, low, high))
    return [(float(y), max(0.0, (3 - (b - a)) / 2)) for _, y, a, b in merged]


def count_outside(marks, n, cutoff, scale, origin, margin):
    far, near = 0, 0
    for center, partial in marks:
        radius = abs(scale) * (margin + partial) + 0.0005
        distance = abs(center - origin) * abs(scale)
        if distance > cutoff + radius:
            far += 1
        if distance < cutoff - radius:
            near += 1
    return [far, n - near]


def exact_bounds(bounds, n):
    low, high = bounds
    return [
        float(beta.ppf(0.025, low, n - low + 1)) if low else 0.0,
        float(beta.ppf(0.975, high + 1, n - high)) if high < n else 1.0,
    ]


def check(cache, main):
    for source in json.loads((HERE / "sources.json").read_text())["files"]:
        assert sha256((cache / source["filename"]).read_bytes()).hexdigest() == source["sha256"]
    table = table_from_poppler(cache / "thresholds.pdf")
    all_panels = {}
    with TemporaryDirectory() as tmp:
        prefix = Path(tmp) / "panel"
        subprocess.run(["pdfimages", "-png", str(cache / "retests.pdf"), str(prefix)], check=True)
        paths = sorted(Path(tmp).glob("panel-*.png"))
        for path, (key, top_value, bottom_value) in zip(paths, PANELS, strict=True):
            with Image.open(path) as img:
                rgb = np.array(img.convert("RGB"), dtype=np.int16)
            n, icc, sdc = table[key]
            scale, origin, upper, mid, lower = axes(rgb, top_value, bottom_value)
            halfwidth = abs(scale) * (lower - upper) / 2
            marks = digitize(rgb)
            primary = main["panels"][key]
            assert (n, icc, sdc) == (primary["n"], primary["icc"], primary["sdc"])
            assert len(marks) == primary["visible_marks"] <= n
            assert abs(halfwidth - primary["plotted_loa_halfwidth"]) <= 2 * abs(scale)
            assert abs((mid - origin) * scale - primary["plotted_mean_difference"]) <= 2 * abs(
                scale
            )
            summary = {"visible_marks": len(marks), "loa_halfwidth_over_sdc": halfwidth / sdc}
            if len(marks) == n:
                centers = [y for y, _ in marks]
                mean_error = abs(statistics.mean(centers) - mid)
                width_error = abs(1.96 * statistics.stdev(centers) - (lower - upper) / 2)
                assert mean_error < 2 and width_error < 3
                summary["visible_mean_error_px"] = float(mean_error)
                summary["visible_halfwidth_error_px"] = float(width_error)
            thresholds = {"own": sdc}
            if "_cp_" in key:
                thresholds["control"] = table[key.replace("_cp_", "_control_")][2]
            for name, threshold in thresholds.items():
                checks = {
                    str(m): count_outside(marks, n, threshold, scale, origin, m) for m in (1, 2, 3)
                }
                summary[name + "_bounds"] = checks
                envelope = [min(x[0] for x in checks.values()), max(x[1] for x in checks.values())]
                assert envelope == primary[name + "_exceedance_envelope"]
                if name == "control":
                    np.testing.assert_allclose(
                        exact_bounds(envelope, n),
                        primary["control_envelope_exact95"],
                        atol=1e-9,
                        rtol=0,
                    )
            all_panels[key] = summary
    return all_panels


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--result", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    arguments = cli.parse_args()
    checked = check(arguments.cache, json.loads(arguments.result.read_text()))
    arguments.output.write_text(
        json.dumps(checked, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
    print(f"Verified {len(checked)} panels and all within-group and transferred count envelopes.")
