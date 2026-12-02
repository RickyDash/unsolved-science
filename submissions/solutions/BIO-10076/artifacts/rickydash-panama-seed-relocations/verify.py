"""Recover trajectories in SQL and check all predictions with a stacked least-squares fit."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sqlite3
from statistics import mean

import numpy as np


INPUT_HASHES = {
    "events.csv": "ab4308fb3b2d1e042dc94a5e0508dd5003227124ee7dd9ebc9c691d463b77244",
    "reference.csv": "03bd79d8b9bf328f94ab6b7176d88a96a198099ea088c1be24b1b560bf6cf09e",
}
MODELS = ("drift", "vector", "stay", "repeat")


def load_rows(base, filename):
    blob = gzip.decompress((base / (filename + ".gz")).read_bytes())
    assert hashlib.sha256(blob).hexdigest() == INPUT_HASHES[filename]
    return list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))))


def tabulated(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


SQL = """
CREATE TABLE distinct_fixes AS
 SELECT DISTINCT seed,stamp,substr(local,1,10) lday, CAST(round(e) AS INTEGER) e, CAST(round(n) AS INTEGER) n FROM obs;
CREATE TABLE ambiguous AS SELECT DISTINCT seed FROM (
 SELECT seed,stamp FROM distinct_fixes GROUP BY seed,stamp HAVING count(*)>1);
CREATE TABLE steps AS
 WITH lags AS (
 SELECT *,lag(e) OVER w le,lag(n) OVER w ln
 FROM distinct_fixes WHERE seed NOT IN (SELECT seed FROM ambiguous)
 WINDOW w AS (PARTITION BY seed ORDER BY stamp)
 ), changes AS (SELECT * FROM lags WHERE le IS NULL OR e<>le OR n<>ln)
 SELECT *,row_number() OVER (PARTITION BY seed ORDER BY stamp) ord FROM changes;
CREATE TABLE chain AS
 SELECT r.seed,r.deployment, max(t.ord)>3 later_fix,
 max(e) FILTER (WHERE ord=1) e0, max(n) FILTER (WHERE ord=1) n0,
 max(substr(stamp,1,10)) FILTER (WHERE ord=1) utc0, max(lday) FILTER (WHERE ord=1) local0,
 max(e) FILTER (WHERE ord=2) e1, max(n) FILTER (WHERE ord=2) n1,
 max(substr(stamp,1,10)) FILTER (WHERE ord=2) utc1, max(lday) FILTER (WHERE ord=2) local1,
 max(e) FILTER (WHERE ord=3) e2, max(n) FILTER (WHERE ord=3) n2,
 max(substr(stamp,1,10)) FILTER (WHERE ord=3) utc2, max(lday) FILTER (WHERE ord=3) local2
 FROM ref r JOIN steps t ON t.seed=r.seed GROUP BY r.seed
 HAVING max(t.ord)>=3 AND utc0=r.deployment;
