"""Rebuild the complete taxon/station comparison in SQLite from the raw archive."""
import argparse
import csv
import hashlib
import io
import json
from math import isclose
from pathlib import Path
import sqlite3
import zipfile

HERE = Path(__file__).resolve().parent


def load(db):
    with zipfile.ZipFile(HERE / "source_tables.zip") as archive:
        for record in json.loads((HERE / "sources.json").read_text()):
            raw = archive.read(record["name"])
            assert hashlib.sha256(raw).hexdigest() == record["sha256"]
            if not record["name"].endswith(".csv"):
                continue
            table = "seed" if record["name"].startswith("Seed_Rain") else "census"
            reader = csv.reader(io.StringIO(raw.decode("latin-1")))
            keys = next(reader)
            assert all(key.replace("_", "").isalnum() for key in keys)
            db.execute(f"CREATE TABLE {table}({', '.join(keys)})")
            db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' for key in keys)})", reader)


SQL = """
CREATE TEMP TABLE name_map AS
WITH seed_names AS (
  SELECT DISTINCT code, genus, species, form FROM seed
), unique_seed AS (
  SELECT code, min(genus) AS genus, min(species) AS species, min(form) AS form
  FROM seed_names GROUP BY code HAVING count(*)=1
), unique_census AS (
  SELECT upper(replace(code,'_','')) AS normalized, min(code) AS census_code
  FROM census GROUP BY upper(replace(code,'_','')) HAVING count(DISTINCT code)=1
)
SELECT code, genus, species, form, census_code FROM unique_seed
JOIN unique_census ON normalized=code
WHERE genus<>'' AND species<>'' AND form IN ('TREE','SHRUB','PALM')
  AND code NOT IN ('ERYPOE','INGEDU','TERAMA','VOCGUA');

CREATE TEMP TABLE stations AS
SELECT site,treat,isl,rep FROM seed INTERSECT SELECT site,treat,isl,rep FROM census;

CREATE TEMP TABLE eligible AS
SELECT site,treat,isl, CASE WHEN treat<>'I' THEN 20 WHEN isl='M' THEN 12 ELSE 14 END AS area
FROM stations
WHERE (treat IN ('C','P') AND isl='N' AND rep IN ('A','B','C','D'))
   OR (treat='I' AND isl IN ('M','L') AND rep IN ('A','B'))
GROUP BY site,treat,isl HAVING count(*)=CASE WHEN treat='I' THEN 2 ELSE 4 END;

CREATE TEMP TABLE seedlings AS
SELECT site,treat,isl,rep,code,sum(cast(abun AS integer)) AS n
FROM census WHERE szcl='SDL' GROUP BY site,treat,isl,rep,code;

CREATE TEMP TABLE detections AS
SELECT DISTINCT site,treat,isl,rep,code FROM seed WHERE cast(abun AS integer)>0;

CREATE TEMP TABLE measurements AS
SELECT t.site,t.treat,t.isl,t.rep,m.code,m.form,e.area,
       cast(s.code IS NOT NULL AS integer) AS caught, coalesce(c.n,0) AS n
FROM stations t JOIN eligible e USING(site,treat,isl) CROSS JOIN name_map m
LEFT JOIN seedlings c ON (c.site,c.treat,c.isl,c.rep,c.code)=(t.site,t.treat,t.isl,t.rep,m.census_code)
LEFT JOIN detections s ON (s.site,s.treat,s.isl,s.rep,s.code)=(t.site,t.treat,t.isl,t.rep,m.code)
WHERE t.rep IN ('A','B') OR (t.treat IN ('C','P') AND t.rep IN ('C','D'));

CREATE TEMP TABLE contrasts AS
SELECT site,treat,isl,code,form,area,group_concat(rep,'') AS reps,
       group_concat(rep,'') FILTER (WHERE caught=1) AS seed_positive_reps,
       group_concat(n,',') AS seedlings_in_rep_order,
       avg(100.0*n/area) FILTER (WHERE caught=1) AS positive_density,
       avg(100.0*n/area) FILTER (WHERE caught=0) AS negative_density,
       avg(n>0) FILTER (WHERE caught=1) - avg(n>0) FILTER (WHERE caught=0) AS occurrence_difference,
       sum(n)=0 AS all_zero
FROM (SELECT * FROM measurements ORDER BY site,treat,isl,code,rep)
GROUP BY site,treat,isl,code HAVING min(caught)<max(caught);
"""


