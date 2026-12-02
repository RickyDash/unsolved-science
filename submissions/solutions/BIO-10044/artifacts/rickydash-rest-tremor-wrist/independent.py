"""Independent raw-signal and clinical-score check against the authors' stored MATLAB model."""
import argparse
import csv
import io
import json
import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path, PurePosixPath

import h5py
import numpy as np
from scipy.optimize import least_squares
from scipy.signal import butter, sosfilt, sosfilt_zi
from scipy.special import exprel

from sources import prepare

def table2(cache):
    root = ET.parse(cache / "paper.xml")
    table = root.find(".//table-wrap[@id='sensors-23-08621-t002']")
    task, site = None, None
    for row in table.findall(".//tr"):
        cells = ["".join(cell.itertext()).strip() for cell in row]
        if cells[0] in ("Resting Tremor", "Postural Tremor"):
            task = cells.pop(0)
        if cells[0] in ("Finger", "Wrist"):
            site = cells.pop(0)
        if task == "Resting Tremor" and site == "Wrist" and cells[0] == "Mean Acceleration":
            return [float(v.replace("−", "-").rstrip("%")) for v in cells[1:]]
    raise ValueError("Published model row missing")

def raw(cache, prefix):
    sos = butter(3, [0.06, 0.24], btype="bandpass", output="sos")
    stationary = sosfilt_zi(sos)
    def filter_axis(axis):
        extension = np.concatenate((2*axis[0] - axis[18:0:-1], axis, 2*axis[-1] - axis[-2:-20:-1]))
        forward, _ = sosfilt(sos, extension, zi=stationary * extension[0])
        reverse, _ = sosfilt(sos, forward[::-1], zi=stationary * forward[-1])
        return reverse[::-1][18:-18]
    source = "TrainingData" if prefix == "training" else "ValidationData"
    with (cache / (source + "_RestingTremor.csv")).open(newline="") as labels:
        records = [r for r in csv.DictReader(labels, delimiter=";") if r["WristAccelerometry"]]
    points = []
    with zipfile.ZipFile(cache / (prefix + "-wrist.zip")) as archive:
        for record in records:
            name = PurePosixPath(record["WristAccelerometry"]).name
            with archive.open(name) as body, io.TextIOWrapper(body, newline="") as text:
                reader = csv.reader(text, delimiter=";")
                assert next(reader) == ["Time", "X", "Y", "Z"]
                vector = np.array([(float(x), float(y), float(z)) for _, x, y, z in reader])[200:]
            x, y, z = (filter_axis(axis) for axis in vector.T)
            points.append(float(np.mean(np.sqrt(x*x + y*y + z*z))))
    return (np.array(points), np.array([int(r["RestingTremor"]) for r in records]),
            np.array([r["Side"] for r in records]), np.array([r["SubjectID"] for r in records]),
            np.array([r["Disease"] for r in records]))

def independent_fit(x, y, target):
    # Fit all three parameters jointly in a centered basis. This stays stable near c=0.
    center = np.log(x).mean()
    w = np.log(x) - center
    def curve(theta, u):
        level, slope, power = theta
        return level + slope * u * exprel(power * u)
    fit = least_squares(lambda theta: curve(theta, w) - y, [0.0, 1.0, 1.0],
                        bounds=([-np.inf, -np.inf, -2], [np.inf, np.inf, 2]),
                        ftol=1e-13, gtol=1e-12, xtol=1e-13, max_nfev=4000)
    assert fit.success and abs(fit.x[2]) < 1.99
    return curve(fit.x, np.log(target) - center)

def category(pred):
    return np.array([math.floor(v + 0.5) if v >= 0 else math.ceil(v - 0.5) for v in pred])

def metrics(y, pred):
    levels = category(pred)
    assert set(levels) <= set(range(5))
    diff = abs(y - levels)
    expected_distance = np.abs(y[:, None] - levels[None, :]).mean()
    return {"rmse": math.sqrt(np.dot(y-pred, y-pred)/len(y)), "mae": np.abs(y-pred).mean(),
            "exact": np.count_nonzero(diff == 0), "one_apart": np.count_nonzero(diff == 1),
            "over_one_apart": np.count_nonzero(diff > 1), "weighted_kappa": 1 - diff.mean()/expected_distance}

def refit(train, val, use):
    x, y, side = train[:3]
    xx, _, ss = val[:3]
    p = independent_fit(x[use], y[use], xx)
    q = np.empty(len(xx))
    for label in ("right", "left"):
        tr, te = use & (side == label), ss == label
        q[te] = independent_fit(x[tr], y[tr], xx[te])
    return p, q

