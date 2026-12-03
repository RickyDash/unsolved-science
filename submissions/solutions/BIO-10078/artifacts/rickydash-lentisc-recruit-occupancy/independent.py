"""Verify the seed ledgers with SQL and invert subset counts for the exact occupancy law."""
import argparse
import csv
import gzip
import hashlib
import io
import itertools
import json
import math
import sqlite3
from collections import defaultdict
from pathlib import Path

import numpy as np

A = "Garrapilos 2014-15"
SEASONS = {"2018-19":("2019-06-03","2019-10-23"),"2019-20":("2020-03-17","2020-10-14")}
STAGES = {"post_emergence":(1,2),"emergence":(0,1),"all_sown_to_autumn":(0,2)}


def install(db, directory, filename, checksum, table, delim, selected):
    path = directory/filename
    raw = path.read_bytes() if path.exists() else gzip.decompress((directory/(filename+".gz")).read_bytes())
    if hashlib.sha256(raw).hexdigest()!=checksum:
        raise ValueError("Source checksum mismatch")
    lines = raw.decode("utf-8-sig").splitlines()
    header = next(csv.reader([lines[0]],delimiter=delim))
    columns = [header.index(k) for k in selected]
    data = np.loadtxt(io.StringIO("\n".join(lines[1:])),dtype=str,delimiter=delim,quotechar='"',
                      comments=None,ndmin=2,usecols=columns)
    db.execute(f"CREATE TABLE {table} (" + ",".join(selected) + ")")
    db.executemany(f"INSERT INTO {table} VALUES ("+",".join("?" for _ in selected)+")",data.tolist())
    return len(data)


def field_counts(folder):
    db = sqlite3.connect(":memory:")
    na = install(db,folder,"sowing_experiment_pistacia.csv","edaea6f8e167568e03df8b5598863adb544d609a3fbcd897e9d354cd2f5abded",
                 "ga",";",["period","mh_type","code_station","seed","Gfinal","Surv","Gtime","disturbed"])
    nb = install(db,folder,"quintero-seedling_emergence.csv","e9c7976d067139ae0e811e7b73c49425899f63064879808f4961503e4aceae56",
                 "ep",",",["season","mh","germin_station","seed_position","seed_id","revision_date","sowing_date","emergence_date","emerged_status","alive"])
    db.execute("CREATE INDEX census ON ep(season,revision_date,seed_id)")
    groups = {}
    excluded = {}
    incomplete = None
    for year in ["Garrapilos", *SEASONS]:
        if year=="Garrapilos":
            cohort = A
            query = """SELECT period,mh_type,code_station,seed,Gfinal,Surv,
                  CASE WHEN Gtime='NA' THEN NULL ELSE CAST(Gtime AS INTEGER)*7 END,disturbed FROM ga"""
            capacity = 9
        else:
            cohort = "El Puntal "+year
            early,late = SEASONS[year]
            query = f"""SELECT s.season,s.mh,s.germin_station,s.seed_position,s.emerged_status,t.alive,
                JULIANDAY(s.emergence_date)-JULIANDAY(s.sowing_date),
                CASE WHEN t.alive='censored' THEN 'yes' ELSE 'no' END
                FROM ep s JOIN ep t ON s.season=t.season AND s.seed_id=t.seed_id
                  AND s.mh=t.mh AND s.germin_station=t.germin_station
                  AND s.seed_position=t.seed_position AND s.emerged_status=t.emerged_status
                WHERE s.season='{year}' AND s.revision_date='{early}' AND t.revision_date='{late}'"""
            capacity = 16
        db.execute("DROP TABLE IF EXISTS census_rows")
        db.execute("CREATE TEMP TABLE census_rows(p,h,s,i,g,k,days,dist)")
        db.execute("INSERT INTO census_rows "+query)
        counts = """COUNT(*), SUM(g='1'), SUM(k='1'),
           SUM(g='1' AND days IS NOT NULL AND days<=84), SUM(k='1' AND days IS NOT NULL AND days<=84),
           SUM(g='1' AND days>84), SUM(k='1' AND days>84),
           SUM(g='1' AND days IS NULL), SUM(k='1' AND days IS NULL)"""
        complete, lost = {}, defaultdict(int)
        for row in db.execute("SELECT p,h,s,"+counts+
             ",COUNT(DISTINCT i),SUM(dist='yes'),SUM(g NOT IN ('0','1') OR (g='1' AND k NOT IN ('0','1'))) "
             "FROM census_rows GROUP BY p,h,s"):
            key = row[:3]
            array = tuple(int(x or 0) for x in row[3:12])
            distinct,bad,missing = row[12:]
            assert distinct==capacity==array[0]
            if bad:
                lost["disturbed" if cohort==A else "censored October census"]+=1
            elif missing:
                assert cohort==A and missing==2
                incomplete = key,array
                lost["unrecorded emergence"]+=1
            else:
                complete[key]=array
        groups[cohort] = complete
        excluded[cohort] = dict(lost)
    return groups,excluded,incomplete,{"Garrapilos":na,"El Puntal":nb}


def subset_law(sizes, k):
    # A selected set of surviving seeds is contained in many supersets of its occupied stations.
    # Invert the counts of those supersets to recover its exact number of occupied stations.
    m = len(sizes)
    at_most = []
    for q in range(m+1):
        at_most.append(sum(math.comb(sum(subset),k) for subset in itertools.combinations(sizes,q)))
    result = []
    for occupied in range(m+1):
        count = sum((-1)**(occupied-q)*math.comb(m-q,occupied-q)*at_most[q] for q in range(occupied+1))
        if count<0:
            raise ArithmeticError("Negative allocation frequency")
        result.append(count)
    assert sum(result)==math.comb(sum(sizes),k)
    return result


