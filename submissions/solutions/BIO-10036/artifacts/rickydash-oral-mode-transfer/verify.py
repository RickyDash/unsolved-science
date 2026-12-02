"""Independently join the released tables and replay resamples as repeated observations."""

import argparse
import csv
import hashlib
import json
import math
import sqlite3
import statistics
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np


def close(value, expected):
    assert math.isclose(float(value), expected, abs_tol=5.2e-11, rel_tol=0), (value, expected)


def quantiles(values):
    q = statistics.quantiles(values, n=40, method="inclusive")
    return q[0], q[-1]


def bounds(samples, expected):
    for x, y in zip(quantiles(samples), expected):
        close(x, y)


def database(cache, result):
    db = sqlite3.connect(":memory:")
    db.execute("create table obs(src text,id text,day text,f integer,m integer,ambient integer,"
               "primary key(src,id))")
    for item in json.loads(Path(__file__).with_name("sources.json").read_text()):
        path = cache / item["name"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
        with path.open(encoding="utf-8-sig", newline="") as stream:
            if path.stem != "uci":
                next(stream)
                next(stream)
            for row in csv.DictReader(stream):
                if row["SubjectID"].strip():
                    values = [100 * float(row[c]) for c in ("aveOralF", "aveOralM", "T_atm")]
                    assert all(abs(x-round(x)) < 1e-7 for x in values)
                    db.execute("insert into obs values (?,?,?,?,?,?)",
                               (path.stem, row["SubjectID"].strip(), row.get("Date", "").strip(),
                                *(round(x) for x in values)))
    for camera in ("FLIR", "ICI"):
        whole = f"select id,day,f,m,ambient from obs where src='{camera}_groups1and2'"
        parts = f"select id,day,f,m,ambient from obs where src in ('{camera}_group1','{camera}_group2')"
        assert db.execute(whole + " except " + parts).fetchall() == []
        assert db.execute(parts + " except " + whole).fetchall() == []
        assert len(db.execute(whole).fetchall()) == len(db.execute(parts).fetchall())
    n = db.execute("select count(*) from obs a join obs b using(id,f,m,ambient)"
                   " where a.src='uci' and b.src='FLIR_groups1and2'").fetchone()[0]
    assert n == result["uci_oral_pairs_matched"] == db.execute("select count(*) from obs where src='uci'").fetchone()[0]
    for g in (1, 2):
        merged = db.execute("select count(*) from obs a join obs b using(id)"
                            " where a.src=? and b.src=?", (f"FLIR_group{g}", f"ICI_group{g}")).fetchone()[0]
        matched = db.execute("select count(*) from obs a join obs b using(id,day,f,m,ambient)"
                             " where a.src=? and b.src=?", (f"FLIR_group{g}", f"ICI_group{g}")).fetchone()[0]
        assert merged == matched == result["overlap_by_group"][g-1]
    return db


def source_rows(db, name, group):
    sources = [name] if name != "union" else ["FLIR", "ICI"]
    queries = ["select id,day,f,m,ambient from obs where src=?" for _ in sources]
    q = " union ".join(queries) + " order by id"
    rows = db.execute(q, [f"{cam}_group{group}" for cam in sources]).fetchall()
    assert len(rows) == len(set(row[0] for row in rows))
    return np.array([v[1] for v in rows]), np.array([v[2:] for v in rows], dtype=np.int64)


def metrics(c, w, affine=False):
    f1, m1, _ = c.T
    f2, m2, _ = w.T
    correction = m1.mean() - f1.mean()
    prediction = f2 + correction
    raw_mae = abs(f2-m2).mean()/100
    corrected_mae = abs(prediction-m2).mean()/100
    ans = {"cool_fast_mean": f1.mean()/100, "cool_monitor_mean": m1.mean()/100,
           "warm_fast_mean": f2.mean()/100, "warm_monitor_mean": m2.mean()/100,
           "cool_fast_minus_monitor": -correction/100, "warm_fast_minus_monitor": (f2.mean()-m2.mean())/100,
           "warm_corrected_minus_monitor": (prediction.mean()-m2.mean())/100, "warm_raw_mae": raw_mae,
           "warm_corrected_mae": corrected_mae, "warm_mae_reduction": raw_mae-corrected_mae}
    if affine:
        x, y = f1-f1.mean(), m1-m1.mean()
        slope = x.dot(y)/x.dot(x)
        difference = m1.mean() + slope*(f2-f1.mean()) - m2
        ans.update(affine_slope=slope, affine_bias=difference.mean()/100, affine_mae=abs(difference).mean()/100)
    return ans


def replay(c, w, days_c, days_w, unit, full):
    pooled = sorted(set(days_c) | set(days_w))
    separate = unit == "separate_days"
    left_days = sorted(set(days_c)) if separate else pooled
    right_days = sorted(set(days_w)) if separate else pooled
    pieces_c = [c[days_c==day] for day in left_days]
    pieces_w = [w[days_w==day] for day in right_days]

    def totals(pieces):
        return np.asarray([(len(piece), (piece[:, 0]-piece[:, 1]).sum()) for piece in pieces],
                          dtype=np.int64)

    summary_c, summary_w = totals(pieces_c), totals(pieces_w)
    rng_l, rng_r = np.random.default_rng(10036), np.random.default_rng(10037)
    output = defaultdict(list)
    missing = 0
    for start in range(0, 20000, 125):
        size = min(125, 20000-start)
        n1, n2 = (len(c), len(w)) if unit == "people" else (len(left_days), len(right_days))
        left = rng_l.integers(n1, size=(size, n1))
        right = left if unit == "joint_days" else rng_r.integers(n2, size=(size, n2))
        if not full:
            nc, sc = summary_c[left].sum(axis=1).T
            nw, sw = summary_w[right].sum(axis=1).T
            valid = (nc > 0) & (nw > 0)
            missing += int((~valid).sum())
            output["warm_corrected_minus_monitor"].extend((sw[valid]/nw[valid]-sc[valid]/nc[valid])/100)
            continue
        for lidx, ridx in zip(left, right):
            if unit == "people":
                training, testing = c[lidx], w[ridx]
            else:
                training = np.concatenate([pieces_c[i] for i in lidx])
                testing = np.concatenate([pieces_w[i] for i in ridx])
            if not len(training) or not len(testing):
                missing += 1
                continue
            for k, v in metrics(training, testing, affine=unit=="joint_days").items():
                output[k].append(v)
    return output, missing


def verify_dates_and_threshold(c, w, days_c, days_w, record):
    d = record["dates"]
    common = sorted(set(days_c) & set(days_w))
    all_days = sorted(set(days_c) | set(days_w))
    assert [len(set(days_c)),len(set(days_w)),len(common),len(all_days)] == [
        d["cool_days"],d["warm_days"],d["shared_days"],d["total_days"]]
    keep_c, keep_w = ~np.isin(days_c,common), ~np.isin(days_w,common)
    assert [int(keep_c.sum()), int(keep_w.sum())] == d["exclusive_people"]
    assert [int((~keep_c).sum()), int((~keep_w).sum())] == d["shared_people"]
    assert [len(set(days_c[keep_c])), len(set(days_w[keep_w]))] == d["exclusive_days"]
    close(metrics(c[keep_c],w[keep_w])["warm_corrected_minus_monitor"], d["exclusive_residual"])
    dist, skip = replay(c[keep_c],w[keep_w],days_c[keep_c],days_w[keep_w],"separate_days",False)
    bounds(dist["warm_corrected_minus_monitor"],d["exclusive_interval95"])
    assert skip == d["exclusive_ineligible_draws"]
    shared = [metrics(c[days_c==day],w[days_w==day])["warm_corrected_minus_monitor"] for day in common]
    close(statistics.mean(shared), d["shared_equal_day_residual"])
    rng = np.random.default_rng(10036)
    sample = np.take(shared, rng.integers(len(shared), size=(20000,len(shared)))).mean(axis=1)
    bounds(sample, d["shared_equal_day_interval95"])
    deletions = [metrics(c[days_c!=day],w[days_w!=day])["warm_corrected_minus_monitor"] for day in all_days]
    close(min(deletions), d["primary_delete_day_range"][0])
    close(max(deletions), d["primary_delete_day_range"][1])
    correction = Fraction(int((c[:,1]-c[:,0]).sum()), len(c))
    names = {(True,True):"both_high",(True,False):"fast_high_monitor_low",
             (False,True):"fast_low_monitor_high",(False,False):"both_low"}
    for method, offset in [("raw",0),("corrected",correction)]:
        counts = Counter(names[(int(f)+offset>=3800,int(m)>=3800)] for f,m,_ in w)
        assert all(counts[k]==v for k,v in record["warm_threshold_38"][method].items())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("cache"))
    parser.add_argument("--result", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    assert result["draws"]==20000 and result["seed"]==10036
    db = database(args.cache, result)
    for frame, record in result["frames"].items():
        days_c,c = source_rows(db,frame,1)
        days_w,w = source_rows(db,frame,2)
        assert record["participants"] == [len(c),len(w)]
        assert record["ambient_range"] == [[a[:,2].min()/100,a[:,2].max()/100] for a in (c,w)]
        points = metrics(c,w,affine=frame=="FLIR")
        for k,v in record["estimates"].items():
            close(points[k],v)
        samples, skip = replay(c,w,days_c,days_w,"joint_days",full=frame=="FLIR")
        bounds(samples["warm_corrected_minus_monitor"],record["day_interval95"])
        assert skip == record["ineligible_day_draws"]
        if frame=="FLIR":
            for k,v in record["all_day_intervals"].items():
                bounds(samples[k],v)
            for k,v in record["exploratory_affine"].items():
                close(points[k],v["estimate"])
                bounds(samples[k],v["day_interval95"])
            person, skipped_person = replay(c,w,days_c,days_w,"people",True)
            assert skipped_person == record["ineligible_person_draws"]
            for k,v in record["person_intervals"].items():
                bounds(person[k],v)
            verify_dates_and_threshold(c,w,days_c,days_w,record)
    print("Verified seven source hashes, SQL participant joins, all point estimates, "
          "threshold tables, day sensitivities and all 20,000-draw intervals.")