"""


def raw_to_cohort(db, inputs, outputs, audit):
    refs = load_rows(inputs, "reference.csv")
    events = load_rows(inputs, "events.csv")
    db.execute("CREATE TABLE ref(seed TEXT PRIMARY KEY,deployment TEXT)")
    db.executemany(
        "INSERT INTO ref VALUES (?,?)", [(r["animal-id"], r["deploy-on-date"]) for r in refs]
    )
    db.execute(
        "CREATE TABLE obs(id INTEGER PRIMARY KEY,seed TEXT,stamp TEXT,local TEXT,e REAL,n REAL)"
    )
    for r in events:
        assert r["individual-local-identifier"] == r["tag-local-identifier"]
        assert r["utm-zone"] == "17N" and r["taxon-detail"] == "Astrocaryum standleyanum"
    db.executemany(
        "INSERT INTO obs VALUES (?,?,?,?,?,?)",
        [
            (
                r["event-id"],
                r["individual-local-identifier"],
                r["timestamp"],
                r["study-local-timestamp"],
                r["utm-easting"],
                r["utm-northing"],
            )
            for r in events
        ],
    )
    db.executescript(SQL)
    cohort = [dict(r) for r in db.execute("SELECT * FROM chain ORDER BY seed")]
    published = tabulated(outputs / "chains.csv")
    truth = {r["seed"]: {k: str(v) for k, v in r.items()} for r in cohort}
    assert len(published) == len(truth) and all(truth[r["seed"]] == r for r in published)
    assert (audit["deployment_rows"], audit["events"]) == (len(refs), len(events))
    namb = db.execute("SELECT count(*) FROM ambiguous").fetchone()[0]
    assert audit["selection"] == {
        "ambiguous_timestamp": namb,
        "eligible_chains": len(cohort),
        "fewer_than_two_relocations": len(refs) - namb - len(cohort),
    }
    cur = db.execute(
        "SELECT DISTINCT e,n FROM distinct_fixes JOIN "
        "(SELECT seed,min(stamp) stamp FROM obs GROUP BY seed) USING(seed,stamp)"
    )
    assert audit["distinct_coordinates_at_any_tied_or_untied_first_time"] == len(cur.fetchall())
    assert audit["distinct_origins_on_unambiguous_tracks"] == len(
        db.execute("SELECT DISTINCT e,n FROM steps WHERE ord=1").fetchall()
    )
    assert audit["distinct_origins_on_eligible_chains"] == len({(r["e0"], r["n0"]) for r in cohort})
    return cohort


def setup_panel(cohort, config, deleted_origin):
    radius, min_step, clock = config
    rows = [
        r
        for r in cohort
        if (r["e0"], r["n0"]) != deleted_origin
        and r[clock + "0"] == r["deployment"]
        and math.hypot(r["e1"] - r["e0"], r["n1"] - r["n0"]) >= min_step
    ]
    origins = [(r["e0"], r["n0"]) for r in rows]
    first = np.array([(r["e1"] - r["e0"], r["n1"] - r["n0"]) for r in rows], dtype=float)
    second = np.array([(r["e2"] - r["e1"], r["n2"] - r["n1"]) for r in rows], dtype=float)
    output = {}
    for i, target in enumerate(rows):
        use = [
            j
            for j, r in enumerate(rows)
            if r[clock + "2"] < target[clock + "1"] and math.dist(origins[i], origins[j]) > radius
        ]
        counts = Counter(origins[j] for j in use)
        if len(use) < 12 or len(counts) < 5:
            continue
        # Two coordinate rows per training seed, with separate east and north intercepts.
        # A single slope multiplies the corresponding first-displacement component.
        w = np.sqrt([1 / counts[origins[j]] for j in use]).repeat(2)
        design = np.tile([[1.0, 0.0], [0.0, 1.0]], (len(use), 1))
        response = second[use].reshape(-1) * w
        drift, *_ = np.linalg.lstsq(design * w[:, None], response, rcond=None)
        full = np.column_stack((design, first[use].reshape(-1)))
        coef, _, rank, _ = np.linalg.lstsq(full * w[:, None], response, rcond=None)
        if rank < 3:
            coef = np.append(drift, 0.0)
        predicted_steps = {
            "stay": np.zeros(2),
            "repeat": first[i],
            "drift": drift,
            "vector": coef[:2] + first[i] * coef[2],
        }
        outputs = {}
        for model, step in predicted_steps.items():
            outputs[model + "_east"] = target["e1"] + step[0]
            outputs[model + "_north"] = target["n1"] + step[1]
            outputs[model + "_error2"] = math.dist(step, second[i]) ** 2
        output[target["seed"]] = {
            "seed": target["seed"],
            "e0": origins[i][0],
            "n0": origins[i][1],
            "later_fix": target["later_fix"],
            "train_seeds": len(use),
            "train_origins": len(counts),
            "beta": float(coef[2]),
            **outputs,
        }
    return len(rows), output


def close(a, b):
    assert math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-7), (a, b)


def check_summary(rows, summary, origin_table=None):
    per = defaultdict(list)
    for r in rows.values():
        per[r["e0"], r["n0"]].append(r)
    assert len(rows) == summary["targets"] and len(per) == summary["origins"]
    if origin_table is not None:
        assert set(origin_table) == set(per)
    scores = {}
    improvements = 0
    for model in MODELS:
        squared, absolute = [], []
        for loc, observations in per.items():
            sq = [o[model + "_error2"] for o in observations]
            mse = mean(sq)
            mae = mean(math.sqrt(v) for v in sq)
            squared.append(mse)
            absolute.append(mae)
            if model == "vector":
                improvements += int(mse < mean(o["drift_error2"] for o in observations))
            if origin_table is not None:
                exported = origin_table[loc]
                assert int(exported["count"]) == len(sq)
                close(mse, exported[model + "_mse"])
                close(mae, exported[model + "_mean_error"])
        scores[model] = math.sqrt(mean(squared))
        stated = summary["scores"][model]
        close(scores[model], stated["origin_balanced_rms_m"])
        close(mean(absolute), stated["origin_balanced_mean_m"])
        close(
            math.sqrt(mean(r[model + "_error2"] for r in rows.values())),
            stated["seed_pooled_rms_m"],
        )
    assert improvements == summary["origins_with_lower_vector_mse"]
    close(scores["vector"] - scores["drift"], summary["vector_minus_drift_rms_m"])
    slopes = [r["beta"] for r in rows.values()]
    close(min(slopes), summary["slope_range"][0])
    close(max(slopes), summary["slope_range"][1])


def verify(source, outputs):
    result = json.loads((outputs / "results.json").read_text())
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        chains = raw_to_cohort(db, source, outputs, result["audit"])
    forecasts = tabulated(outputs / "forecasts.csv")
    origin_table = tabulated(outputs / "origins.csv")
    configs = {
        "primary": (50, 0, "utc"),
        "distinct_origin": (0, 0, "utc"),
        "buffer_100m": (100, 0, "utc"),
        "initial_10m": (50, 10, "utc"),
        "local_calendar": (50, 0, "local"),
    }
    primary = None
    for name, config in configs.items():
        candidates, rows = setup_panel(chains, config, None)
        reported = [r for r in forecasts if r["panel"] == name]
        assert candidates == result["panels"][name]["candidate_chains"]
        assert len(rows) == len(reported) and set(rows) == {r["seed"] for r in reported}
        for saved in reported:
            for k, v in rows[saved["seed"]].items():
                if k != "seed":
                    close(v, saved[k])
        tables = {(int(r["e0"]), int(r["n0"])): r for r in origin_table if r["panel"] == name}
        check_summary(rows, result["panels"][name], tables)
        if name == "primary":
            primary = rows
    check_summary(
        {k: r for k, r in primary.items() if r["later_fix"]}, result["primary_followed_again"]
    )
    published = tabulated(outputs / "deletions.csv")
    deletions = {(int(r["omitted_e0"]), int(r["omitted_n0"])): r for r in published}
    assert len(deletions) == len(published) and set(deletions) == {
        (r["e0"], r["n0"]) for r in primary.values()
    }
    deltas = []
    for origin, row in deletions.items():
        _, fitted = setup_panel(chains, configs["primary"], origin)
        grouped = defaultdict(list)
        for r in fitted.values():
            grouped[r["e0"], r["n0"]].append(r)
        assert (len(fitted), len(grouped)) == (int(row["targets"]), int(row["origins"]))
        rms = {
            m: math.sqrt(mean(mean(r[m + "_error2"] for r in group) for group in grouped.values()))
            for m in ("drift", "vector")
        }
        delta = rms["vector"] - rms["drift"]
        close(delta, row["delta_rms_m"])
        deltas.append(delta)
    close(min(deltas), result["primary_deletion_range_m"][0])
    close(max(deltas), result["primary_deletion_range_m"][1])
    print(
        f"PASS: SQL recovered {len(chains)} seed chains; independent weighted least squares verified "
        f"{len(forecasts)} panel forecasts, {len(origin_table)} origin summaries and {len(deletions)} full deletion refits."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("outputs", type=Path)
    args = parser.parse_args()
    verify(args.inputs, args.outputs)