def reference(group,stage):
    u,v = STAGES[stage]
    cells = defaultdict(list)
    for key,values in group.items():
        cells[key[:2]].append(values)
    observed=capacity=success=0
    distribution = np.array([1],dtype=object)
    strata = {}
    for key,vals in sorted(cells.items()):
        sz = [x[u] for x in vals]
        surv = [x[v] for x in vals]
        k,obs = sum(surv),sum(t>0 for t in surv)
        local = subset_law(sz,k)
        local_mean = sum(i*n for i,n in enumerate(local))/sum(local)
        strata[" / ".join(key)] = {"stations":len(sz),"capacity":sum(sz),"successes":k,"occupied":obs,"expected":local_mean}
        distribution = np.convolve(distribution,np.asarray(local,dtype=object))
        observed+=obs
        capacity+=sum(sz)
        success+=k
    counts=[int(v) for v in distribution]
    total=sum(counts)
    expected=sum(i*n for i,n in enumerate(counts))/total
    cumulative=list(itertools.accumulate(counts))
    quantiles=[next(i for i,n in enumerate(cumulative) if n*40>=j*total) for j in (1,39)]
    d=expected-observed
    return {"capacity":capacity,"successes":success,"occupied":observed,"expected":expected,
            "stations":len(group),"deficit_count":d,"deficit_per_100_stations":100*d/len(group),
            "relative_deficit":d/expected if expected else None,"lower_tail":cumulative[observed]/total,
            "reference_95":quantiles,"strata":strata,"probability":{str(i):n/total for i,n in enumerate(counts) if n}}


def no_labels(n,at_station,k):
    if n-at_station<k:
        return 0.
    return math.prod((n-at_station-i)/(n-i) for i in range(k))


def timing(group):
    cells=defaultdict(list)
    for key,values in group.items():
        cells[key[:2]].append(values)
    expectation=0.
    for rows in cells.values():
        for row in rows:
            none=math.prod(no_labels(sum(r[j] for r in rows),row[j],sum(r[j+1] for r in rows)) for j in (3,5,7))
            expectation+=1-none
    o=sum(r[2]>0 for r in group.values())
    return {"occupied":o,"expected":expectation,"relative_deficit":1-o/expectation if expectation else None,
            "unknown_time_germinants":sum(r[7] for r in group.values())}


def compare(a,b,label="archive"):
    if isinstance(a,dict):
        if a.keys()!=b.keys():
            raise ValueError("Different fields at "+label)
        for k,v in a.items():
            compare(v,b[k],label+"/"+str(k))
    elif isinstance(a,(float,int)):
        if not math.isclose(a,b,rel_tol=1e-11,abs_tol=1e-12):
            raise ValueError(f"{label}: {a} vs {b}")
    elif a!=b:
        raise ValueError(f"Disagreement at {label}")


def verify(folder,results,out):
    groups,excluded,partial,raw = field_counts(folder)
    target = json.loads((results/"occupancy.json").read_bytes())
    compare(raw,target["input_rows"])
    with (results/"stations.csv").open(newline="") as f:
        stations = list(csv.reader(f))[1:]
    expected = sorted((c,*k,*map(str,r)) for c,g in groups.items() for k,r in g.items())
    assert expected==sorted(tuple(r) for r in stations)
    probabilities = 0
    for name,group in groups.items():
        stages = {s:reference(group,s) for s in STAGES}
        obs = stages["post_emergence"]["occupied"]
        missing = sum(excluded[name].values())
        actual = {"complete":len(group),"excluded":missing,"sown_stations":len(group)+missing,
                  "excluded_reasons":excluded[name],"all_station_occupancy_bounds":[obs,obs+missing],
                  "stages":stages,"time_conditioned":timing(group)}
        compare(actual,target["cohorts"][name],name)
        probabilities += sum(len(v["probability"]) for v in stages.values())
    periods = {k[0] for k in groups[A]}
    for p in periods:
        group = {k:v for k,v in groups[A].items() if k[0]==p}
        score = reference(group,"post_emergence")
        compare(score,target["garrapilos_by_period"][p],p)
        probabilities += len(score["probability"])
    key,base = partial
    comparisons = target["partial_station_completions"]
    assert len(comparisons)==9 and len({tuple(map(tuple,row["completion"])) for row in comparisons})==9
    for row in comparisons:
        delta = row["completion"]
        assert all(v in ([0,0],[1,0],[1,1]) for v in delta) and len(delta)==2
        g=base[1]+sum(x for x,_ in delta)
        k=base[2]+sum(x for _,x in delta)
        group = dict(groups[A])
        group[key] = (base[0],g,k,*base[3:])
        d = reference(group,"post_emergence")
        for metric in ("occupied","expected","relative_deficit"):
            compare(d[metric],row[metric],metric)
    stats = {"source_census_rows":sum(raw.values()),"complete_station_cohorts":len(stations),"field_cohorts":len(groups),
             "stage_distributions":len(groups)*len(STAGES),"period_distributions":len(periods),
             "occupancy_probabilities_checked":probabilities,"timing_sensitivities":len(groups),
             "partial_station_completions":len(comparisons)}
    out.write_text(json.dumps(stats,indent=2)+"\n")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input",type=Path)
    ap.add_argument("results",type=Path)
    ap.add_argument("output",type=Path)
    a=ap.parse_args()
    verify(a.input,a.results,a.output)
