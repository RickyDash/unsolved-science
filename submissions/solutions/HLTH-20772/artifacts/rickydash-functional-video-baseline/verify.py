"""Verify the median comparison from table text and a separate Bland–Altman figure."""
import argparse
from fractions import Fraction as F
from io import BytesIO
import itertools
import json
from pathlib import Path
import re
from statistics import mean, median
import subprocess

import numpy as np
from PIL import Image
from pypdf import PdfReader
from scipy import ndimage
from inputs import thesis_bytes, write_aggregates


def require(test, explanation):
    if not test:
        raise ValueError(explanation)


def near(value, target, tolerance, name):
    require(abs(value-target)<=tolerance, f"{name}: {float(value)} versus {float(target)}")


def reference_table(pdf):
    doc = PdfReader(BytesIO(pdf))
    text = " ".join(doc.pages[36].extract_text().split())
    row = r"\bP\d+ \d+\.\d+ [MF] [RL] [12] (\d+\.\d+) (\d+\.\d+) 0\.\d+"
    matches = re.findall(row,text)
    require(len(matches)==10,"Could not read ten FHU rows from Table 4")
    refs = sorted(F(functional) for _,functional in matches)
    mismatch = max(abs(F(nonfunctional)+F(functional)-100) for nonfunctional,functional in matches)
    summary = " ".join(doc.pages[31].extract_text().split())
    ns = re.search(r"Machine Learning \(RF-LOSO\) ([\d.]+) [\d.]+ ([\d.]+)%",summary)
    return refs, mismatch, F(ns[1]), F(ns[2])


def check_reference_predictions(refs, reported_mape, primary):
    predictions = {name: [] for name in ("median", "mean", "mape_optimal")}
    for i in range(len(refs)):
        train = refs[:i]+refs[i+1:]
        # Minimize each training objective over observed knots, independently of the
        # order-statistic/weight formula used in the primary calculation.
        predictions["median"].append(min(train,key=lambda a: sum(abs(a-y) for y in train)))
        predictions["mean"].append(mean(train))
        predictions["mape_optimal"].append(min(train,key=lambda a: sum(abs(a-y)/y for y in train)))
    for key, predictions_i in predictions.items():
        errors = [a-y for a,y in zip(predictions_i,refs,strict=True)]
        observed = [mean(map(abs,errors)), 100*mean(abs(d)/y for d,y in zip(errors,refs)), mean(errors)]
        row = primary["other_child_baselines"][key]
        for target, name in zip(observed, ["mae_percentage_points","mape_percent","bias_prediction_minus_video_points"]):
            near(row[name], target, 1e-7, key+" "+name)
    lo,hi = primary["table_rounding_range_for_mape_gap"]
    half = F(1,200)
    # Every corner must fall within the conservative interval, including rounding
    # in the published error. Interior coverage follows from the interval calculation.
    for direction in itertools.product((-1,1),repeat=len(refs)):
        ys=[v+sign*half for v,sign in zip(refs,direction)]
        ratios=[abs(median(ys[:i]+ys[i+1:])-y)/y for i,y in enumerate(ys)]
        gap=reported_mape-100*mean(ratios)
        require(lo-1e-7<=float(gap-half) and float(gap+half)<=hi+1e-7,"Table rounding check")
    return predictions["median"]


def grouped_ticks(indices):
    chunks = np.split(indices,np.flatnonzero(np.diff(indices)>1)+1)
    return [float(x.mean()) for x in chunks if len(x)]


def scale(value, ticks, low, high):
    return low+(high-low)*(value-ticks[0])/(ticks[-1]-ticks[0])


