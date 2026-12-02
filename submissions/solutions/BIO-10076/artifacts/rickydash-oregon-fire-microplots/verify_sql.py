"""Independently rebuild intervals in SQLite and enumerate all label permutations."""
import argparse
import csv
import hashlib
import io
from itertools import permutations
import json
from math import isclose
from pathlib import Path
import random
import sqlite3
from statistics import mean
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
COLS = {
    "SURVEY": "CN ANN_INVENTORY",
    "PLOT": "CN SRV_CN PREV_PLT_CN STATECD UNITCD COUNTYCD PLOT MEASYEAR MEASMON MEASDAY PLOT_STATUS_CD QA_STATUS DESIGNCD MICROPLOT_LOC KINDCD REMPER",
    "COND": "PLT_CN CONDID COND_STATUS_CD STDORGCD FORTYPCD DSTRBCD1 DSTRBYR1 DSTRBCD2 DSTRBYR2 DSTRBCD3 DSTRBYR3 TRTCD1 TRTCD2 TRTCD3",
    "SUBPLOT": "CN PLT_CN PREV_SBP_CN SUBP SUBP_STATUS_CD SUBPCOND MICRCOND",
    "SUBP_COND": "PLT_CN SUBP CONDID SUBPCOND_PROP MICRCOND_PROP",
    "SEEDLING": "PLT_CN SUBP CONDID SPCD TREECOUNT_CALC"
}


def load(db, directory, archive):
    pins = {x["table"]:x["sha256"] for x in json.loads((HERE/"sources.json").read_text())}
    for table, names in COLS.items():
        cols = names.split()
        db.execute("CREATE TABLE " + table + "(" + ", ".join(c+" TEXT" for c in cols) + ")")
        path = directory / ("OR_"+table+".zip") if directory else archive
        if directory:
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != pins[table]:
                    raise ValueError("Original file hash differs: " + table)
        with ZipFile(path) as z:
            name, = [n for n in z.namelist() if n.lower().endswith(".csv")] if directory else [table+".csv"]
            with z.open(name) as raw, io.TextIOWrapper(raw,encoding="utf-8-sig",newline="") as f:
                rows = csv.reader(f)
                header = next(rows)
                idx = [header.index(c) for c in cols]
                db.executemany("INSERT INTO "+table+" VALUES("+",".join("?" for _ in cols)+")",
                               ([r[i] for i in idx] for r in rows))


