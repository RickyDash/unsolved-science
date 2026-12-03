"""Recover original rows independently and verify all seven forecast comparisons in SQLite."""

import argparse
import csv
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import sqlite3
from zipfile import ZipFile

import pymupdf


def table8(path):
    """Read row and column coordinates separately from Poppler's layout extraction."""
    with pymupdf.open(path) as pdf:
        pages = [
            p.number
            for p in pdf
            if "Supplementary Table 8." in p.get_text() and "No. stems" in p.get_text()
        ]
        if len(pages) != 1:
            raise ValueError("Ambiguous historical table")
        words = pdf[pages[0]].get_text("words")
    found = {}
    for label in ["Broken", "Uprooted", "Undamaged"]:
        item = next(w for w in words if w[4] == label)
        digits = sorted(
            (w[0], w[4])
            for w in words
            if w[0] > item[2] and abs(w[1] - item[1]) < 2 and w[4][0].isdigit()
        )
        alive, dead, ratio = [v.replace(",", "") for _, v in digits]
        found[label] = int(alive), int(dead), ratio
    return found


def archive_table(db, source, member, table):
    with source.open("Data Respository/" + member) as binary:
        rows = csv.reader(io.TextIOWrapper(binary, encoding="utf-8-sig", newline=""))
        columns = next(rows)
        names = [
            "Tag",
            "sp",
            "Status",
            "YrsBetweenCensus",
            "DBH",
            "rel.gr",
            "DamageType",
        ]
        pos = [columns.index(name) for name in names]
        db.execute(
            f"CREATE TABLE {table}(tag TEXT, sp TEXT, status TEXT, years TEXT, dbh TEXT, gr TEXT, injury TEXT)"
        )
        db.executemany(
            f"INSERT INTO {table} VALUES (?,?,?,?,?,?,?)",
            ([r[i] for i in pos] for r in rows),
        )


