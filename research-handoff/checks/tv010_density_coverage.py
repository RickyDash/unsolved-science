"""Count independent Douglas-fir plots that straddle the Harrington et al. (2009) stocking cutoff.

Usage: python tv010_density_coverage.py /tmp/tv010-density-data
Sources: H.J. Andrews Experimental Forest, USFS and Oregon State University, TV010,
knb-lter-and.2742.29 (CC BY 4.0), https://andrewsforest.oregonstate.edu/data/datacatalog/TV010
Threshold: https://doi.org/10.1016/j.foreco.2009.03.039, table 4.
"""
import argparse
import csv
import hashlib
import json
import math
import sqlite3
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://andrewsforest.oregonstate.edu/sites/default/files/lter/fsdbdata/cache/"
SOURCES = (
    ("stems", "TV01002_v21.csv", "b3a9145d7993aa74d93032c06ed9fae33d5acf1c875561393c1aab061e9d5b94",
     ("STANDID", "PLOTNUMBER", "YEAR", "TREEID", "SPECIES", "TREE_STATUS", "DBH")),
    ("stands", "TV01006_v5.csv", "fe7df87480c25831cae9ec8ae3078bd8d4c9893f3266d8d498e889880d49425d",
     ("STANDID", "STATE", "LOC_NAME")),
    ("visits", "TV01012_v1.csv", "622627b9ae1de28433fe162b5dae54de11841e1ce45481e6c3a724bf84edafd3",
     ("STANDID", "PLOTNUMBER", "YEAR", "ACTIVITY", "PLOT_AREA_M2_CORR", "DBH_MINIMUM")),
)


def load(db, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for table, name, expected, cols in SOURCES:
        path = folder / name
        if path.exists():
            data = path.read_bytes()
        else:
            with urlopen(Request(BASE + name, headers={"User-Agent": "Douglas-fir stocking coverage"}), timeout=90) as resp:
                data = resp.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Source hash changed for {name}")
        if not path.exists():
            path.write_bytes(data)
        db.execute(f"CREATE TABLE {table} ({', '.join(cols)})")
        with path.open(newline="", encoding="utf-8-sig") as rows:
            values = (tuple(row[key] for key in cols) for row in csv.DictReader(rows) if row["PSP_STUDYID"] == "DFGY")
            db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in cols)})", values)
    db.create_function("power", 2, math.pow)


def extract(db):
    # A full survey follows the previous full survey even when mortality-only visits intervened.
    return db.execute("""
        WITH ordered AS (
            SELECT *, lead(CAST(YEAR AS INTEGER)) OVER w AS end_year,
                   lead(ACTIVITY) OVER w AS end_activity,
                   lead(CAST(PLOT_AREA_M2_CORR AS REAL)) OVER w AS end_area,
                   lead(CAST(DBH_MINIMUM AS REAL)) OVER w AS end_min
            FROM visits WHERE ACTIVITY IN ('A','E','R')
            WINDOW w AS (PARTITION BY STANDID,PLOTNUMBER ORDER BY CAST(YEAR AS INTEGER))
        ), population AS (
            SELECT STANDID,PLOTNUMBER,YEAR,
                   sum(CASE WHEN CAST(DBH AS REAL)>=5 THEN 1 ELSE 0 END) AS n,
                   sum(CASE WHEN CAST(DBH AS REAL)>=5 THEN DBH*DBH ELSE 0 END) AS total_d2,
                   sum(CASE WHEN SPECIES='PSME' AND CAST(DBH AS REAL)>=5 THEN DBH*DBH ELSE 0 END) AS fir_d2
            FROM stems WHERE TREE_STATUS IN ('1','2','3')
            GROUP BY STANDID,PLOTNUMBER,YEAR
            HAVING max(TREE_STATUS='3')=0 AND min(CAST(DBH AS REAL))>0
               AND min(TREEID)<>'' AND count(*)=count(DISTINCT TREEID)
               AND max(upper(SPECIES) IN ('', 'UNK', 'UNKNOWN'))=0
        )
        SELECT o.STANDID,o.PLOTNUMBER,CAST(o.YEAR AS INTEGER),o.end_year,s.LOC_NAME,
               (p.fir_d2 * 1.0 / p.total_d2) AS share,
               (p.n * 10000.0 / o.end_area) * power(p.total_d2 / (625.0*p.n),1.605/2.0) / 14.7 AS pct
        FROM ordered o
        JOIN stands s USING(STANDID)
        JOIN population p USING(STANDID,PLOTNUMBER,YEAR)
        WHERE s.STATE IN ('WA','OR') AND o.end_activity='R'
          AND CAST(o.PLOT_AREA_M2_CORR AS REAL)=o.end_area AND o.end_area>0
          AND CAST(o.DBH_MINIMUM AS REAL)=5 AND o.end_min=5 AND p.n>0
    """).fetchall()


def coverage(rows, year, max_years, external=True):
    items = []
    for stand, plot, start, end, location, share, pct in rows:
        same_forest = any(s in location.upper() for s in ("WIND RIVER", "MUNGER", "MAPLE RIDGE"))
        if start >= year and 4 <= end-start <= max_years and share >= 0.8 and (not external or not same_forest):
            items.append((stand, plot, start, end, pct))
    cells = {}
    for stand, plot, start, end, pct in items:
        cells.setdefault((stand, start, end), set()).add(pct > 52.1)
    both = [k for k, flags in cells.items() if len(flags) == 2]
    return {"eligible": len(items), "above": sum(i[4] > 52.1 for i in items),
            "below": sum(i[4] <= 52.1 for i in items), "both_class_cells": len(both),
            "both_class_stands": sorted({k[0] for k in both}),
            "ranges": [min(i[4] for i in items), max(i[4] for i in items)] if items else []}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    args = p.parse_args()
    with sqlite3.connect(":memory:") as db:
        load(db, args.cache)
        rows = extract(db)
    primary = coverage(rows, 2010, 6)
    history = coverage(rows, 0, 6)
    for observed, expected in ((primary, (8, 8, 0, 0)), (history, (250, 242, 8, 0))):
        if tuple(observed[k] for k in ("eligible", "above", "below", "both_class_cells")) != expected:
            raise ValueError(observed)
    print(json.dumps({"postpublication": primary, "history": history,
                      "postpublication_4_to_10_years": coverage(rows, 2010, 10),
                      "postpublication_including_Wind_River_4_to_10_years": coverage(rows, 2010, 10, external=False)},
                     indent=2))


if __name__ == "__main__":
    main()