def check(cache, result):
    train, val = (raw(cache, s) for s in ("training", "validation"))
    x, y = train[:2]
    xx, yy, sides, labels, disease = val
    with h5py.File(cache / "resting-wrist-model.mat") as mat:
        # These HDF5 paths belong to OSF ztv9d v1 (SHA-256 in sources.json).
        stored_x = mat["#refs#/9e/X"][...].ravel()
        stored_y = mat["#refs#/9e/y"][...].ravel()
        b, a, c = mat["#refs#/8l"][...].ravel()
    max_feature_error = np.max(abs(x - stored_x))
    assert np.array_equal(y, stored_y) and max_feature_error < 1e-10
    stored = b + a * xx**c
    published = table2(cache)
    m = metrics(yy, stored)
    computed = [round(a, 3), round(b, 3), round(c, 3), round(m["rmse"], 3),
                round(m["weighted_kappa"], 3)]
    computed += [round(100 * m[name] / len(yy), 1) for name in ("exact", "one_apart", "over_one_apart")]
    assert computed == published
    p, q = refit(train, val, np.ones(len(x), dtype=bool))
    assert max(abs(p-stored)) < 1e-5
    def close(observed, expected):
        np.testing.assert_allclose(observed, expected, rtol=0, atol=2e-6)
    for group, chosen in [("overall", np.ones(len(yy), dtype=bool)), ("ET", disease == "ET"),
                          ("PD", disease == "PD"), ("left", sides == "left"), ("right", sides == "right")]:
        wanted = result["overall"] if group == "overall" else result["by_group"][group]
        if group != "overall":
            close(np.bincount(yy[chosen], minlength=5), wanted["clinical_counts_0_to_4"])
            source_index = 2 if group in ("left", "right") else 4
            mode = int(np.bincount(y[train[source_index] == group], minlength=5).argmax())
            assert wanted["training_mode"] == {"score": mode, "exact_in_validation": sum(yy[chosen] == mode)}
        for name, pred in (("all_arms", p), ("same_side", q)):
            for key, value in metrics(yy[chosen], pred[chosen]).items():
                close(value, wanted[name][key])
    for k in range(5):
        sub = yy == k
        ref = result["by_clinical_score"][k]
        close([sum(sub), sum(category(p[sub]) == k), sum(category(q[sub]) == k)],
              [ref["trials"], ref["exact_all_arms"], ref["exact_same_side"]])
    exact_p, exact_q = category(p) == yy, category(q) == yy
    assert result["exact_switches"] == {"lost": sum(exact_p & ~exact_q), "gained": sum(exact_q & ~exact_p)}
    names = sorted(set(labels))
    blocks = [labels == name for name in names]
    sq = np.column_stack(((p-yy)**2, (q-yy)**2))
    hit = np.column_stack((exact_p, exact_q))
    total = np.array([sq[block].sum(axis=0) for block in blocks])
    correct = np.array([hit[block].sum(axis=0) for block in blocks])
    counts = np.array([sum(block) for block in blocks])
    stability = result["stability"]
    for j, key in enumerate(("all_arms", "same_side")):
        close(np.sqrt(np.mean(total[:, j] / counts)), stability["equal_release_label_rmse"][key])
        close(np.mean(correct[:, j] / counts), stability["equal_release_label_exact_fraction"][key])
    rng = np.random.default_rng(stability["bootstrap_seed"])
    sim = []
    for _ in range(stability["bootstrap_draws"]):
        weight = np.bincount(rng.choice(len(names), len(names)), minlength=len(names))
        n = weight @ counts
        r = np.sqrt(weight @ total / n)
        h = weight @ correct / n
        sim.append([r[0], r[1], r[1]-r[0], h[1]-h[0]])
    percentiles = np.percentile(sim, [2.5, 97.5], axis=0).T
    close(percentiles, [stability["conditional_rmse_intervals"]["all_arms"],
                        stability["conditional_rmse_intervals"]["same_side"],
                        stability["paired_rmse_delta_interval"], stability["paired_exact_fraction_delta_interval"]])
    def difference(y, first, second):
        return math.sqrt(np.mean((second-y)**2)) - math.sqrt(np.mean((first-y)**2))
    val_deltas = [difference(yy[~mask], p[~mask], q[~mask]) for mask in blocks]
    training_deltas = [difference(yy, *refit(train, val, train[3] != name)) for name in set(train[3])]
    close([min(val_deltas), max(val_deltas)], stability["delete_one_validation_label_rmse_delta_range"])
    close([min(training_deltas), max(training_deltas)], stability["delete_one_training_label_refit_rmse_delta_range"])
    return {"training_features_checked_against_authors_model": len(x),
            "maximum_absolute_difference_in_g": float(f"{max_feature_error:.3g}"),
            "training_ratings_matched": len(y), "held_out_wrist_trials": len(yy),
            "published_table_2_values_matched": len(published),
            "largest_validation_score_difference_stored_vs_refit": float(f"{max(abs(p-stored)):.3g}"),
            "independent_same_side_rmse": round(metrics(yy, q)["rmse"], 7),
            "independent_same_side_exact": int(sum(exact_q)),
            "paired_bootstrap_draws_checked": len(sim), "delete_one_training_refits_checked": len(training_deltas),
            "delete_one_validation_groups_checked": len(val_deltas)}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--result", type=Path, default=Path(__file__).with_name("result.json"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    prepare(args.cache)
    summary = json.dumps(check(args.cache, json.loads(args.result.read_text())), indent=2) + "\n"
    if args.out:
        args.out.write_text(summary)
    else:
        print(summary, end="")
