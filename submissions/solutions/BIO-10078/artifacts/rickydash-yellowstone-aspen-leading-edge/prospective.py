"""Score the separately registered matched-stand trial at its five-year belt recensus."""
import argparse
import csv
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean

from analyze import band


def read(path,extra):
    records={}
    with path.open(newline="",encoding="utf-8-sig") as f:
        reader=csv.DictReader(f)
        if not {"landscape","stand",*extra}<=set(reader.fieldnames or ()):
            raise ValueError(f"Missing columns in {path.name}")
        for r in reader:
            key=(r["landscape"].strip(),r["stand"].strip())
            if not all(key) or key in records:
                raise ValueError("Duplicate or incomplete stand key")
            records[key]=r
    return records


def height(n,cell):
    if n<0:
        raise ValueError("Negative stem count")
    if n==0:
        if cell.strip() not in {"","NA"}:
            raise ValueError("Empty belt with a measured maximum")
        return 0
    h=float(cell)
    if not 0<h<=600:
        raise ValueError("Height outside the registered young-stem range")
    return h


def trial(roster_file,assessments_file):
    roster=read(roster_file,("pair","baseline_year","belt_n","belt_max_cm","stand_top_n","stand_top_max_cm"))
    records=read(assessments_file,("year","complete","belt_n","belt_max_cm"))
    if roster.keys()!=records.keys():
        raise ValueError("Each registered stand needs one five-year census")
    pairs=defaultdict(list)
    for key,r in roster.items():
        follow=records[key]
        if not r["pair"].strip() or int(r["stand_top_n"])!=5:
            raise ValueError("Missing pair or incomplete stand-wide five-stem sample")
        top=height(5,r["stand_top_max_cm"])
        n=int(r["belt_n"])
        initial=height(n,r["belt_max_cm"])
        if initial>200 or (n and initial>top):
            raise ValueError("Baseline belt ineligible or inconsistent with the stand survey")
        if int(follow["year"])!=int(r["baseline_year"])+5 or follow["complete"].strip()!="1":
            raise ValueError("Missing five-growing-season endpoint")
        future=height(int(follow["belt_n"]),follow["belt_max_cm"])
        pairs[key[0],r["pair"].strip()].append((band(n,initial),top>200,int(future>200)))
    sites=defaultdict(list)
    for (landscape,_),data in pairs.items():
        if len(data)!=2 or {r[1] for r in data}!={False,True} or len({r[0] for r in data})!=1:
            raise ValueError("Each pair needs two opposite indicators in the same belt-height class")
        outcome={signal:y for _,signal,y in data}
        sites[landscape].append(outcome[True]-outcome[False])
    if len(sites)<4 or min(map(len,sites.values()))<10:
        raise ValueError("At least four landscapes and ten pairs per landscape are required")
    summary={k:{"pairs":len(v),"rd_pp":Fraction(100*sum(v),len(v))} for k,v in sorted(sites.items())}
    effect=mean(a["rd_pp"] for a in summary.values())
    return {"status":"meets_prediction" if effect>=10 else "falsified","equal_landscape_rd_pp":effect,
            "threshold_pp":10,"unique_stands":len(roster),"landscapes":summary}


def score(roster,observations):
    try:
        return trial(roster,observations)
    except ValueError as e:
        return {"status":"inconclusive","reason":str(e)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("roster",type=Path)
    p.add_argument("observations",type=Path)
    args=p.parse_args()
    print(json.dumps(score(args.roster,args.observations),default=float,indent=2))
