"""Verify fruit counts and forecast scores using a separate reader, SQL and flower-level residuals."""
import argparse
import gzip
import hashlib
import io
import json
import math
import sqlite3
from collections import defaultdict
from pathlib import Path

import numpy as np


def load_source(path):
    data = path.read_bytes()
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    if hashlib.sha256(data).hexdigest() != "d54646e67a7bdd986f27195954b77abf07631cb0d0863ba7edadcf99e32a1f2e":
        raise ValueError("Unrecognized release of the field data")
    fields = data.decode("utf-8-sig").splitlines()[0].replace('"', '').split(",")
    array = np.loadtxt(io.BytesIO(data), dtype=str, delimiter=",", comments=None,
                       quotechar='"', skiprows=1, encoding="utf-8-sig", ndmin=2)
    columns = ["Species","Block","Year","RP","Date","Tag","sumvisits","FS","SPEC.COM"]
    columns.extend(f"Visitor{i}" for i in range(1, 16))
    db = sqlite3.connect(":memory:")
    db.execute("""CREATE TABLE flowers(cultivar, site, yr, bush, day, tag, visits INTEGER,
                  fruit INTEGER, coding, """ + ", ".join(f"v{i}" for i in range(1, 16)) + ")")
    sub = array[:, [fields.index(name) for name in columns]]
    db.executemany("INSERT INTO flowers VALUES (" + ",".join("?" for _ in columns) + ")", sub.tolist())
    db.execute("CREATE INDEX locations ON flowers(cultivar,site,yr,bush)")
    return db


def eligible(db, panel):
    trailing = " AND ".join(f"v{i} IN ('','NA')" for i in range(3,16))
    zero = "coding IN ('UP','NA')" if panel == "include_unlabelled_zero" else "coding='UP'"
    honey = "1" if panel == "sequence_only" else "coding='HB'"
    identity = " AND ".join(k+" NOT IN ('','NA')" for k in ("cultivar","site","yr","bush","day","tag"))
    query = f"""SELECT cultivar,site,yr,bush,day,tag,visits,fruit FROM flowers
        WHERE {identity} AND {trailing} AND (
        (visits=0 AND v1 IN ('','NA') AND v2 IN ('','NA') AND {zero}) OR
        (visits=1 AND v1='H' AND v2 IN ('','NA') AND {honey}) OR
        (visits=2 AND v1='H' AND v2='H' AND {honey}))"""
    records = list(db.execute(query))
    if len({r[:6] for r in records}) != len(records):
        raise ValueError("Repeated tagged observation")
    return records


def compute(records, smooth=False):
    buckets = defaultdict(lambda: [[], [], []])
    for cultivar, site, year, _, _, _, visit, outcome in records:
        buckets[(cultivar,site,year)][visit].append(outcome)
    rows, excluded = {}, {}
    for key, cohorts in sorted(buckets.items()):
        n = [len(c) for c in cohorts]
        if not all(n):
            excluded[" / ".join(key)] = n
            continue
        sums = [sum(g) for g in cohorts]
        if smooth:
            background, one = [(s+0.5)/(size+1) for s,size in zip(sums[:2], n[:2])]
        else:
            background, one = [s/size for s,size in zip(sums[:2], n[:2])]
        prediction = one
        if background < 1:
            prediction = max(one, 1 - (1-one)**2/(1-background))
        outcomes = np.asarray(cohorts[2], dtype=float)
        p2 = outcomes.mean()
        b1 = np.mean(np.square(outcomes-one))
        b2 = np.mean(np.square(outcomes-prediction))
        q = max(0., (one-background)/(1-background)) if background < 1 else 0.
        d = {"p0":background, "p1":one, "observed_p2":p2, "rescue_fraction":q,
             "predicted_repeat":prediction, "bias_persistence":one-p2, "bias_repeat":prediction-p2,
             "brier_persistence":b1, "brier_repeat":b2, "gain":b1-b2,
             "abs_error_persistence":abs(one-p2), "abs_error_repeat":abs(prediction-p2)}
        for i in range(3):
            d["n"+str(i)] = n[i]
            d["set"+str(i)] = sums[i]
        rows[key] = d
    return rows, excluded