def read_csv(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def close(a, b):
    return isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-12)


def verify(out):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    load(db)
    db.executescript(SQL)
    mapping = {(r["code"],r["genus"],r["species"],r["form"],r["census_code"]) for r in db.execute("SELECT * FROM name_map")}
    reported = read_csv(out / "matched_taxa.csv")
    assert len(reported) == len(mapping)
    assert mapping == {tuple(r[k] for k in ("code","seed_genus","seed_species","seed_form","recruit_code")) for r in reported}
    values = {tuple(r[k] for k in ("site","treat","isl","code")):r for r in db.execute("SELECT * FROM contrasts")}
    official = read_csv(out / "contrasts.csv")
    assert len(values) == len(official)
    for r in official:
        key = tuple(r[k] for k in ("site","treatment","island_size","code"))
        found = values.pop(key)
        for field in ("form","reps","seed_positive_reps","seedlings_in_rep_order"):
            assert found[field] == r[field], (key, field)
        assert int(r["seedling_area_m2_per_rep"]) == found["area"]
        for field in ("all_zero","positive_density","negative_density","occurrence_difference"):
            assert close(found[field],r[field]), (key, field)
        assert close(found["positive_density"] - found["negative_density"], r["density_difference"])
    assert not values
    metrics = json.loads((out / "metrics.json").read_text())
    assert metrics["source_rows"]["seeds"] == db.execute("SELECT count(*) FROM seed").fetchone()[0]
    assert metrics["source_rows"]["recruits"] == db.execute("SELECT count(*) FROM census").fetchone()[0]
    assert sorted(tuple(x) for x in metrics["complete_station_groups"]) == [tuple(r) for r in db.execute("SELECT site,treat,isl FROM eligible ORDER BY 1,2,3")]
    filters = {"primary":"treat IN ('C','P') AND form='TREE'", "standard_woody":"treat IN ('C','P')",
               "island_tree":"treat='I' AND form='TREE'", "natural_regeneration_tree":"treat='C' AND form='TREE'",
               "plantation_tree":"treat='P' AND form='TREE'"}
    assert set(filters) == set(metrics["panels"])
    for panel, condition in filters.items():
        summary = metrics["panels"][panel]
        subset = "SELECT *, positive_density-negative_density AS density_difference FROM contrasts WHERE " + condition
        count, zeros, sites, plots = db.execute(f"SELECT count(*),sum(all_zero),count(DISTINCT site),count(DISTINCT site||treat) FROM ({subset})").fetchone()
        assert (count,zeros,sites,plots) == tuple(summary[k] for k in ("strata","all_zero_strata","sites","plots"))
        assert summary["taxa"] == [r[0] for r in db.execute(f"SELECT DISTINCT code FROM ({subset}) ORDER BY code")]
        for field in ("positive_density","negative_density","density_difference","occurrence_difference"):
            strata_mean = db.execute(f"SELECT avg({field}) FROM ({subset})").fetchone()[0]
            site_values = dict(db.execute(f"SELECT site,avg(plot_mean) FROM (SELECT site,treat,avg({field}) AS plot_mean FROM ({subset}) GROUP BY site,treat) GROUP BY site"))
            assert close(strata_mean, summary["equal_stratum"][field])
            assert close(sum(site_values.values()) / len(site_values), summary["equal_site"][field])
            assert all(close(v, summary["site_effects"][s][field]) for s,v in site_values.items())
            if field == "density_difference":
                assert sum(x > 0 for x in site_values.values()) == summary["positive_sites"]
                assert sum(x == 0 for x in site_values.values()) == summary["zero_sites"]
                omitted = [(sum(site_values.values())-x)/(len(site_values)-1) for x in site_values.values()]
                for expect, actual in zip((min(omitted),max(omitted)), summary["leave_one_site_out_density_range"]):
                    assert close(expect, actual)
    print(f"Verified {len(mapping)} field-code matches, {len(official)} stratum contrasts, station assignments and five panel summaries from both field tables.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result-dir", type=Path, required=True)
    verify(parser.parse_args().result_dir)
