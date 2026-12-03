"""Test a child-held-out wrist prediction against predictors fitted to other video fractions."""
import argparse
from io import BytesIO
import re
import subprocess

import numpy as np
from PIL import Image
from pypdf import PdfReader
from scipy import ndimage
from inputs import thesis_bytes, write_aggregates

HALF_UNIT = 0.005  # Half the last decimal in a percentage printed to 0.01.


def table_page(pdf, page):
    cmd = ["pdftotext", "-layout", "-f", str(page), "-l", str(page), "-", "-"]
    return subprocess.run(cmd, input=pdf, capture_output=True, check=True).stdout.decode()


def observations(pdf):
    table = table_page(pdf, 37).split("Table 4: Error analysis table")[1]
    rows = [line.split() for line in table.splitlines() if re.match(r"^P\d+\s", line)]
    if len(rows) != 10 or any(len(row) != 8 for row in rows):
        raise ValueError("Could not separate the ten rows of thesis Table 4")
    # Read only the two video fractions. FHU is the reference for prediction.
    values = sorted((float(row[-2]), float(row[-3])) for row in rows)
    reference, opposite = np.array(values).T
    table3 = table_page(pdf, 32)
    rf = re.search(r"Machine Learning \(RF-LOSO\)\s+([\d.]+)\s+[\d.]+\s+([\d.]+)%", table3)
    if not rf:
        raise ValueError("Missing held-out correlation and MAPE")
    return reference, opposite, float(rf[1]), float(rf[2])


def fit_constants(reference):
    # One set of training labels per test child. A constant minimizing MAPE is the
    # weighted median with inverse-response weights because |y-a|/y = (1/y)|y-a|.
    if np.min(reference) <= 0:
        raise ValueError("MAPE requires strictly positive reference percentages")
    result = {"median": [], "mean": [], "mape_optimal": []}
    for i in range(len(reference)):
        train = np.sort(np.delete(reference, i))
        weights = np.cumsum(1/train)
        result["median"].append(float(np.median(train)))
        result["mean"].append(float(train.mean()))
        result["mape_optimal"].append(float(train[np.searchsorted(weights, weights[-1]/2)]))
    return {k: np.array(v) for k,v in result.items()}


def losses(predicted, reference):
    delta = predicted-reference
    return {"mae_percentage_points": float(np.abs(delta).mean()),
            "mape_percent": float(100*np.mean(np.abs(delta)/reference)),
            "bias_prediction_minus_video_points": float(delta.mean())}


def median_mape_range(reference, baseline):
    low = (baseline-HALF_UNIT)/(reference+HALF_UNIT)-1
    high = (baseline+HALF_UNIT)/(reference-HALF_UNIT)-1
    minimum = np.where((low <= 0) & (high >= 0), 0, np.minimum(np.abs(low), np.abs(high)))
    maximum = np.maximum(np.abs(low), np.abs(high))
    return float(100*minimum.mean()), float(100*maximum.mean())


def runs(indices):
    return [x for x in np.split(indices, np.where(np.diff(indices)>1)[0]+1) if x.size]


def tick_centers(mask, offset):
    return np.array([offset+x.mean() for x in runs(np.flatnonzero(mask))])


def scatter(pdf):
    images = list(PdfReader(BytesIO(pdf)).pages[32].images)
    if len(images)!=1:
        raise ValueError("Unexpected image count on the Figure 3 page")
    rgb = np.asarray(Image.open(BytesIO(images[0].data)).convert("RGB"))
    if rgb.shape != (1410,1020,3):
        raise ValueError("Figure 3 dimensions differ")
    # Pixel windows refer to the bottom panel (RF-LOSO) of the pinned Figure 3.
    dark = rgb.max(axis=2)<180
    xticks = tick_centers(dark[1354,100:980], 100)
    yticks = tick_centers(dark[960:1350,72], 960)
    fx = np.polyfit(xticks, np.arange(20,60,5), 1)
    fy = np.polyfit(yticks, np.arange(100,-1,-20), 1)
    r,g,b = rgb.transpose(2,0,1)
    red = (r>220) & (g<60) & (b<60)
    red[:955] = False
    red[1270:,800:] = False  # Legend.
    # A four-pixel square removes the thin regression line and retains red square symbols.
    labels, count = ndimage.label(ndimage.binary_opening(red, structure=np.ones((4,4))))
    if count != 10:
        raise ValueError(f"Expected ten random-forest symbols, found {count}")
    centers = []
    for y, x in ndimage.find_objects(labels):
        centers.append(((x.start+x.stop-1)/2, (y.start+y.stop-1)/2))
    x, y = np.array(sorted(centers)).T
    return np.polyval(fx,x), np.polyval(fy,y), abs(fx[0]), abs(fy[0])


