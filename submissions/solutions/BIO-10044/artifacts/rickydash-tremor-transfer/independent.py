"""Verify the source moments from the published PDF and transfer with a direct-form filter."""
import argparse
import csv
import io
import itertools
import json
import re
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np
from PIL import Image
from scipy.signal import butter, filtfilt, lfilter, lfilter_zi
from scipy.stats import t

from sources import prepare

def close(a, b):
    np.testing.assert_allclose(a, b, atol=2e-6, rtol=0)

def published(cache):
    pdf = subprocess.check_output(["pdftotext", "-layout", str(cache / "tartu.pdf"), "-"], text=True)
    score_rows = re.findall(r"(?m)^\s*DBS-(?:off|on)\s+((?:[0-4]\s+){17}[0-4])\s*$", pdf)
    assert len(score_rows) == 2
    grades = np.array([int(d) for row in score_rows for d in row.split()])
    numbers = re.findall(r"(?m)^\s*ACC\s+([\d.]+)\s+\(([\d.]+),\s*([\d.]+)\)\s+([\d.]+)\s+\([^)]+\)\s+([\d.]+)\s+([\d.]+)\s*$", pdf)
    assert len(numbers) == 1
    a, ci_low, ci_high, b, r, r2 = map(float, numbers[0])
    n = len(grades)
    sem = a * np.sqrt((1 - r2) / r2 / (n-2))
    ci = a + np.array([-1, 1]) * t.ppf(.975, n-2) * sem
    assert [round(x, 3) for x in ci] == [ci_low, ci_high]
    # Independent reverse OLS solution using sufficient statistics and normal equations.
    zbar = a * grades.mean() + b
    ssy = grades @ grades - grades.sum()**2 / n
    cross = a * ssy
    ssz = a * cross / r2
    gram = [[n, n*zbar], [n*zbar, ssz + n*zbar*zbar]]
    rhs = [grades.sum(), cross + zbar*grades.sum()]
    constants = np.linalg.solve(gram, rhs)
    sse_reverse = grades @ grades - np.dot(constants, rhs)
    return grades, (a, b, r, r2), constants, np.sqrt(sse_reverse / n)

def check_figure(cache):
    img = np.asarray(Image.open(cache / "figure2b.jpg").convert("L"))
    assert img.shape == (748, 737)
    # Left axis of panel (c), labelled 10^2 in cm/s², and the grade-4 box to its right.
    tick_rows = img[52:97, 63:69].mean(axis=1)
    tick = 52 + int(tick_rows.argmin())
    mark_rows = (img[22:58, 295:345] < 110).sum(axis=1)
    marks = np.flatnonzero(mark_rows >= 12) + 22
    assert len(marks) and max(marks) + 15 < tick
    return int(tick), int(max(marks))

def target_columns(cache):
    rows = []
    with (cache / "ValidationData_RestingTremor.csv").open(newline="") as labels:
        for row in csv.DictReader(labels, delimiter=";"):
            if row["Disease"] == "PD" and row["WristAccelerometry"]:
                rows.append(row)
    with zipfile.ZipFile(cache / "validation-wrist.zip") as archive:
        arrays = []
        for r in rows:
            with archive.open(PurePosixPath(r["WristAccelerometry"]).name) as handle:
                reader = csv.reader(io.TextIOWrapper(handle), delimiter=";")
                assert next(reader) == ["Time", "X", "Y", "Z"]
                arrays.append(np.array([list(map(float, fields[1:])) for fields in reader]))
    return (arrays, np.array([int(r["RestingTremor"]) for r in rows]), np.array([r["SubjectID"] for r in rows]))

def accelerations(arrays):
    result = {}
    for degree in (2, 4):
        b, a = butter(degree, [.02, .8], btype="bandpass")
        initial = lfilter_zi(b, a)
        for i, x in enumerate(arrays):
            forward = lfilter(b, a, x, axis=0, zi=initial[:, None]*x[0])[0]
            zero = filtfilt(b, a, x, axis=0, padtype="odd", padlen=3*(len(b)-1))
            for phase, filt in [("forward", forward), ("zero", zero)]:
                magnitude = 980.665 * np.sqrt(np.sum(filt*filt, axis=1))
                start = (len(x)-1000)//2
                for name, part in [("all", magnitude), ("first", magnitude[:1000]),
                                   ("last", magnitude[-1000:]), ("central", magnitude[start:start+1000])]:
                    key = f"order{2*degree}_{phase}_{name}"
                    if key not in result:
                        result[key] = np.empty(len(arrays))
                    result[key][i] = sum(part)/len(part)
    return result

def errors(y, prediction):
    ordinal = np.clip(np.floor(prediction+.5), 0, 4)
    residual = prediction-y
    return dict(rmse=np.linalg.norm(residual)/np.sqrt(len(y)), mae=np.abs(residual).mean(),
                mean_error=residual.mean(), exact=sum(ordinal==y), over_one_apart=sum(abs(ordinal-y)>1),
                below_zero_continuous=sum(prediction<0), above_four_continuous=sum(prediction>4))