def check(cache, root):
    src = json.loads((root / "sources.json").read_text())
    for entry in src["datasets"]:
        with (cache / entry["filename"]).open("rb") as fd:
            assert hashlib.file_digest(fd, "sha256").hexdigest() == entry["sha256"]
    historical = table8(cache / "hugo-supplement.pdf")
    with (root / "input/hugo-counts.csv").open(newline="") as f:
        saved = {
            r["hugo_damage"]: (
                int(r["alive_1995"]),
                int(r["dead_1995"]),
                r["published_proportion"],
            )
            for r in csv.DictReader(f)
        }
    assert historical == saved
    ab, dbreak, _ = historical["Broken"]
    au, dup, _ = historical["Uprooted"]
    p_break = Fraction(dbreak, ab + dbreak)
    p_up = Fraction(dup, au + dup)
    p_pool = Fraction(dbreak + dup, ab + au + dbreak + dup)
    sql = sqlite3.connect(":memory:")
    sql.row_factory = sqlite3.Row
    sql.create_function("pow", 2, math.pow)
    with ZipFile(cache / "Version2.zip") as z:
        archive_table(sql, z, "DelayedMortalityCandidateTrees.csv", "main")
        archive_table(sql, z, "DelayedMortalityCandidateTreesandPalms.csv", "supp")
    # Identify the uniquely transferable palm tag only within the original supplement.
    sql.executescript("""
        CREATE VIEW eligible AS
        WITH combined AS (
          SELECT *, 'primary' AS src FROM main
          UNION ALL
          SELECT s.*, 'supplementary_palm' AS src FROM supp s
          JOIN (SELECT tag FROM supp GROUP BY tag HAVING count(*)=1) unique_tags USING(tag)
          WHERE s.sp='PREMON' AND NOT EXISTS(SELECT 1 FROM main m WHERE m.tag=s.tag)
        )
        SELECT tag,sp,injury,CAST(status AS INTEGER) AS y,CAST(years AS REAL) AS t,
               CAST(dbh AS REAL) AS size,gr NOT IN ('','NA','NaN') AS growth,src
        FROM combined WHERE injury IN ('Break','Uprooting') AND CAST(dbh AS REAL)>=10 AND status IN ('0','1')
    """)
    db_rows = {r["tag"]: tuple(r)[1:] for r in sql.execute("SELECT * FROM eligible")}
    assert len(db_rows) == sql.execute("SELECT COUNT(*) FROM eligible").fetchone()[0]
    with (root / "input/maria-cohort.csv").open(newline="") as f:
        rowset = {
            r["tag"]: (
                r["species"],
                r["injury"],
                int(r["dead"]),
                float(r["years"]),
                float(r["dbh_cm"]),
                int(r["growth_recorded"]),
                r["source"],
            )
            for r in csv.DictReader(f)
        }
    assert rowset == db_rows
    ref = json.loads((root / "results/scores.json").read_text())
    source_forecasts = list(
        csv.DictReader((root / "results/primary-forecasts.csv").open(newline=""))
    )
    key_map = {r["tag"]: r for r in source_forecasts}
    checks = 0
    max_error = 0.0
    forecasts = 0

    def compare(a, b):
        nonlocal checks, max_error
        err = abs(float(a) - float(b))
        checks += 1
        max_error = max(max_error, err)
        if err > 1e-9:
            raise ValueError(f"Independent result differs: {a} vs {b}")

    def subset(where, horizon=None, case=None):
        params = [float(p_break), float(p_up), float(p_pool), horizon]
        records = sql.execute(
            f"""
            WITH pp(b,u,p,h) AS (VALUES(?,?,?,?)), sub AS (SELECT * FROM eligible WHERE {where}),
            pred AS (
              SELECT sub.*, 1.0*sum(injury='Break') OVER()/count(*) OVER() AS w,
                 CASE WHEN h IS NULL THEN b ELSE 1-pow(1-b,t/h) END AS fb,
                 CASE WHEN h IS NULL THEN u ELSE 1-pow(1-u,t/h) END AS fu,
                 CASE WHEN h IS NULL THEN p ELSE 1-pow(1-p,t/h) END AS base
              FROM sub,pp)
            SELECT tag,sp,injury,y,t,CASE injury WHEN 'Break' THEN fb ELSE fu END AS s,
                   base,w*fb+(1-w)*fu AS m
            FROM pred ORDER BY tag
        """,
            params,
        ).fetchall()
        sql.execute("DROP TABLE IF EXISTS preds")
        sql.execute(
            "CREATE TEMP TABLE preds(tag TEXT,sp TEXT,injury TEXT,y INTEGER,t REAL,s REAL,b REAL,m REAL)"
        )
        sql.executemany(
            "INSERT INTO preds VALUES(?,?,?,?,?,?,?,?)", (tuple(r) for r in records)
        )
        by = {}
        for r in sql.execute("""
            SELECT injury,count(*) AS n,count(DISTINCT sp) AS species,min(t) AS years_min,avg(t) AS years_mean,max(t) AS years_max,
                sum(y) AS count_dead,avg(y) AS observed,sum(s) AS expected_dead,avg(s) AS forecast,
                avg(y-s) AS observed_minus_forecast,avg((s-y)*(s-y)) AS split,
                avg((b-y)*(b-y)) AS pooled,avg((m-y)*(m-y)) AS later_mix FROM preds GROUP BY injury
        """):
            by[r["injury"]] = dict(r)
        balanced_gain = sum(v["pooled"] - v["split"] for v in by.values()) / 2
        if case is not None:
            published = ref["cases"][case]
            compare(len(records), published["n"])
            compare(len({r["sp"] for r in records}), published["species"])
            compare(
                by["Uprooting"]["observed"] - by["Break"]["observed"],
                published["observed_uproot_minus_break"],
            )
            for name, stats in by.items():
                for term, num in stats.items():
                    if term != "injury":
                        compare(num, published["injuries"][name][term])
            for weighting, weights in [
                ("balanced", {k: 0.5 for k in by}),
                ("tree_weighted", {k: v["n"] / len(records) for k, v in by.items()}),
            ]:
                scores = {
                    k: sum(w * by[c][k] for c, w in weights.items())
                    for k in ("split", "pooled", "later_mix")
                }
                scores.update(
                    pooled_minus_split=scores["pooled"] - scores["split"],
                    later_mix_minus_split=scores["later_mix"] - scores["split"],
                )
                for k, v in scores.items():
                    compare(v, published[weighting][k])
        return balanced_gain, records

    variants = {
        "primary": ("src='primary'", None),
        "followup_at_least_4_5": ("src='primary' AND t>=4.5", None),
        "growth_recorded": ("src='primary' AND growth=1", None),
        "including_palm": ("1", None),
    }
    variants.update({f"constant_hazard_{t}y": ("src='primary'", t) for t in (4, 5, 6)})
    assert set(variants) == set(ref["cases"])
    for case, (predicate, horizon) in variants.items():
        g, rows = subset(predicate, horizon, case)
        if case == "primary":
            assert set(key_map) == {r["tag"] for r in rows}
            for r in rows:
                copy = key_map[r["tag"]]
                assert (r["sp"], r["injury"], int(r["y"])) == (
                    copy["species"],
                    copy["injury"],
                    int(copy["dead"]),
                )
                for a, b in [
                    ("t", "years"),
                    ("s", "split"),
                    ("base", "pooled"),
                    ("m", "later_mix"),
                ]:
                    compare(r[a], copy[b])
                forecasts += 1
    # Confirm the balanced score advantage directly from the exact binary-outcome identity.
    grouped = sql.execute(
        "SELECT injury,sum(y),count(*) FROM eligible WHERE src='primary' GROUP BY injury"
    ).fetchall()
    rates = {cls: Fraction(deaths, n) for cls, deaths, n in grouped}
    difference = p_up - p_break
    exact_gain = (
        difference * (2 * (rates["Uprooting"] - rates["Break"]) - difference) / 4
    )
    compare(exact_gain, ref["cases"]["primary"]["balanced"]["pooled_minus_split"])
    by_species = {
        r[0]
        for r in sql.execute("SELECT DISTINCT sp FROM eligible WHERE src='primary'")
    }
    assert by_species == set(ref["leave_one_species_out_balanced_gain"])
    omissions = []
    for sp in sorted(by_species):
        if not sp.isalpha():
            raise ValueError("Invalid species code")
        change, _ = subset("src='primary' AND sp!='" + sp + "'")
        omissions.append(change)
        compare(change, ref["leave_one_species_out_balanced_gain"][sp])
    compare(min(omissions), ref["leave_one_species_out_range"][0])
    compare(max(omissions), ref["leave_one_species_out_range"][1])
    twoclass = sql.execute(
        "SELECT count(*) FROM (SELECT sp FROM eligible WHERE src='primary' GROUP BY sp HAVING count(DISTINCT injury)=2)"
    ).fetchone()[0]
    compare(twoclass, ref["n_species_with_both_injuries"])
    sql.close()
    return {
        "archive_tag_rows_reconciled": len(db_rows),
        "historical_table_cells": len(historical) * 3,
        "primary_tag_forecasts_checked": forecasts,
        "scoring_scenarios": len(variants),
        "species_omissions": len(omissions),
        "numeric_values_checked": checks,
        "maximum_absolute_difference": max_error,
        "primary_gain_exact_fraction": str(exact_gain),
        "primary_gain_exact_decimal": float(exact_gain),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    body = (
        json.dumps(check(a.cache, a.root), sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    )
    if a.output:
        a.output.write_text(body)
    else:
        print(body, end="")
