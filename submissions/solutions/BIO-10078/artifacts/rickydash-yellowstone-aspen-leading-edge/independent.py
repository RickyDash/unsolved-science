"""Verify all forecasts from the older release with a separate parser and SQLite census joins."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import sqlite3
from collections import Counter
from pathlib import Path
from statistics import NormalDist

import numpy as np

LEVELS=("empty","1–100","101–150","151–200")
MODES=("primary","inclusive_200","allow_partial_5T","use_mixed_numeric")


def import_v7(source):
    b=source.read_bytes()
    if source.suffix==".gz":
        b=gzip.decompress(b)
    if hashlib.sha256(b).hexdigest()!="f4b5283ffa2ca613ac3b0155058e7c47ec104b610c88d8a7573f1f3b511feb6c":
        raise ValueError("Incorrect release 7")
    text=b.decode("utf-8-sig").splitlines()
    assert text[0]=="Plot,Year,Tree,Browse,Height,Type"
    a=np.loadtxt(io.StringIO("\n".join(text[1:])),dtype=str,delimiter=",",comments=None,ndmin=2)
    db=sqlite3.connect(":memory:")
    db.row_factory=sqlite3.Row
    db.execute("CREATE TABLE field(plot INTEGER, yr INTEGER, tree INTEGER, browse, height, sample)")
    db.executemany("INSERT INTO field VALUES (?,?,?,?,?,?)",a.tolist())
    bad=db.execute("SELECT COUNT(*) FROM field WHERE height='' AND (tree<>0 OR browse<>'' OR sample<>'Random')").fetchone()[0]
    assert bad==0
    db.execute("""CREATE TABLE groups AS SELECT plot,yr,sample,
        COUNT(NULLIF(height,'')) AS n, SUM(height='') AS empty_rows,
        MAX(CAST(NULLIF(height,'') AS INTEGER)) AS high,
        SUM(CAST(NULLIF(height,'') AS INTEGER)) AS total
        FROM field GROUP BY plot,yr,sample""")
    mixed=[list(row) for row in db.execute("SELECT yr,plot,sample FROM groups WHERE n>0 AND empty_rows>0 ORDER BY yr,plot")]
    audit={"rows":len(a),"measured_stem_records":int(np.count_nonzero(a[:,4]!="")),
           "empty_marker_records":int(np.count_nonzero(a[:,4]=="")),"mixed_surveys":mixed}
    return db,audit


def rows_for(db,yr,mode):
    query="""WITH ids AS (SELECT DISTINCT plot FROM field WHERE yr=?)
        SELECT ids.plot, b.n AS bn,b.high AS bh,b.empty_rows AS bm,
            f.n AS fn,f.high AS fh, e.n AS en,e.high AS eh,e.total AS et,e.empty_rows AS em
        FROM ids LEFT JOIN groups b ON b.plot=ids.plot AND b.yr=? AND b.sample='Random'
        LEFT JOIN groups f ON f.plot=ids.plot AND f.yr=? AND f.sample='5T'
        LEFT JOIN groups e ON e.plot=ids.plot AND e.yr=? AND e.sample='Random' ORDER BY ids.plot"""
    source=list(db.execute(query,(yr,yr,yr,yr+5)))
    out=[]
    flow=Counter()
    minimum=200 if mode=="inclusive_200" else 201
    for r in source:
        if r["bn"] is None or (r["bn"] and r["bm"] and mode!="use_mixed_numeric"):
            flow["missing_or_mixed_baseline_belt"]+=1
            continue
        if r["fn"] is None or r["fn"]<(1 if mode=="allow_partial_5T" else 5):
            flow["insufficient_top_five"]+=1
            continue
        if r["bh"] is not None and r["bh"]>=minimum:
            flow["baseline_belt_already_tall"]+=1
            continue
        b=r["bh"]
        level=LEVELS[0] if b is None else LEVELS[1+int(b>100)+int(b>150)]
        n=r["en"]
        status="missing" if n is None else "empty" if n==0 else "mixed" if r["em"] else "measured"
        use=n is not None and (status!="mixed" or mode=="use_mixed_numeric")
        end_max=r["eh"] if use else None
        end_mean=r["et"]/n if use and n else None
        out.append({"start":yr,"end":yr+5,"plot":r["plot"],"signal":int(r["fh"]>=minimum),
              "baseline_n":r["bn"],"baseline_max":b,"baseline_band":level,"stand_sample_n":r["fn"],
              "stand_sample_max":r["fh"],"followup_status":status,"followup_n":n if use else None,
              "followup_max":end_max,"followup_mean":end_mean,
              "any200":int((end_max or 0)>=minimum) if use else None,
              "any300":int((end_max or 0)>300) if use else None,
              "mean200":int((end_mean or 0)>200) if use else None})
    flow.update({"eligible":len(out),"baseline_plots":len(source)})
    return out,dict(flow)


def score_limits(x,n):
    # Roots of the binomial score-test quadratic, giving the Wilson limits.
    z=NormalDist().inv_cdf(0.975)
    a=n+z*z
    b=-(2*x+z*z)
    c=x*x/n
    root=math.sqrt(max(0,b*b-4*a*c))
    return (-b-root)/(2*a),(-b+root)/(2*a)


def effects(rows,endpoint,ci):
    groups=[]
    for key in (0,1):
        vals=[r[endpoint] for r in rows if r["signal"]==key]
        measured=[x for x in vals if x is not None]
        g={"eligible":len(vals),"observed":len(measured),"missing":len(vals)-len(measured),
           "positive":measured.count(1),"risk":float(np.mean(measured)) if measured else None}
        groups.append(g)
    g0,g1=groups
    e={"signal_negative":g0,"signal_positive":g1,"rd_pp":None,"full_baseline_bounds_pp":None}
    if ci:
        e["newcombe_95_pp"]=None
    if g0["eligible"] and g1["eligible"]:
        pos_low=g1["positive"]/g1["eligible"]
        pos_high=1-(g1["observed"]-g1["positive"])/g1["eligible"]
        neg_low=g0["positive"]/g0["eligible"]
        neg_high=1-(g0["observed"]-g0["positive"])/g0["eligible"]
        e["full_baseline_bounds_pp"]=[100*(pos_low-neg_high),100*(pos_high-neg_low)]
    if g0["observed"] and g1["observed"]:
        p0,p1=g0["risk"],g1["risk"]
        d=p1-p0
        e["rd_pp"]=100*d
        if ci:
            l0,u0=score_limits(g0["positive"],g0["observed"])
            l1,u1=score_limits(g1["positive"],g1["observed"])
            low=d-math.sqrt((p1-l1)**2+(u0-p0)**2)
            high=d+math.sqrt((u1-p1)**2+(p0-l0)**2)
            e["newcombe_95_pp"]=[100*max(-1,low),100*min(1,high)]
    return e


def standardized(rows):
    classes={k:effects([r for r in rows if r["baseline_band"]==k],"any200",False) for k in LEVELS}
    support=outside=0
    effects_per_stand=[]
    for level,d in classes.items():
        valid=[r for r in rows if r["baseline_band"]==level and r["any200"] is not None]
        if d["rd_pp"] is None:
            outside+=len(valid)
        else:
            support+=len(valid)
            effects_per_stand.extend([d["rd_pp"]]*len(valid))
    return {"classes":classes,"supported":support,"outside_support":outside,
            "rd_pp":float(np.mean(effects_per_stand)) if support else None}


def match(a,b,path="result"):
    if isinstance(a,dict):
        if a.keys()!=b.keys():
            raise ValueError(f"Fields differ at {path}")
        for k in a:
            match(a[k],b[k],path+"/"+k)
    elif isinstance(a,list):
        if len(a)!=len(b):
            raise ValueError(f"Length differs at {path}")
        for i,(x,y) in enumerate(zip(a,b)):
            match(x,y,path+"/"+str(i))
    elif isinstance(a,(int,float)):
        if not math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10):
            raise ValueError(f"{path}: {a} vs {b}")
    elif a!=b:
        raise ValueError(f"Mismatch at {path}")


def verify(source,results,output):
    db,audit=import_v7(source)
    target=json.loads((results/"forecasts.json").read_bytes())
    match(audit,target["audit"])
    ledger=[]
    for mode in MODES:
        for yr in (2007,2012):
            rows,flow=rows_for(db,yr,mode)
            info={"flow":flow,"any200":effects(rows,"any200",True)}
            if mode=="primary":
                info.update(any300=effects(rows,"any300",True),mean200=effects(rows,"mean200",True),
                            by_baseline_height=standardized(rows))
                ledger.extend(rows)
            match(info,target["panels"][mode][str(yr)],f"{mode}/{yr}")
    with (results/"stand-windows.csv").open(encoding="utf-8",newline="") as f:
        compare=list(csv.DictReader(f))
    assert len(compare)==len(ledger)
    for oracle,row in zip(ledger,compare):
        for key,x in oracle.items():
            if x is None:
                assert row[key]==""
            elif isinstance(x,(int,float)):
                match(x,float(row[key]),key)
            else:
                match(x,row[key],key)
    value={"source_rows":audit["rows"],"primary_stand_windows":len(ledger),
           "distinct_primary_stands":len({r["plot"] for r in ledger}),
           "primary_endpoints_observed":sum(r["any200"] is not None for r in ledger),
           "setting_windows":len(MODES)*2,"additional_endpoint_checks":4,"height_band_checks":8}
    output.write_text(json.dumps(value,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("release7_csv",type=Path)
    p.add_argument("results",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    verify(args.release7_csv,args.results,args.output)