QUERY = """
CREATE INDEX idx_plot_cn ON plot(cn);
CREATE INDEX idx_cond ON cond(plt_cn,condid);
CREATE INDEX idx_subplot ON subplot(plt_cn, subp);
CREATE INDEX idx_component ON subp_cond(plt_cn,subp);
CREATE TEMP TABLE prod AS
SELECT p.* FROM plot p JOIN survey s ON p.srv_cn=s.cn
WHERE s.ann_inventory='Y' AND p.plot_status_cd='1' AND p.qa_status IN ('1','7')
AND p.designcd IN ('1','501','502') AND p.microplot_loc='OFFSET' AND p.measyear<>'';
CREATE INDEX ix_prod ON prod(cn);
CREATE TEMP TABLE linked AS
WITH ranks AS (
 SELECT p.*, ROW_NUMBER() OVER(PARTITION BY statecd,unitcd,countycd,plot ORDER BY
 CAST(measyear AS INT) DESC,CAST(measmon AS INT) DESC,CAST(measday AS INT) DESC,
 CAST(cn AS INT) DESC) AS pos
 FROM prod p WHERE kindcd='2' AND prev_plt_cn<>'' AND CAST(measyear AS INT) BETWEEN 2011 AND 2025
)
SELECT old.cn pre, new.cn post, new.unitcd unit, new.countycd county, new.plot plot,
 CAST(old.measyear AS INT) y0, CAST(new.measyear AS INT) y1
FROM ranks new JOIN prod old ON new.prev_plt_cn=old.cn AND new.statecd=old.statecd
 AND new.unitcd=old.unitcd AND new.countycd=old.countycd AND new.plot=old.plot
WHERE new.pos=1 AND CAST(new.remper AS REAL)>0 AND CAST(old.measyear AS INT)<CAST(new.measyear AS INT);
CREATE TEMP TABLE full_sub AS
SELECT s.plt_cn,s.subp,s.micrcond cid
FROM subplot s JOIN subp_cond m ON s.plt_cn=m.plt_cn AND s.subp=m.subp
WHERE s.subp_status_cd='1' AND s.subpcond=s.micrcond AND s.subp IN ('1','2','3','4')
GROUP BY s.plt_cn,s.subp,s.micrcond
HAVING COUNT(*)=COUNT(DISTINCT m.condid) AND SUM(m.condid=s.micrcond)=1
 AND MIN(m.micrcond_prop<>'' AND m.subpcond_prop<>'' AND
 CAST(m.micrcond_prop AS REAL)=(m.condid=s.micrcond) AND
 CAST(m.subpcond_prop AS REAL)=(m.condid=s.micrcond))=1;
CREATE TEMP TABLE full_visit AS
SELECT c.* FROM (
 SELECT f.plt_cn, MIN(f.cid) AS cid FROM full_sub f GROUP BY f.plt_cn
 HAVING COUNT(*)=4 AND COUNT(DISTINCT f.cid)=1
 AND (SELECT COUNT(*) FROM subplot ss WHERE ss.plt_cn=f.plt_cn)=4
) v JOIN cond c ON v.plt_cn=c.plt_cn AND v.cid=c.condid
WHERE c.cond_status_cd='1' AND c.stdorgcd='0';
CREATE INDEX ix_full ON full_visit(plt_cn);
CREATE TEMP TABLE fir_mask AS
SELECT t.plt_cn, SUM(1 << (CAST(t.subp AS INT)-1)) AS bits FROM (
 SELECT DISTINCT s.plt_cn,s.subp FROM seedling s JOIN full_visit c
 ON s.plt_cn=c.plt_cn AND s.condid=c.condid WHERE CAST(s.spcd AS REAL)=202
 AND CAST(s.treecount_calc AS REAL)>0
) t GROUP BY t.plt_cn;
CREATE INDEX ix_mask ON fir_mask(plt_cn);
CREATE TEMP TABLE eligible AS
SELECT l.*, CAST(before.fortypcd AS INT) ft, COALESCE(m0.bits,0) m0,
 COALESCE(m1.bits,0) m1,
 CASE WHEN after.dstrbcd1='0' AND after.dstrbcd2='0' AND after.dstrbcd3='0'
 THEN 'reference' ELSE 'fire' END grp,
 MAX(CASE WHEN after.dstrbcd1='0' THEN 0 ELSE CAST(after.dstrbyr1 AS INT) END,
     CASE WHEN after.dstrbcd2='0' THEN 0 ELSE CAST(after.dstrbyr2 AS INT) END,
     CASE WHEN after.dstrbcd3='0' THEN 0 ELSE CAST(after.dstrbyr3 AS INT) END) fire_year
FROM linked l JOIN full_visit before ON before.plt_cn=l.pre
JOIN full_visit after ON after.plt_cn=l.post
LEFT JOIN fir_mask m0 ON m0.plt_cn=l.pre LEFT JOIN fir_mask m1 ON m1.plt_cn=l.post
WHERE before.fortypcd<>'' AND after.trtcd1='0' AND after.trtcd2='0' AND after.trtcd3='0'
AND (after.dstrbcd1='0' OR (after.dstrbcd1 IN ('30','31','32') AND CAST(after.dstrbyr1 AS INT) BETWEEN l.y0+1 AND l.y1))
AND (after.dstrbcd2='0' OR (after.dstrbcd2 IN ('30','31','32') AND CAST(after.dstrbyr2 AS INT) BETWEEN l.y0+1 AND l.y1))
AND (after.dstrbcd3='0' OR (after.dstrbcd3 IN ('30','31','32') AND CAST(after.dstrbyr3 AS INT) BETWEEN l.y0+1 AND l.y1))
AND NOT EXISTS (SELECT 1 FROM subplot s1 JOIN subplot s0 ON s0.plt_cn=l.pre AND s0.subp=s1.subp
 WHERE s1.plt_cn=l.post AND s1.prev_sbp_cn<>'' AND s1.prev_sbp_cn<>s0.cn);
"""


