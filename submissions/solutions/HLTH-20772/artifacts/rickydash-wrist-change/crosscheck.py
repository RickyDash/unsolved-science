"""Independent DOCX table reader and numerical reconstruction of result.json."""
import argparse
import json
import math
import statistics
from decimal import Decimal
from pathlib import Path
from xml.dom.minidom import parseString
from zipfile import ZipFile

import numpy as np


def table_rows(table):
    result = []
    for row in table.getElementsByTagName("w:tr"):
        cells = []
        for cell in row.getElementsByTagName("w:tc"):
            cells.append("".join(t.firstChild.data for t in cell.getElementsByTagName("w:t")
                                 if t.firstChild is not None))
        result.append(cells)
    return result


def visit_pairs(tables, field):
    for table in tables:
        rows = table_rows(table)
        if field not in rows[1]:
            continue
        idx = rows[1].index(field)
        rows = [r for r in rows[2:] if len(r) == len(rows[1])]
        pairs = {}
        for first, last in zip(rows[::2], rows[1::2], strict=True):
            label = first[0]
            assert label and label not in pairs and last[0] in ("", label)
            assert (first[1], last[1]) == ("Baseline", "Follow-up")
            pairs[label] = Decimal(first[idx]), Decimal(last[idx])
        return pairs
    raise ValueError(field)


def midranks(v):
    ordered = sorted(v)
    return [(ordered.index(n) + (len(v) - 1 - ordered[::-1].index(n))) / 2 for n in v]


def corr(a, b):
    return statistics.correlation(midranks(a), midranks(b))


def percentile(sorted_values, p):
    position = (len(sorted_values) - 1) * p
    lo = math.floor(position)
    frac = position - lo
    return (1 - frac) * sorted_values[lo] + frac * sorted_values[math.ceil(position)]


def equal(actual, expected):
    assert math.isclose(float(actual), float(expected), abs_tol=1e-10), (actual, expected)


def prediction_errors(x, y):
    errors = {k: [] for k in ("no_change", "training_mean", "with_wrist")}
    for i, observed in enumerate(y):
        a = x[:i] + x[i+1:]
        b = y[:i] + y[i+1:]
        mx, my = statistics.mean(a), statistics.mean(b)
        slope = sum((v-mx)*(w-my) for v,w in zip(a,b)) / sum((v-mx)**2 for v in a)
        for name, value in (("no_change", 0), ("training_mean", my),
                            ("with_wrist", my+slope*(x[i]-mx))):
            errors[name].append(value-observed)
    rmse = {k: math.sqrt(statistics.mean(e*e for e in v)) for k,v in errors.items()}
    mae = {k: statistics.mean(map(abs,v)) for k,v in errors.items()}
    return rmse, mae


def prob_at_most(n, k, rate):
    return sum(math.comb(n, j) * rate**j * (1-rate)**(n-j) for j in range(k+1))


def decreasing_root(f, target):
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo+hi)/2
        if f(mid) > target:
            lo = mid
        else:
            hi = mid
    return (hi+lo)/2


def main(source, result):
    with ZipFile(source) as z:
        tables = parseString(z.read("word/document.xml")).getElementsByTagName("w:tbl")
    wrist, aha = (visit_pairs(tables, c) for c in ("Magnitude ratio", "AHA"))
    paretic = visit_pairs(tables, "Paretic average activity counts")
    less = visit_pairs(tables, "Nonparetic average activity counts")
    assert wrist.keys() == paretic.keys() == less.keys()
    for child, published in wrist.items():
        for a, b, m in zip(paretic[child], less[child], published):
            assert abs(math.log(a/b) - float(m)) <= 0.0005
    d = json.loads(result.read_text())
    children = sorted(wrist, key=lambda label: int(label.split()[-1]))
    assert set(aha) == set(children) and len(wrist) == d["n_children"] == 13
    for values, names in ((wrist, ("baseline_wrist_log_ratio", "followup_wrist_log_ratio")),
                          (aha, ("baseline_aha_units", "followup_aha_units"))):
        for j, key in enumerate(names):
            equal(statistics.mean(v[j] for v in values.values()), d["means"][key])
    for j, key in enumerate(("baseline", "followup")):
        equal(corr([wrist[i][j] for i in children], [aha[i][j] for i in children]), d["spearman"][key])
    x = [float(wrist[i][1]-wrist[i][0]) for i in children]
    y = [float(aha[i][1]-aha[i][0]) for i in children]
    equal(corr(x,y), d["spearman"]["changes"])
    rr, ma = prediction_errors(x,y)
    hold = d["held_out"]
    for key in rr:
        equal(rr[key], hold["rmse"][key])
        equal(ma[key], hold["mae"][key])
    for key in ("training_mean", "no_change"):
        equal(rr[key]-rr["with_wrist"], hold["rmse_gain_over_"+key])
    deleted_corr, deleted_gain = [], []
    for i in range(len(y)):
        xx, yy = x[:i]+x[i+1:], y[:i]+y[i+1:]
        errors, _ = prediction_errors(xx, yy)
        deleted_gain.append(errors["training_mean"]-errors["with_wrist"])
        deleted_corr.append(corr(xx,yy))
    for values,expected in ((deleted_gain,hold["gain_over_training_mean_delete_one_range"]),
                            (deleted_corr,d["spearman"]["delete_one_range"])):
        equal(min(values),expected[0])
        equal(max(values),expected[1])
    threshold = [(a,b) for a,b in zip(x,y) if abs(b) >= 5]
    t = d["aha_change"]
    n = len(threshold)
    k = sum(a*b > 0 for a,b in threshold)
    assert (n,k,sum(a*b<0 for a,b in threshold),sum(a==0 for a,b in threshold)) == (
        t["reached_5_units"],t["same_wrist_direction"],t["opposite_wrist_direction"],t["zero_wrist_change"])
    assert (sum(b>=5 for b in y),sum(b<=-5 for b in y)) == (
        t["increased_by_at_least_5"],t["decreased_by_at_least_5"])
    equal(decreasing_root(lambda p: prob_at_most(n,k-1,p),0.975), t["same_direction_exact_95"][0])
    equal(decreasing_root(lambda p: prob_at_most(n,k,p),0.025), t["same_direction_exact_95"][1])
    boot = d["spearman"]["bootstrap"]
    assert boot["seed"] == 20772 and boot["requested_draws"] == 9999
    gen = np.random.default_rng(20772)
    reps = []
    for group in gen.integers(0,len(y),(9999,len(y))):
        a,b = [x[i] for i in group], [y[i] for i in group]
        if len(set(a)) > 1 and len(set(b)) > 1:
            reps.append(corr(a,b))
    reps.sort()
    equal(len(reps),boot["valid_draws"])
    for p,expected in zip((0.025,0.975),boot["interval"]):
        equal(percentile(reps,p),expected)
    print("PASS: independent table linkage, ranks, bootstrap, thresholds, and held-out fits.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("result", type=Path)
    a = ap.parse_args()
    main(a.source,a.result)
