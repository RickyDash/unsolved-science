"""Recompute the archived analysis with SQLite from the two original field releases."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import re
import sqlite3


def read_database(sources):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE moss(plot INTEGER, year INTEGER, heat REAL, gas TEXT, cover INTEGER, mixed INTEGER,
                          PRIMARY KEY(plot,year));
        CREATE TABLE gauge(plot INTEGER, year INTEGER, doy INTEGER, month INTEGER, datum TEXT, mm INTEGER,
                           PRIMARY KEY(plot,year,doy,datum));
    """)
    with (sources / "Sphagnum_community_composition.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            # Fixed-point hundredths of a percentage point preserve all printed cover precision.
            def hundredths(v):
                x = Decimal(v) * 100
                assert x == int(x)
                return int(x)
            cover = sum(hundredths(row[k]) for k in ("AngFal_Hum", "AngFal_Hol", "Mag_Hum"))
            heat = None if row["Treatment_temperature"] == "amb" else float(row["Treatment_temperature"])
            db.execute("INSERT INTO moss VALUES(?,?,?,?,?,?)",
                       (int(row["Plot"]), int(row["Year"]), heat, row["Treatment_CO2"], cover, hundredths(row["other"])))
    with (sources / "WEW_Daily_WT_Updated_20250408.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            year, day = int(row["Year"]), int(row["DOY"])
            month = datetime.strptime(f"{year}-{day:03}", "%Y-%j").month
            if month not in (7, 8):
                continue
            values = []
            for k, v in row.items():
                match = re.fullmatch(r"WT(elev|Norm)_?(\d+)", k)
                if not match:
                    continue
                converted = Decimal(v) * 1000
                datum = {"elev": "absolute", "Norm": "hollow"}[match[1]]
                mm = None if converted == -9999000 else int(converted)
                values.append((int(match[2]), year, day, month, datum, mm))
            db.executemany("INSERT INTO gauge VALUES(?,?,?,?,?,?)", values)
    db.execute("""CREATE TABLE months AS SELECT plot,year,month,datum,COUNT(mm) n,COALESCE(SUM(mm),0) total
                  FROM gauge GROUP BY plot,year,month,datum""")
    return db


def build_panel(db, rule):
    db.execute("DROP TABLE IF EXISTS panel")
    # Use LEFT JOINs to keep every depleted baseline, including unobserved later moss or gauges.
    db.execute("""
        CREATE TEMP TABLE panel AS
        WITH summers AS (
            SELECT plot,year,datum, 1.0*SUM(total)/SUM(n) AS level
            FROM months GROUP BY plot,year,datum
            HAVING COUNT(*)=2 AND MIN(n)>=:days
        ), changes AS (
            SELECT now.plot, now.year, now.datum, now.level-last.level AS climb
            FROM summers now JOIN summers last ON now.plot=last.plot AND now.datum=last.datum
              AND now.year=last.year+1
        ), water AS (
            SELECT plot,year, MAX(CASE WHEN datum='absolute' THEN climb END) AS a,
                   MAX(CASE WHEN datum='hollow' THEN climb END) AS h
            FROM changes GROUP BY plot,year
        ), covers AS (
            SELECT plot, year, heat, gas, cover+:mixed*mixed AS amount FROM moss WHERE heat>0
        ), joined AS (
            SELECT last.year+1 AS year,last.plot, last.heat AS warming_c, last.gas AS co2,
                   last.amount AS b, now.amount AS c, later.amount AS d, a,h
            FROM covers last LEFT JOIN covers now ON now.plot=last.plot AND now.year=last.year+1
              LEFT JOIN covers later ON later.plot=last.plot AND later.year=last.year+2
              LEFT JOIN water ON water.plot=last.plot AND water.year=last.year+1
            WHERE last.year+1 BETWEEN :start AND 2024 AND last.amount < 100*:limit
        )
        SELECT year,plot,warming_c,co2,b/100.0 baseline_cover,c/100.0 autumn_cover,d/100.0 next_autumn_cover,
               a absolute_rise_mm,h hollow_rise_mm,
               CASE WHEN (:datum IN ('absolute','both') AND a<:rise-0.00000001)
                       OR (:datum IN ('hollow','both') AND h<:rise-0.00000001) THEN 'other'
                    WHEN (:datum IN ('absolute','both') AND a IS NULL)
                       OR (:datum IN ('hollow','both') AND h IS NULL) THEN 'unknown' ELSE 'rise' END AS exposure,
               (c-b)/100.0 change_pp,(d-b)/100.0 later_change_pp,
               CASE WHEN c IS NULL THEN NULL ELSE c-b>=100*:gain END immediate,
               CASE WHEN c-b<100*:gain OR d-b<100*:gain THEN 0 WHEN c IS NULL OR d IS NULL THEN NULL
                    ELSE 1 END sustained
        FROM joined ORDER BY year,plot
    """, rule)


def check_equal(a, b, path=""):
    if isinstance(b, dict):
        assert a.keys() == b.keys(), path
        for k in b:
            check_equal(a[k], b[k], f"{path}/{k}")
    elif isinstance(b, list):
        assert len(a) == len(b), path
        for i, x in enumerate(b):
            check_equal(a[i], x, f"{path}/{i}")
    elif isinstance(b, (float, int)):
        assert a is not None and abs(float(a) - b) < 0.0000001, (path, a, b)
    else:
        assert a == b, (path, a, b)


def sql_scores(db, where="1", parameters=()):
    db.execute("DROP TABLE IF EXISTS eligible")
    db.execute("CREATE TEMP TABLE eligible AS SELECT * FROM panel WHERE " + where, parameters)
    scalar = lambda q, args=(): db.execute(q, args).fetchone()[0]
    def unique(col, group):
        return [r[0] for r in db.execute(f"SELECT DISTINCT {col} FROM eligible WHERE exposure=? ORDER BY {col}", (group,))]
    def group_score(group):
        count, hits, durable, missing = db.execute("""
            SELECT COUNT(*),COALESCE(SUM(immediate),0),COALESCE(SUM(sustained),0),
                    COUNT(*)-COUNT(sustained) FROM eligible WHERE exposure=?""", (group,)).fetchone()
        def yearly(expr):
            return scalar(f"""SELECT AVG(rate) FROM (SELECT AVG({expr}) rate FROM eligible
                              WHERE exposure=? GROUP BY year)""", (group,))
        return dict(episodes=count, years=unique("year", group), plots=unique("plot", group),
                    immediate_hits=hits, sustained_hits=durable, unknown_sustained=missing,
                    mean_change_pp=yearly("change_pp"), mean_later_change_pp=yearly("later_change_pp"),
                    immediate_frequency=yearly("immediate"), sustained_frequency=yearly("sustained"),
                    sustained_bounds=[yearly("COALESCE(sustained,0)"), yearly("COALESCE(sustained,1)")])
    paired = [row[0] for row in db.execute("""SELECT plot FROM eligible WHERE exposure != 'unknown' GROUP BY plot
                                              HAVING COUNT(DISTINCT exposure)=2 ORDER BY plot""")]
    within = {"plots": paired}
    for metric in ("change_pp", "sustained"):
        within[metric] = scalar(f"""SELECT AVG(effect) FROM (SELECT plot,
              AVG(CASE WHEN exposure='rise' THEN {metric} END)-AVG(CASE WHEN exposure='other' THEN {metric} END) effect
              FROM eligible GROUP BY plot)""")
    return dict(eligible=scalar("SELECT COUNT(*) FROM eligible"),
                unknown_water=scalar("SELECT COUNT(*) FROM eligible WHERE exposure='unknown'"),
                rise=group_score("rise"), other=group_score("other"), within_plot_rise_minus_other=within)


def verify(sources, inputs, results):
    db = read_database(sources)
    original_cover = (sources / "Sphagnum_community_composition.csv").read_text(encoding="utf-8-sig")
    assert (inputs / "cover.csv").read_text(encoding="utf-8-sig") == original_cover
    with (inputs / "water-months.csv").open(newline="") as handle:
        archived = [(int(r["plot"]), int(r["year"]), int(r["month"]), r["datum"], int(r["valid_days"]), int(r["sum_mm"]))
                    for r in csv.DictReader(handle)]
    calculated = [tuple(row) for row in db.execute("SELECT * FROM months ORDER BY plot,year,month,datum")]
    assert archived == calculated
    expected = json.loads((results / "scores.json").read_text())
    base = dict(rise=100, limit=50, gain=10, days=25, mixed=0, datum="absolute", start=2019)
    build_panel(db, base)
    rows = [dict(r) for r in db.execute("SELECT * FROM panel ORDER BY year,plot")]
    with (results / "episodes.csv").open(newline="") as handle:
        reported = list(csv.DictReader(handle))
    assert len(rows) == len(reported)
    for calc, given in zip(rows, reported):
        for k, value in calc.items():
            if isinstance(value, (int, float)):
                check_equal(float(given[k]), value, k)
            else:
                check_equal(given[k] or None, value, k)
    check_equal(sql_scores(db), expected["primary"], "primary")
    for label, field, op in (("by_year", "year", "="), ("omit_year", "year", "!="), ("omit_plot", "plot", "!=")):
        for ident, report in expected[label].items():
            check_equal(sql_scores(db, field+op+"?", (int(ident),)), report, label+"/"+ident)
    variants = {"rise_5cm": {"rise":50}, "rise_15cm":{"rise":150}, "all_days":{"days":31},
                "baseline_under_30":{"limit":30}, "include_mixed_category":{"mixed":1}, "gain_5pp":{"gain":5},
                "relative_to_hollow":{"datum":"hollow"},"both_datums":{"datum":"both"},"recent_release_years":{"start":2022}}
    assert set(variants) == set(expected["variants"])
    for name, settings in variants.items():
        build_panel(db, base | settings)
        check_equal(sql_scores(db), expected["variants"][name], name)
    print(f"Independent SQL verified {len(rows)} episodes, {len(calculated)} monthly water totals, "
          f"{len(variants)} sensitivity analyses and all year and enclosure comparisons.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("--input", type=Path, default=Path("input"))
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()
    verify(args.sources, args.input, args.results)