def permutation_score(a, b, fix_center):
    def score(order):
        return sum(bool(a & (1 << i)) and bool(b & (1 << j)) for i,j in enumerate(order))
    orders = [p for p in permutations(range(4)) if not fix_center or p[0] == 0]
    return score(range(4)), mean(score(order) for order in orders)


def same(a, b):
    if not isclose(a,b,abs_tol=1e-10,rel_tol=0):
        raise ValueError(f"Expected {a}, obtained {b}")


def verify_counties(db, want):
    db.execute("""CREATE TEMP TABLE informative AS
                  SELECT * FROM frame WHERE a BETWEEN 1 AND 3 AND b BETWEEN 1 AND 3""")
    totals = db.execute("""SELECT SUM(e), COUNT(*) FROM informative WHERE grp='fire'
                           GROUP BY CAST(county AS INT) ORDER BY CAST(county AS INT)""").fetchall()
    if len(totals) < 2:
        raise ValueError("At least two fire counties are required for this archived comparison")
    # Match the published seed and county draw order. Recalculate the estimand
    # from county totals and use NumPy's independent percentile implementation.
    totals = np.asarray(totals, dtype=float)
    n = len(totals)
    draws = random.Random(10076).choices(range(n), k=10000 * n)
    aggregates = totals[np.asarray(draws).reshape(10000, n)].sum(axis=1)
    limits = np.quantile(aggregates[:, 0] / aggregates[:, 1], [0.025, 0.975])
    np.testing.assert_allclose(limits, want["fire_county_bootstrap_95"], atol=1e-10, rtol=0)

    represented = {row[0] for row in db.execute("SELECT DISTINCT county FROM informative")}
    if represented != set(want["leave_county_out"]):
        raise ValueError("County coverage differs in the deletion check")
    for county in represented:
        published = want["leave_county_out"][county]
        count, average = db.execute("""SELECT COUNT(*), AVG(e) FROM informative
                                       WHERE grp='fire' AND county<>?""", (county,)).fetchone()
        same(published["fire_n"], count)
        same(published["fire_mean"], average)
        count, diff = db.execute("""
            SELECT COUNT(*), AVG(delta) FROM (
                SELECT f.post, f.e - AVG(r.e) AS delta
                FROM informative f JOIN informative r
                  ON f.unit=r.unit AND f.ft=r.ft AND f.a=r.a AND f.b=r.b
                WHERE f.grp='fire' AND r.grp='reference' AND abs(f.y1-r.y1)<=2
                  AND f.county<>? AND r.county<>?
                GROUP BY f.post
            )""", (county, county)).fetchone()
        same(published["matched_n"], count)
        same(published["matched_difference"], diff)


