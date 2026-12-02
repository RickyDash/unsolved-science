"""Check grip retest differences against published and control-derived thresholds."""

import argparse
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

import numpy as np
from pypdf import PdfReader
from scipy import ndimage
from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
THRESHOLD_ROUNDING = 0.0005


def source_files(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for source in json.loads((HERE / "sources.json").read_text())["files"]:
        path = cache / source["filename"]
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"]:
            continue
        req = Request(source["url"], headers={"User-Agent": "PublicMeasurementValidation/1.0"})
        with urlopen(req, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != source["sha256"]:
            raise ValueError(f"Source SHA-256 mismatch for {path.name}")
        with NamedTemporaryFile(dir=cache, delete=False) as handle:
            temporary = Path(handle.name)
        try:
            temporary.write_bytes(data)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def published_rows(path):
    pattern = re.compile(
        r"^\s*(Preferred|Non-preferred) hand (uCP|controls)\s+(\d+)\s+"
        r"(0\.\d+)\s+\[[^\]]+\]\s+\d+\.\d+\s+(\d+\.\d+)\s+\d+%\s*$",
        re.M,
    )
    rows = {}
    for page in PdfReader(path).pages:
        for hand, group, n, icc, sdc in pattern.findall(
            page.extract_text(extraction_mode="layout")
        ):
            device = "vigor" if len(rows) < 4 else "myo"
            side = "preferred" if hand == "Preferred" else "nonpreferred"
            key = f"{device}_{'cp' if group == 'uCP' else 'control'}_{side}"
            if key in rows:
                raise ValueError("Duplicate threshold row")
            rows[key] = {"n": int(n), "icc": float(icc), "sdc": float(sdc)}
    if len(rows) != 8:
        raise ValueError("Expected eight device, group and hand strata")
    return rows


def bands(rows):
    indices = np.flatnonzero(rows)
    return [part for part in np.split(indices, np.where(np.diff(indices) > 1)[0] + 1) if len(part)]


def scale_from_ticks(rgb, ticks):
    samples = rgb[:, 150:800]
    dark_gray = (np.ptp(samples, axis=2) < 5) & (samples[:, :, 0] < 246) & (samples[:, :, 0] > 90)
    gray_rows = np.flatnonzero(dark_gray.sum(axis=1) > 450)
    centers, values = [], []
    for guess, label in ticks:
        near = gray_rows[np.abs(gray_rows - guess) <= 2]
        if len(near) != 1:
            raise ValueError("Labeled gridline could not be uniquely located")
        centers.append(near[0])
        values.append(label)
    slope, intercept = np.polyfit(centers, values, 1)
    residual_pixels = max(abs((np.polyval([slope, intercept], centers) - values) / slope))
    if slope >= 0 or residual_pixels > 1:
        raise ValueError("Grid labels are inconsistent with a uniformly scaled axis")
    return float(slope), float(intercept)


def reference_lines(rgb):
    red, green, blue = rgb.transpose(2, 0, 1)
    yellow = (red > 150) & (green > 130) & (blue < 90) & (red > blue)
    mean_blue = (blue - red > 60) & (green > red) & (red > 60)
    limits = bands(yellow.sum(axis=1) > 500)
    means = bands(mean_blue.sum(axis=1) > 500)
    if len(limits) != 2 or len(means) != 1:
        raise ValueError("Expected two limit lines and one mean line")
    top, bottom = (float(np.mean(segment)) for segment in limits)
    center = float(np.mean(means[0]))
    if abs((top + bottom) / 2 - center) > 2:
        raise ValueError("The two outer lines are not symmetric around the plotted mean")
    return top, center, bottom


def mark_centers(rgb):
    # The solid cyan interior is unique to data symbols. A reference line can
    # split the interior into two small fragments at the same horizontal position.
    ink = np.all(rgb == (49, 175, 255), axis=2)
    labels, _ = ndimage.label(ink, structure=np.ones((3, 3), dtype=int))
    pieces = []
    for vertical, horizontal in ndimage.find_objects(labels):
        cy = (vertical.start + vertical.stop - 1) / 2
        cx = (horizontal.start + horizontal.stop - 1) / 2
        pieces.append((cy, cx, vertical.start, vertical.stop - 1))
    groups = []
    for cy, cx, lo, hi in pieces:
        for group in groups:
            # A single filled core is at most five pixels across in these rasters.
            if any(np.hypot(cy - y, cx - x) <= 4.5 for y, x, _, _ in group):
                group.append((cy, cx, lo, hi))
                break
        else:
            groups.append([(cy, cx, lo, hi)])
    centers = []
    for group in groups:
        lo, hi = min(p[2] for p in group), max(p[3] for p in group)
        if hi - lo > 6:
            raise ValueError("Unexpected marker shape")
        # Widen the interval for a partially obscured marker.
        extra = max(0.0, (3.0 - (hi - lo)) / 2)
        centers.append(((hi + lo) / 2, extra))
    return np.asarray(centers)


def exceedance(centers, slope, intercept, n, cutoff, pixels):
    amplitude = np.abs(centers[:, 0] * slope + intercept)
    error = abs(slope) * (pixels + centers[:, 1]) + THRESHOLD_ROUNDING
    certainly_out = int(np.sum(amplitude - error > cutoff))
    possibly_out = int(np.sum(amplitude + error > cutoff)) + n - len(centers)
    if not 0 <= certainly_out <= possibly_out <= n:
        raise ValueError("Visible symbol count conflicts with the tabulated sample size")
    return [certainly_out, possibly_out]


def interval_for_bounds(counts, n):
    low = binomtest(counts[0], n).proportion_ci().low
    high = binomtest(counts[1], n).proportion_ci().high
    return [low, high]


def compute(cache):
    source_files(cache)
    thresholds = published_rows(cache / "thresholds.pdf")
    specs = json.loads((HERE / "calibration.json").read_text())["panels"]
    doc = PdfReader(cache / "retests.pdf")
    images = [obj.image.convert("RGB") for page in doc.pages for obj in page.images]
    result = {}
    for spec, image in zip(specs, images, strict=True):
        key = spec["key"]
        study = thresholds[key]
        n, sdc = study["n"], study["sdc"]
        rgb = np.asarray(image).astype(np.int16)
        slope, intercept = scale_from_ticks(rgb, spec["ticks"])
        top, center, bottom = reference_lines(rgb)
        marks = mark_centers(rgb)
        halfwidth = (bottom - top) * abs(slope) / 2
        data = {
            **study,
            "visible_marks": len(marks),
            "unresolved_repeats": n - len(marks),
            "units": "kPa" if key.startswith("vigor") else "kg",
            "plotted_mean_difference": slope * center + intercept,
            "plotted_loa_halfwidth": halfwidth,
            "loa_halfwidth_over_sdc": halfwidth / sdc,
            "own_exceedance": exceedance(marks, slope, intercept, n, sdc, 2),
        }
        if "_cp_" in key:
            external = thresholds[key.replace("_cp_", "_control_")]["sdc"]
            counts = exceedance(marks, slope, intercept, n, external, 2)
            data["control_sdc"] = external
            data["control_exceedance"] = counts
            data["control_exceedance_exact95"] = interval_for_bounds(counts, n)
        sensitivity = {}
        for pixels in (1, 3):
            checks = {"own": exceedance(marks, slope, intercept, n, sdc, pixels)}
            if "_cp_" in key:
                checks["control"] = exceedance(marks, slope, intercept, n, external, pixels)
            sensitivity[str(pixels)] = checks
        data["pixel_sensitivity"] = sensitivity
        for name in ("own", "control") if "_cp_" in key else ("own",):
            bounds = [data[name + "_exceedance"], *(v[name] for v in sensitivity.values())]
            envelope = [min(pair[0] for pair in bounds), max(pair[1] for pair in bounds)]
            data[name + "_exceedance_envelope"] = envelope
            if name == "control":
                data["control_envelope_exact95"] = interval_for_bounds(envelope, n)
        result[key] = data
    ratios = [p["loa_halfwidth_over_sdc"] for p in result.values()]
    return {"panels": result, "halfwidth_ratio_range": [min(ratios), max(ratios)]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    args.output.write_text(
        json.dumps(compute(args.cache), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