def admissible_matches(reference, x, tolerance):
    def extend(i, chosen):
        if i==len(reference):
            yield chosen
            return
        for j in np.flatnonzero(np.abs(x-reference[i]) <= tolerance):
            if j not in chosen:
                yield from extend(i+1, chosen+[j])
    return list(extend(0, []))


def graphic_sensitivity(reference, baseline, sensor, matches, y_step):
    # Allow a combined 2.5 pixels for marker-center and axis calibration error.
    # Perturb reference and median within their separate table-rounding bounds.
    allowance = 2.5*y_step+HALF_UNIT
    base_error = np.abs(baseline-reference)
    b_lo = np.maximum(0, base_error-2*HALF_UNIT)
    b_hi = base_error+2*HALF_UNIT
    lower, upper, count_low, count_high = [], [], [], []
    for match in matches:
        err = np.abs(sensor[match]-reference)
        lo = np.maximum(0,err-allowance)
        hi = err+allowance
        lower.append(float(np.mean(lo-b_hi)))
        upper.append(float(np.mean(hi-b_lo)))
        count_low.append(int(np.sum(hi<b_lo)))
        count_high.append(int(np.sum(lo<b_hi)))
    return {"admissible_pairings": len(matches), "combined_pixel_allowance": 2.5,
            "sensor_minus_median_mae_points": [min(lower),max(upper)],
            "children_with_lower_sensor_error": [min(count_low),max(count_high)]}


def analyze(pdf):
    reference, opposite, reported_r, reported_mape = observations(pdf)
    baselines = fit_constants(reference)
    median = baselines["median"]
    observed_x, sensor, dx, dy = scatter(pdf)
    allowed = admissible_matches(reference, observed_x, 2.5*dx+HALF_UNIT)
    if not allowed:
        raise ValueError("Graphical x positions do not match the video table")
    closest = min(allowed,key=lambda q: np.sum((observed_x[q]-reference)**2))
    predicted = sensor[closest]
    reading = losses(predicted,reference)
    r = float(np.corrcoef(reference,predicted)[0,1])
    if abs(reading["mape_percent"]-reported_mape)>1.0 or abs(r-reported_r)>0.02:
        raise ValueError("Graphical reading disagrees with the published LOSO summary")
    scores = {k:losses(v,reference) for k,v in baselines.items()}
    mape_lo,mape_hi = median_mape_range(reference,median)
    drop = []
    for i in range(len(reference)):
        remaining = np.delete(reference,i)
        fold_median = fit_constants(remaining)["median"]
        drop.append(float(np.mean(np.abs(np.delete(predicted,i)-remaining)-np.abs(fold_median-remaining))))
    return {"children":len(reference), "published_rf_loso":{"mape_percent":reported_mape,"r":reported_r},
            "other_child_baselines":scores,
            "published_rf_minus_median_mape_points":reported_mape-scores["median"]["mape_percent"],
            "table_rounding_range_for_mape_gap":[reported_mape-HALF_UNIT-mape_hi,reported_mape+HALF_UNIT-mape_lo],
            "maximum_discrepancy_between_complementary_video_columns_points":float(np.max(np.abs(reference+opposite-100))),
            "figure3_rf_loso":dict(reading, correlation_with_video=r),
            "figure3_rf_minus_median_mae_points":reading["mae_percentage_points"]-scores["median"]["mae_percentage_points"],
            "figure3_sensor_closer_children":int(np.sum(np.abs(predicted-reference)<np.abs(median-reference))),
            "graph_reading_sensitivity":graphic_sensitivity(reference,median,sensor,allowed,dy),
            "delete_one_fixed_rf_refitted_median_mae_gap_points":[min(drop),max(drop)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--thesis")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    write_aggregates(args.output, analyze(thesis_bytes(args.thesis)))