def read_bland_altman(pdf):
    # Render the printed page with Poppler rather than reading the Figure 3 image.
    # In the LOSO panel of Figure 4, x=(video+RF)/2 and y=video-RF.
    command = ["pdftoppm","-f","35","-l","35","-singlefile","-r","145","-png","-"]
    image = subprocess.run(command,input=pdf,capture_output=True,check=True).stdout
    im = np.asarray(Image.open(BytesIO(image)).convert("RGB")).astype(int)
    require(im.shape==(1595,1233,3),"Unexpected Figure 4 page geometry")
    dark = im.max(axis=2)<165
    xticks = grouped_ticks(np.flatnonzero(dark[1290,413:861])+413)
    yticks = grouped_ticks(np.flatnonzero(dark[1110:1290,415])+1110)
    require(len(xticks)==9 and len(yticks)==5,"Axis tick count")
    r,g,b = im[1115:1285,418:864].transpose(2,0,1)
    blue = (b-r>70) & (g-r>30) & (b>100)
    # A printed numeric annotation interrupts one blue dot. Dilate only for grouping,
    # then calculate the centers using the original colored pixels.
    masks, n = ndimage.label(ndimage.binary_dilation(blue,structure=np.ones((5,5))))
    require(n==10,"Expected ten distinct Bland–Altman observations")
    centers = ndimage.center_of_mass(blue,masks,range(1,n+1))
    subjects=[]
    for y,x in centers:
        middle = scale(x+418,xticks,15,55)
        difference = scale(y+1115,yticks,100,-100)
        subjects.append((middle+difference/2,middle-difference/2))
    return np.array(sorted(subjects)).T


def check(pdf, primary):
    refs, discordance, r, mape = reference_table(pdf)
    require(len(refs)==primary["children"],"Cohort size")
    near(primary["maximum_discrepancy_between_complementary_video_columns_points"],discordance,1e-7,"Table precision")
    near(primary["published_rf_loso"]["mape_percent"],mape,1e-7,"Printed MAPE")
    near(primary["published_rf_loso"]["r"],r,1e-7,"Printed correlation")
    med = check_reference_predictions(refs,mape,primary)
    exact_gap = mape-100*mean(abs(v-z)/z for v,z in zip(med,refs))
    near(primary["published_rf_minus_median_mape_points"],exact_gap,1e-7,"Published minus baseline MAPE")
    ref = np.asarray(refs,dtype=float)
    base = np.asarray(med,dtype=float)
    chart_ref, model = read_bland_altman(pdf)
    observed_deviation = float(np.max(np.abs(chart_ref-ref)))
    require(observed_deviation<0.8,"Inverted Bland–Altman reference disagrees with Table 4")
    delta=model-ref
    sensor_closer=int(np.sum(np.abs(delta)<np.abs(base-ref)))
    extra=float(np.mean(np.abs(delta)-np.abs(base-ref)))
    graph_range=primary["graph_reading_sensitivity"]["sensor_minus_median_mae_points"]
    require(graph_range[0]<=extra<=graph_range[1],"Second figure disagrees with primary MAE envelope")
    count_range=primary["graph_reading_sensitivity"]["children_with_lower_sensor_error"]
    require(count_range[0]<=sensor_closer<=count_range[1],"Count outside primary reading envelope")
    mape_graph=float(100*np.mean(np.abs(delta)/ref))
    graph_r=float(np.corrcoef(ref,model)[0,1])
    near(mape_graph,float(mape),1.0,"Bland–Altman reconstruction of published MAPE")
    near(graph_r,float(r),0.02,"Bland–Altman reconstruction of published correlation")
    return {"children":len(refs),"table_rounding_corners_checked":2**len(refs),
            "published_rf_minus_median_mape_points":float(exact_gap),
            "figure4_max_inverted_reference_discrepancy_points":observed_deviation,
            "figure4_rf_mae_points":float(np.abs(delta).mean()),"figure4_rf_mape_percent":mape_graph,
            "figure4_rf_bias_prediction_minus_video_points":float(delta.mean()),
            "figure4_rf_correlation":graph_r,"figure4_rf_minus_median_mae_points":extra,
            "figure4_children_with_lower_rf_error":sensor_closer}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--thesis")
    parser.add_argument("--result",type=Path,required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    write_aggregates(args.output,check(thesis_bytes(args.thesis),json.loads(args.result.read_bytes())))