def verify(directory, archive, expected):
    with sqlite3.connect(":memory:") as db:
        load(db,directory,archive)
        db.executescript(QUERY)
        source = db.execute("SELECT pre,post,unit,county,plot,ft,y0,y1,fire_year,grp,m0,m1 FROM eligible")
        result = {str(post):[str(pre),int(unit),int(county),int(plot),ft,y0,y1,fy,grp,m0,m1]
                  for pre,post,unit,county,plot,ft,y0,y1,fy,grp,m0,m1 in source}
        with (expected/"intervals.csv").open(newline="") as f:
            published={r["post_cn"]:[r["pre_cn"],int(r["unit"]),int(r["county"]),int(r["plot"]),
                                  int(r["forest_type"]),int(r["pre_year"]),int(r["post_year"]),
                                  int(r["fire_year"] or 0),r["group"],int(r["pre_mask"]),int(r["post_mask"])]
                       for r in csv.DictReader(f)}
        if published != result:
            raise ValueError("Interval membership, labels or raw masks differ")
        db.execute("CREATE TEMP TABLE scores(post TEXT, a INT,b INT,h REAL,expected REAL,e REAL,satellite REAL)")
        for post, row in result.items():
            m0,m1=row[-2:]
            h,e=permutation_score(m0,m1,False)
            sh,se=permutation_score(m0,m1,True)
            db.execute("INSERT INTO scores VALUES(?,?,?,?,?,?,?)",
                       (post,m0.bit_count(),m1.bit_count(),h,e,h-e,sh-se))
        db.execute("CREATE TEMP VIEW frame AS SELECT * FROM eligible JOIN scores USING(post)")
        want=json.loads((expected/"results.json").read_text())
        for group in ("fire","reference"):
            for panel,clause in [("all","1"),("partial_at_both_visits","a BETWEEN 1 AND 3 AND b BETWEEN 1 AND 3")]:
                values=db.execute("SELECT COUNT(*),AVG(h),AVG(expected),AVG(e),AVG(satellite) FROM frame WHERE grp=? AND "+clause,(group,)).fetchone()
                block=want[panel][group]
                for field,x in zip(("n","mean_observed","mean_expected","mean_excess","mean_satellite_excess"),values):
                    same(block[field],x)
        n, e = db.execute("SELECT COUNT(*), AVG(e) FROM frame WHERE grp='fire' AND a BETWEEN 1 AND 3 AND b BETWEEN 1 AND 3 AND y1-fire_year>=2").fetchone()
        same(want["fire_two_or_more_years_since_event"]["n"], n)
        same(want["fire_two_or_more_years_since_event"]["mean_excess"], e)
        with (expected/"matches.csv").open(newline="") as f:
            ground=list(csv.DictReader(f))
        for name,year in [("within_two_years","AND abs(l.y1-r.y1)<=2"),("no_year_caliper",""),
                          ("same_duration_within_two_years","AND abs(l.y1-r.y1)<=2 AND l.y1-l.y0=r.y1-r.y0")]:
            sql=("SELECT l.post,r.post,l.e,r.e,l.satellite,r.satellite FROM frame l JOIN frame r "
                 "ON l.unit=r.unit AND l.ft=r.ft AND l.a=r.a AND l.b=r.b WHERE l.grp='fire' "
                 "AND r.grp='reference' AND l.a BETWEEN 1 AND 3 AND l.b BETWEEN 1 AND 3 "+year)
            pairs=list(db.execute(sql))
            if {(p[0],p[1]) for p in pairs}!={(p["fire_cn"],p["reference_cn"]) for p in ground if p["panel"]==name}:
                raise ValueError("Reference pairing differs")
            fires={p[0] for p in pairs}
            estimate=mean(mean(p[2]-p[3] for p in pairs if p[0]==i) for i in fires)
            sat=mean(mean(p[4]-p[5] for p in pairs if p[0]==i) for i in fires)
            same(want["matched"][name]["difference"],estimate)
            same(want["matched"][name]["satellite_difference"],sat)
        verify_counties(db, want)
    print(f"Verified {len(result)} labeled intervals, four occupancy panels, {len(ground)} panel-specific matches, the county bootstrap and every county deletion.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir",type=Path,help="Six original USDA ZIPs, verified against sources.json")
    parser.add_argument("--archive",type=Path,default=HERE/"field-inputs.zip")
    parser.add_argument("--expected",type=Path,default=HERE)
    args=parser.parse_args()
    verify(args.raw_dir,args.archive,args.expected)
