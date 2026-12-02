"""Score a previously registered field panel. Usage: python prospective.py roster.json revisits.json."""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean

def index(rows, fields):
    index_by_key = {}
    for r in rows:
        values = tuple(r[k] for k in fields)
        if any(not isinstance(k,str) or not k.strip() for k in values) or values in index_by_key:
            raise ValueError("Missing or duplicate field identifier")
        index_by_key[values] = r
    return index_by_key

def number(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
        raise ValueError("Expected a finite measurement")
    return value

def year(value):
    if type(value) is not int:
        raise ValueError("Survey years must be integers")
    return value

def assess(roster, revisits):
    try:
        plots=index(roster,("stand","plot"))
        visits=index(revisits,("stand","plot"))
        if plots.keys()!=visits.keys():
            raise ValueError("Incomplete or extra plot revisit")
        by_stand=defaultdict(list)
        for (s,p),r in plots.items():
            v=visits[s,p]
            years=year(r["end"])-year(r["start"])
            if years not in (3,4,5) or year(v["year"])!=r["end"]:
                raise ValueError("Follow-up outside the registered observation window")
            area=number(r["area_ha"])
            if area<=0:
                raise ValueError("Non-positive plot area")
            trees=index(r["trees"],("tag",))
            fates=index(v["trees"],("tag",))
            if not trees or trees.keys()!=fates.keys():
                raise ValueError("Incomplete or extra tree outcome")
            diameters=[number(tree["dbh_cm"]) for tree in trees.values()]
            if min(diameters)<=0:
                raise ValueError("Non-positive starting diameter")
            qmd=math.sqrt(fmean(d*d for d in diameters))
            sdi=len(trees)/area*(qmd/25)**1.605/1470*100
            if not 52.1<sdi<=75:
                raise ValueError("Registered plot outside the eligible density range")
            dead_volume=0.
            for tree in fates.values():
                fate=tree["fate"]
                if fate=="dead":
                    vol=number(tree["volume_m3"])
                    if vol<0:
                        raise ValueError("Negative mortality volume")
                    dead_volume+=vol
                elif fate not in ("alive","harvested") or tree.get("volume_m3",0)!=0:
                    raise ValueError("Unresolved or contradictory field outcome")
            observed=dead_volume/(area*years)
            linear=.008*sdi
            full=linear+.004*(sdi-52.1)**2
            by_stand[s].append((abs(linear-observed),abs(full-observed)))
        if len(by_stand)<4 or any(len(rows)<3 for rows in by_stand.values()):
            raise ValueError("Fewer than four stands or three plots per stand")
        linear,full=(fmean(fmean(pair[j] for pair in rows) for rows in by_stand.values()) for j in (0,1))
        if linear<=1e-12:
            raise ValueError("The relative-error baseline has zero error at numerical precision")
        gain=(linear-full)/linear
        met=gain>.10 or math.isclose(gain,.10,abs_tol=1e-12,rel_tol=0)
        return {"decision":"supported" if met else "falsified","stands":len(by_stand),"plots":len(plots),
                "linear_mae":linear,"full_mae":full,"relative_gain":gain}
    except (KeyError,TypeError,ValueError,OverflowError) as e:
        return {"decision":"unresolved","reason":str(e)}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster",type=Path)
    parser.add_argument("revisits",type=Path)
    args=parser.parse_args()
    print(json.dumps(assess(json.loads(args.roster.read_text()),json.loads(args.revisits.read_text())),indent=2))
