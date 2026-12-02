"""Rebuild Douglas-fir breakage coverage for Pacific Northwest plots, release knb-lter-and.2742.29.

Usage: python tv010_windsnap_coverage.py /tmp/tv010-field-files
Source: Franklin and colleagues, H.J. Andrews Experimental Forest, USFS and Oregon State University.
Catalog and CC BY 4.0 metadata: https://andrewsforest.oregonstate.edu/data/datacatalog/TV010
No height-to-diameter ratios are computed.
"""
import argparse
import csv
import hashlib
import json
import sqlite3
from pathlib import Path
from urllib.request import Request, urlopen

SOURCE = "https://andrewsforest.oregonstate.edu/sites/default/files/lter/fsdbdata/cache/"
TABLES = (
    ("census", "TV01002_v21.csv", "b3a9145d7993aa74d93032c06ed9fae33d5acf1c875561393c1aab061e9d5b94",
     ("TREEID", "TREE_STATUS", "DBH_CODE")),
    ("mortality", "TV01003_v21.csv", "9e32fa4b29fd1904b59b811a86c5084eed81b91bcaeb4330a7c77218973666f6",
     ("TREEID", "MORT_CAUSE1", "POSITION", "MAIN_STEM")),
    ("height", "TV01004_v2.csv", "2a83d53a693575e34dea25a77e56e057e24b22025ca9a3cfa9518fa77349e1e1",
     ("HEIGHT", "DBH", "BROKEN")),
)
KEY = ("PSP_STUDYID", "STANDID", "PLOTNUMBER", "TAG")
OUTCOMES = {
    "wind_snap": "MORT_CAUSE1='22'",
    "snow_ice_break": "MORT_CAUSE1='33' AND (POSITION='2' OR MAIN_STEM IN ('2','3'))",
    "windthrow": "MORT_CAUSE1='20'",
    "physical_break": "POSITION='2' OR MAIN_STEM='2'",
}


def source_rows(path, fields):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if row["SPECIES"] == "PSME":
                key = tuple(row[col] for col in KEY)
                yield (json.dumps(key), json.dumps(key[:-1]), int(row["YEAR"]), *(row[c] for c in fields))


def load_sources(db, cache):
    cache.mkdir(parents=True, exist_ok=True)
    for table, name, expected, fields in TABLES:
        path = cache / name
        if path.exists():
            data = path.read_bytes()
        else:
            request = Request(SOURCE + name, headers={"User-Agent": "TV010 field coverage check"})
            with urlopen(request, timeout=90) as reply:
                data = reply.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Source checksum mismatch for {name}")
        if not path.exists():
            path.write_bytes(data)
        db.execute(f"CREATE TABLE {table} (tree TEXT, plot TEXT, year INTEGER, {', '.join(fields)})")
        marks = ", ".join("?" for _ in range(3 + len(fields)))
        db.executemany(f"INSERT INTO {table} VALUES ({marks})", source_rows(path, fields))
        db.execute(f"CREATE INDEX {table}_tree_year ON {table}(tree, year)")


def make_roster(db):
    db.executescript("""
        CREATE TABLE identities AS
            SELECT tree FROM (
                SELECT tree, TREEID FROM census UNION SELECT tree, TREEID FROM mortality
            ) GROUP BY tree HAVING count(*)=1;
        CREATE UNIQUE INDEX identities_tree ON identities(tree);
        CREATE TABLE death_history AS
            SELECT tree, min(year) first_year, count(*) reports FROM mortality GROUP BY tree;
        CREATE UNIQUE INDEX death_history_tree ON death_history(tree);
        CREATE TABLE eligible AS
            SELECT DISTINCT h.tree, h.plot, h.year
            FROM height h
            JOIN identities i ON i.tree=h.tree
            JOIN census c ON c.tree=h.tree AND c.year=h.year
            LEFT JOIN death_history d ON d.tree=h.tree
            WHERE CAST(h.HEIGHT AS REAL)>0 AND CAST(h.DBH AS REAL)>0
              AND h.BROKEN IN ('','N')
              AND c.TREE_STATUS IN ('1','2') AND c.DBH_CODE IN ('G','V')
              AND (d.first_year IS NULL OR d.first_year>h.year);
        CREATE UNIQUE INDEX eligible_tree_year ON eligible(tree, year);
        CREATE INDEX eligible_plot_year ON eligible(plot, year);
    """)


def count_outcome(db, condition):
    query = f"""
        WITH cases AS (SELECT * FROM mortality WHERE {condition}),
        measured AS (
            SELECT m.tree,m.plot,m.year, max(e.year) baseline
            FROM cases m JOIN death_history d ON d.tree=m.tree AND d.reports=1
            JOIN eligible e ON e.tree=m.tree AND m.year-e.year BETWEEN 1 AND 10
            GROUP BY m.tree,m.plot,m.year
        ), matches AS (
            SELECT DISTINCT m.tree,m.year,m.baseline,e.tree survivor
            FROM measured m
            JOIN eligible e ON e.plot=m.plot AND e.year=m.baseline AND e.tree<>m.tree
            JOIN census c ON c.tree=e.tree AND c.year=m.year AND c.TREE_STATUS IN ('1','2')
            LEFT JOIN death_history d ON d.tree=e.tree
            WHERE d.first_year IS NULL OR d.first_year>m.year
        )
    """
    source, earlier = db.execute(query + "SELECT (SELECT count(*) FROM cases), count(*) FROM measured").fetchone()
    rows = db.execute(query + """
        SELECT tree, baseline, year, count(*) FROM matches
        GROUP BY tree,baseline,year ORDER BY tree,baseline,year
    """).fetchall()
    controls = db.execute(query + "SELECT count(DISTINCT survivor) FROM matches").fetchone()[0]
    return {"archive_deaths": source, "prior_height": earlier, "matched_cases": len(rows),
            "distinct_survivors": controls, "cases": [[*json.loads(k), b, y, n] for k,b,y,n in rows]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    with sqlite3.connect(":memory:") as db:
        load_sources(db, args.cache)
        make_roster(db)
        n_measurements, n_trees = db.execute("SELECT count(*),count(DISTINCT tree) FROM eligible").fetchone()
        results = {name: count_outcome(db, condition) for name, condition in OUTCOMES.items()}
    expected = {"wind_snap": (515, 9, 6, 116), "snow_ice_break": (122, 1, 1, 28),
                "windthrow": (456, 15, 10, 153), "physical_break": (1543, 14, 9, 142)}
    for outcome, values in expected.items():
        observed = tuple(results[outcome][k] for k in ("archive_deaths", "prior_height", "matched_cases", "distinct_survivors"))
        if observed != values:
            raise ValueError(f"{outcome}: expected {values}, found {observed}")
    if (n_measurements, n_trees) != (8210, 3853):
        raise ValueError(f"Unexpected height coverage: {n_measurements} measurements on {n_trees} trees")
    print(json.dumps({"eligible_tree_years": n_measurements, "eligible_trees": n_trees,
                      "outcomes": results}, indent=2))


if __name__ == "__main__":
    main()