def check(cache, result):
    grades, params, coefs, apparent = published(cache)
    alpha, beta, r, r2 = params
    src = result["source"]
    close(coefs, [src["reverse_intercept"], src["reverse_slope"]])
    close(apparent, src["apparent_reverse_rmse"])
    tick, mark = check_figure(cache)
    bound_r2 = [max((r-.0005)**2, r2-.0005), min((r+.0005)**2, r2+.0005)]
    centered = np.var(grades)*len(grades)
    max_ss = max(a*a * centered * (1/R-1) for a in (alpha-.0005, alpha+.0005) for R in bound_r2)
    max_log = 4*(alpha+.0005) + beta+.0005 + max_ss**.5
    close(np.exp(max_log), src["upper_bound_single_grade4_acc_if_natural_log_cm_s2"])
    assert np.exp(max_log) < 100
    arrays, y, ids = target_columns(cache)
    values = accelerations(arrays)
    def verify(ypred, expected):
        for k, v in errors(y, ypred).items():
            close(v, expected[k])
    for name, acc in values.items():
        predictions = coefs[0] + np.log10(acc)*coefs[1]
        verify(predictions, result["filter_and_window_sensitivity"][name])
    z = np.log10(values["order4_zero_all"])
    pred = coefs[0]+z*coefs[1]
    base = np.repeat(np.mean(grades), len(y))
    verify(pred, result["reverse_regression"])
    verify(np.clip(pred, 0, 4), result["bounded_continuous_sensitivity"])
    verify(base, result["source_mean"])
    verify((z-beta)/alpha, result["algebraic_inverse"])
    close(np.corrcoef(z, y)[0, 1], result["target_pearson_r"])
    candidates = [R/aa*z + (1-R)*grades.mean()-R*bb/aa
                  for aa, bb, R in itertools.product([alpha-.0005, alpha+.0005], [beta-.0005, beta+.0005], bound_r2)]
    lo, hi = np.min(candidates, axis=0), np.max(candidates, axis=0)
    lower = np.where(y<lo, lo-y, np.where(y>hi, y-hi, 0))
    upper = np.where(abs(y-lo)>abs(y-hi), abs(y-lo), abs(y-hi))
    close([np.linalg.norm(lower)/len(y)**.5, np.linalg.norm(upper)/len(y)**.5],
          result["coefficient_rounding_rmse_envelope"])
    labels = sorted(set(ids))
    err = np.column_stack(((pred-y)**2, (base-y)**2))
    sizes = np.array([sum(ids==i) for i in labels])
    sums = np.array([err[ids==i].sum(axis=0) for i in labels])
    unc = result["uncertainty"]
    close(np.sqrt((sums/sizes[:, None]).mean(axis=0)), unc["equal_target_label_rmse_model_then_mean"])
    leave = [np.sqrt(err[ids!=i].mean(axis=0)) for i in labels]
    deltas = [b-a for a, b in leave]
    close([min(deltas), max(deltas)], unc["delete_one_target_label_rmse_gain_range"])
    rng = np.random.default_rng(unc["seed"])
    sample = []
    for _ in range(unc["bootstrap_draws"]):
        w = np.bincount(rng.choice(len(labels),len(labels)), minlength=len(labels))
        one, two = np.sqrt((w@sums)/(w@sizes))
        sample.append([one, two-one])
    bounds = np.percentile(sample, [2.5,97.5], axis=0).T
    close(bounds, [unc["model_rmse_interval"], unc["baseline_minus_model_rmse_interval"]])
    for g in result["by_grade"]:
        mask = y==g["clinical_score"]
        close([sum(mask), pred[mask].mean(), errors(y[mask], pred[mask])["exact"]],
              [g["trials"], g["mean_prediction"], g["exact"]])
    return {"Tartu_clinical_values_from_PDF":len(grades),
            "source_slope_95pct_interval_reproduced_from_36_observations":True,
            "grade4_marker_lower_pixel_row":mark,"hundred_cm_s2_tick_row":tick,
            "source_apparent_rmse_from_normal_equations":round(float(apparent),7),
            "Cologne_waveforms_checked":len(y),"processing_variants_checked":len(values),
            "paired_bootstrap_draws_checked":len(sample),"independent_external_rmse":round(float(errors(y,pred)["rmse"]),7)}

if __name__ == "__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache",type=Path)
    ap.add_argument("--result",type=Path,default=Path(__file__).with_name("result.json"))
    ap.add_argument("--out",type=Path)
    args=ap.parse_args()
    prepare(args.cache)
    text=json.dumps(check(args.cache,json.loads(args.result.read_text())),indent=2)+"\n"
    if args.out:
        args.out.write_text(text)
    else:
        print(text,end="")
