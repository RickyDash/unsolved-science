"""Independently aggregate the raw file in SQL and enumerate feasible detection allocations."""

import argparse
from collections import defaultdict
import csv
from fractions import Fraction
import json
from math import isclose
from pathlib import Path
import sqlite3

import numpy as np

GROUPS = ("multi","single","other")


def read_csv(file):
    with file.open(newline="") as handle:
        return list(csv.DictReader(handle))


def compare(a,b):
    assert isclose(float(a),float(b),abs_tol=1e-11,rel_tol=0), (a,b)


def query(db, month, scale, single):
    quad = "quadrant" if scale != "location" else "''"
    cell = "cell" if scale == "cell" else "''"
    sql=f"""
        WITH data AS (
            SELECT location,{quad} AS q,{cell} AS c,month,status,
                   CASE WHEN status='Present' AND CAST(shoots AS INTEGER)>1 THEN 'M'
                        WHEN status='Present' AND CAST(shoots AS INTEGER)=1 THEN 'S'
                        ELSE 'O' END AS class
            FROM raw WHERE month IN ('May',?)
        )
        SELECT location,q,c,
          SUM(month='May' AND class='M'),SUM(month='May' AND class='S'),SUM(month='May' AND class='O'),
          SUM(month=?) AS final_n,SUM(month=? AND status='Present') AS final_yes
        FROM data GROUP BY location,q,c
        ORDER BY location,q,c
    """
    records=[]
    for loc,q,c,m,s,o,n,k in db.execute(sql,(month,month,month)):
        assert m+s+o==n and 0<=k<=n
        if not single or n==1:
            records.append(((loc,q,c),(m,s,o),k))
    return records


def all_allocations(counts, positive):
    m,s,o=counts
    return [(a,b,positive-a-b) for a in range(m+1) for b in range(s+1)
            if 0<=positive-a-b<=o]


def verify(source, out):
    data=np.loadtxt(source,skiprows=1,delimiter=",",quotechar='"',dtype=str,encoding="utf-8-sig",
                    comments=None,usecols=(0,1,2,6,7,8),ndmin=2)
    db=sqlite3.connect(":memory:")
    db.execute("CREATE TABLE raw(month,location,quadrant,cell,status,shoots)")
    db.executemany("INSERT INTO raw VALUES (?,?,?,?,?,?)",data.tolist())
    actual=json.loads((out/"bounds.json").read_text())
    assert len(data)==actual["source_rows"]
    assert db.execute("SELECT COUNT(*) FROM raw WHERE month='May'").fetchone()[0]==actual["may_roster_rows"]
    sr=read_csv(out/"assignment_bounds.csv")
    lr=read_csv(out/"location_bounds.csv")
    strata={(r["panel"],r["location"],r["quadrant"],r["cell"]):r for r in sr}
    places={(r["panel"],r["location"]):r for r in lr}
    seen=set()
    site_seen=set()
    admissible_total=0
    tests={
        "july_cell":("July","cell",False),
        "july_quadrant":("July","quadrant",False),
        "july_location":("July","location",False),
        "july_singleton_cells":("July","cell",True),
        "june_cell":("June","cell",False),
        "august_cell":("August","cell",False),
    }
    assert set(tests)==set(actual["panels"])
    all_sites=[r[0] for r in db.execute("SELECT DISTINCT location FROM raw ORDER BY location")]
    for label,spec in tests.items():
        report=actual["panels"][label]
        month,scale,single=spec
        assert (report["month"],report["matching"],report["singleton_cells_only"])==spec
        grouped=defaultdict(list)
        for key,counts,k in query(db,month,scale,single):
            grouped[key[0]].append((key,counts,k))
        exact={}
        totals={k:0 for k in ("roster_rows","strata","shared_strata",*GROUPS,"endpoint_present")}
        for loc in all_sites:
            rows=grouped[loc]
            ns=tuple(sum(counts[i] for _,counts,_ in rows) for i in range(3))
            eligible=min(ns[:2])>0
            local=places[label,loc]
            site_seen.add((label,loc))
            summary={"roster_rows":sum(ns),"strata":len(rows),"shared_strata":sum(sum(n)>1 for _,n,_ in rows),
                     **dict(zip(GROUPS,ns)),"endpoint_present":sum(k for _,_,k in rows)}
            assert bool(int(local["eligible"]))==eligible
            for k,v in summary.items():
                assert int(local[k])==v
                if eligible:
                    totals[k]+=v
            extrema=[0,0]
            accumulated=[[0,0,0],[0,0,0]]
            for key,counts,positive in rows:
                rowkey=(label,*key)
                assert rowkey not in seen
                seen.add(rowkey)
                r=strata[rowkey]
                assert [int(r[k]) for k in (*GROUPS,"endpoint_present")]==[*counts,positive]
                possible=all_allocations(counts,positive)
                assert possible
                admissible_total+=len(possible)
                values=[m*ns[1]-s*ns[0] for m,s,o in possible]
                for i,(name,bound) in enumerate((("lower",min(values)),("upper",max(values)))):
                    witness=tuple(int(r[name+"_"+g]) for g in GROUPS)
                    assert witness in possible
                    if eligible:
                        assert witness[0]*ns[1]-witness[1]*ns[0]==bound
                    extrema[i]+=bound
                    for j,v in enumerate(witness):
                        accumulated[i][j]+=v
            for name,allocation in zip(("lower","upper"),accumulated,strict=True):
                assert tuple(int(local[name+"_"+g]) for g in GROUPS)==tuple(allocation)
            if eligible:
                lo,hi=(Fraction(100*v,ns[0]*ns[1]) for v in extrema)
                exact[loc]=(lo,hi)
                compare(local["lower_pp"],lo)
                compare(local["upper_pp"],hi)
            else:
                assert local["lower_pp"]==local["upper_pp"]==""
        assert report["eligible_locations"]==sorted(exact)
        assert report["omitted_locations"]==sorted(set(all_sites)-set(exact))
        assert all(report[k]==v for k,v in totals.items())
        for i,side in enumerate(("lower_pp","upper_pp")):
            bound=sum(v[i] for v in exact.values())/len(exact)
            compare(report[side],bound)
            if label=="july_cell":
                for loc in exact:
                    rest=[pair[i] for l,pair in exact.items() if l!=loc]
                    compare(report["leave_one_location_out"][loc][side],sum(rest)/len(rest))
    assert len(sr)==len(strata)==len(seen)
    assert len(lr)==len(places)==len(site_seen)
    db.close()
    return {"source_rows_checked":len(data),"matching_strata_checked":len(seen),
            "stratum_extreme_witnesses_checked":2*len(seen),"feasible_count_allocations_examined":admissible_total,
            "location_panel_records_checked":len(site_seen),"comparisons_checked":len(tests),
            "primary_leave_one_location_endpoints_checked":2*len(actual["panels"]["july_cell"]["eligible_locations"])}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger",type=Path)
    parser.add_argument("results",type=Path)
    args=parser.parse_args()
    result=verify(args.ledger,args.results)
    text=json.dumps(result,indent=2)+"\n"
    (args.results/"independent.json").write_text(text)
    print(text,end="")
