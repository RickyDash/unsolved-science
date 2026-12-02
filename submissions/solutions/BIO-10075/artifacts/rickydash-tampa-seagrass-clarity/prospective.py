"""Score a future registered Tampa Bay field panel, retaining missing revisits."""
import argparse
from collections import defaultdict
import csv
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import mean

from analyze import match_stations

ROOT = Path(__file__).resolve().parent


def read(path, fields):
    with path.open(newline="", encoding="utf-8") as stream:
        r = csv.DictReader(stream)
        if not fields.issubset(r.fieldnames or []):
            raise ValueError(f"Required fields for {path.name}: {sorted(fields)}")
        return list(r)


def state(value):
    values = {"present":0,"absent":1,"unknown":None,"":None}
    if value not in values:
        raise ValueError(f"Unknown occupancy code {value!r}")
    return values[value]


def score(registry, visits):
    matches = match_stations(ROOT/"input")
    targets = {r["segment"]:(F(r["secchi_constant"]),F(r["target_per_m"]))
               for r in read(ROOT/"input/targets.csv",{"segment","target_per_m","secchi_constant"})}
    rows = read(registry,{"transect","baseline_year","outer_mark_m","mean_secchi_m","months","quarters"})
    follow = {}
    for row in read(visits,{"transect","baseline_year","outer_status","inner_status"}):
        key = (row["transect"],int(row["baseline_year"]))
        if key in follow:
            raise ValueError("Duplicate follow-up")
        follow[key] = (state(row["outer_status"]),state(row["inner_status"]))
    enrolled, station_for = set(),{}
    data = defaultdict(lambda:defaultdict(list))
    missing = 0
    for row in rows:
        tr,year = row["transect"],int(row["baseline_year"])
        key = (tr,year)
        mark = F(row["outer_mark_m"])
        if key in enrolled or not 2027<=year<=2031 or mark<50 or mark%25:
            raise ValueError("Invalid registered identifier, year or meter mark")
        if tr not in matches or matches[tr]["distance_km"]>5:
            raise ValueError("A registered transect lacks a qualifying station")
        if not 8<=int(row["months"])<=12 or int(row["quarters"])!=4:
            raise ValueError("A registered exposure lacks complete seasonal coverage")
        secchi = F(row["mean_secchi_m"])
        if secchi<=0:
            raise ValueError("A valid measured Secchi depth is required")
        factor,target = targets[matches[tr]["segment"]]
        water = "failed" if factor/secchi>=target else "attained"
        enrolled.add(key)
        station_for[tr] = matches[tr]["station"]
        outcomes = follow.get(key,(None,None))
        if None in outcomes:
            missing+=1
        data[tr][water].append(outcomes)
    if set(follow)-enrolled:
        raise ValueError("Follow-up contains an unregistered transect/year")
    supported = {tr:g for tr,g in data.items() if set(g)=={"failed","attained"}}
    station_count = len({station_for[tr] for tr in supported})
    bounds = []
    for maximize in (False,True):
        effects = []
        for g in supported.values():
            d = F(0)
            for c,items in g.items():
                sign = 1 if c=="failed" else -1
                options = []
                for o,i in items:
                    choices = [sign*(outer-inner) for outer in ([0,1] if o is None else [o])
                               for inner in ([0,1] if i is None else [i])]
                    options.append(F((max if maximize else min)(choices)))
                d += mean(options)
            effects.append(d)
        if effects:
            bounds.append(100*mean(effects))
    result = "unresolved"
    if len(supported)>=10 and station_count>=3:
        if bounds[1]<10:
            result="falsified"
        elif bounds[0]>=10:
            result="supported_in_this_panel"
    return {"enrolled_pairs":len(enrolled),"pairs_with_missing_fate":missing,
            "transects_with_both_classes":len(supported),"stations_represented":station_count,
            "difference_bounds_pp":list(map(float,bounds)) if bounds else None,"margin_pp":10,"decision":result}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("registry",type=Path)
    p.add_argument("followup",type=Path)
    args=p.parse_args()
    print(json.dumps(score(args.registry,args.followup),indent=2,allow_nan=False))