def summaries(rows):
    metrics = ("gain","brier_persistence","brier_repeat","abs_error_persistence","abs_error_repeat")
    varieties = {}
    for variety in sorted({k[0] for k in rows}):
        records = [v for k,v in rows.items() if k[0] == variety]
        varieties[variety] = {m:np.average([r[m] for r in records]) for m in metrics}
        varieties[variety].update(strata=len(records),n2=sum(r["n2"] for r in records))
    return {"cultivars":varieties, "balanced":{m:np.average([v[m] for v in varieties.values()]) for m in metrics},
            "flower_weighted":{m:np.average([v[m] for v in rows.values()],
                                            weights=[v["n2"] for v in rows.values()]) for m in metrics},
            "strata":len(rows), **{k:sum(r[k] for r in rows.values())
                                   for k in ("n0","n1","n2","set0","set1","set2")}}


def compare(actual, expected, path="results"):
    if isinstance(actual, dict):
        if actual.keys() != expected.keys():
            raise ValueError(f"Different fields at {path}")
        for k,v in actual.items():
            compare(v, expected[k], path+"/"+k)
    elif isinstance(actual, (int,float,np.number)):
        if not math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError(f"{path}: {actual} versus {expected}")
    elif actual != expected:
        raise ValueError(f"Mismatch at {path}")


def verify(source, directory, outfile):
    db = load_source(source)
    target = json.loads((directory/"scores.json").read_text())
    expected_drops = json.loads((directory/"plant-deletions.json").read_text())
    primary_rows = None
    checked_cells = 0
    for name,panel in target["panels"].items():
        records = eligible(db, name)
        blocks, excluded = compute(records, smooth=name=="jeffreys")
        out = summaries(blocks)
        out.update(block_years={" / ".join(k):v for k,v in blocks.items()}, excluded_group_counts=excluded)
        compare(out, panel, name)
        checked_cells += len(blocks)
        if name == "primary":
            primary_rows = [r for r in records if r[:3] in blocks]
            primary = blocks
    actual_plants = {(r[0],r[1],r[3]) for r in primary_rows}
    assert actual_plants == {(r["cultivar"],r["block"],r["plant"]) for r in expected_drops}
    supported = []
    for rec in expected_drops:
        group = (rec["cultivar"],rec["block"],rec["plant"])
        retained = [r for r in primary_rows if (r[0],r[1],r[3]) != group]
        blocks,_ = compute(retained)
        lost = sorted(" / ".join(k) for k in primary.keys()-blocks.keys())
        compare(lost, sorted(rec["lost_block_years"]))
        value = None if lost else summaries(blocks)["balanced"]["gain"]
        compare(value,rec["gain"])
        if value is not None:
            supported.append(value)
    compare({"plant_labels":len(actual_plants), "supported":len(supported),
             "lost_support":len(actual_plants)-len(supported), "min_gain":min(supported),
             "max_gain":max(supported)}, target["plant_deletion"])
    omitted_year = {}
    for removed in primary:
        subset = {k:v for k,v in primary.items() if k!=removed}
        all_three = len({k[0] for k in subset}) == 3
        omitted_year[" / ".join(removed)] = summaries(subset)["balanced"]["gain"] if all_three else None
    compare(omitted_year, target["exploratory_omit_block_year_gain"])
    audit = target["audit"]
    source_rows = db.execute("SELECT COUNT(*) FROM flowers").fetchone()[0]
    many = db.execute("SELECT COUNT(*) FROM flowers WHERE visits>2").fetchone()[0]
    seq = eligible(db, "sequence_only")
    more_zeros = list(db.execute("SELECT COUNT(*) FROM flowers WHERE visits=0 AND coding='NA' AND tag NOT IN ('','NA') AND v1='NA'"))[0][0]
    missing = db.execute("SELECT COUNT(*) FROM flowers WHERE visits=0 AND coding='NA' AND tag IN ('','NA')").fetchone()[0]
    n = len(seq)+more_zeros
    compare({"source_rows":source_rows, "three_or_more":many, "missing_identity":missing,
             "sequence_and_identity_eligible":n, "other_species_or_sequence":source_rows-many-n-missing}, audit)
    result = {"source_rows":source_rows, "archive_panels":len(target["panels"]),
              "block_year_scores_checked":checked_cells, "plant_deletions_checked":len(actual_plants),
              "block_year_deletions_checked":len(omitted_year), "two_visit_flowers":len([r for r in primary_rows if r[6]==2])}
    outfile.parent.mkdir(parents=True, exist_ok=True)
    outfile.write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("results",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    verify(args.source, args.results, args.output)
