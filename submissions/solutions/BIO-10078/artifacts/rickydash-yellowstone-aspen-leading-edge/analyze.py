"""Score two fixed five-year stand-to-belt forecasts on the Yellowstone aspen census."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from math import hypot, sqrt
from pathlib import Path
from statistics import NormalDist

from verify_sources import NEW, read_bytes

YEARS = (2007,2012)
BANDS = ("empty","1–100","101–150","151–200")
Z = NormalDist().inv_cdf(0.975)


@dataclass
class Survey:
    heights: dict = field(default_factory=dict)
    markers: int = 0

    @property
    def status(self):
        if self.heights and self.markers:
            return "mixed"
        return "measured" if self.heights else "empty"


def read_surveys(path):
    raw=read_bytes(path)
    if hashlib.sha256(raw).hexdigest()!=NEW:
        raise ValueError("Unexpected version of the field ledger")
    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline="")))
    surveys=defaultdict(Survey)
    for row in rows:
        year,plot,kind=int(row["Year"]),int(row["Plot"]),row["Type"]
        if kind not in {"5T","Random"}:
            raise ValueError("Unrecognized sampling method")
        group=surveys[year,plot,kind]
        if row["Height"]=="NA":
            if (kind,row["Tree"],row["Browse"])!=("Random","0","NA"):
                raise ValueError("Ambiguous empty-belt code")
            group.markers+=1
        else:
            height,stem=int(row["Height"]),int(row["Tree"])
            if not 0<height<=600 or stem<=0 or stem in group.heights:
                raise ValueError(f"Invalid measured stem at {(year,plot,kind,stem)}")
            group.heights[stem]=height
    mixed=sorted([list(k) for k,g in surveys.items() if g.status=="mixed"])
    return surveys,{"rows":len(rows),"measured_stem_records":sum(len(s.heights) for s in surveys.values()),
                    "empty_marker_records":sum(s.markers for s in surveys.values()),"mixed_surveys":mixed}


def band(n,max_height):
    if n==0:
        return BANDS[0]
    if max_height<=100:
        return BANDS[1]
    return BANDS[2] if max_height<=150 else BANDS[3]


def eligible(surveys,start,setting):
    inclusive=setting=="inclusive_200"
    def tall(h,threshold=200):
        return h>=threshold if inclusive else h>threshold
    def usable(s):
        return s is not None and (s.status!="mixed" or setting=="use_mixed_numeric")
    result=[]
    flow=Counter()
    plots=sorted({p for (y,p,_) in surveys if y==start})
    for plot in plots:
        initial=surveys.get((start,plot,"Random"))
        five=surveys.get((start,plot,"5T"))
        if not usable(initial):
            flow["missing_or_mixed_baseline_belt"]+=1
            continue
        if not five or not five.heights or (setting!="allow_partial_5T" and len(five.heights)!=5):
            flow["insufficient_top_five"]+=1
            continue
        heights=list(initial.heights.values())
        maximum=max(heights,default=0)
        if heights and tall(maximum):
            flow["baseline_belt_already_tall"]+=1
            continue
        top=max(five.heights.values())
        follow=surveys.get((start+5,plot,"Random"))
        row={"start":start,"end":start+5,"plot":plot,"signal":int(tall(top)),
             "baseline_n":len(heights),"baseline_max":maximum if heights else None,
             "baseline_band":band(len(heights),maximum),"stand_sample_n":len(five.heights),"stand_sample_max":top,
             "followup_status":follow.status if follow else "missing","followup_n":None,
             "followup_max":None,"followup_mean":None,"any200":None,"any300":None,"mean200":None}
        if usable(follow):
            values=list(follow.heights.values())
            n=len(values)
            m=max(values) if values else None
            row.update(followup_n=n,followup_max=m,followup_mean=sum(values)/n if n else None,
                       any200=int(bool(n) and tall(m)),any300=int(bool(n) and m>300),
                       mean200=int(bool(n) and sum(values)>200*n))
        result.append(row)
    flow["eligible"]=len(result)
    flow["baseline_plots"]=len(plots)
    return result,dict(sorted(flow.items()))


def wilson(s,n):
    p=s/n
    width=Z*sqrt(p*(1-p)/n+Z**2/(4*n*n))
    center=p+Z**2/(2*n)
    scale=1+Z**2/n
    return (center-width)/scale,(center+width)/scale


def difference(rows,endpoint,interval=True):
    counts=[]
    for signal in (0,1):
        values=[r[endpoint] for r in rows if r["signal"]==signal]
        n=sum(x is not None for x in values)
        yes=sum(x==1 for x in values)
        counts.append({"eligible":len(values),"observed":n,"missing":len(values)-n,"positive":yes,
                       "risk":yes/n if n else None})
    neg,pos=counts
    result={"signal_negative":neg,"signal_positive":pos,"rd_pp":None,"full_baseline_bounds_pp":None}
    if min(pos["eligible"],neg["eligible"]):
        lower=pos["positive"]/pos["eligible"]-(neg["positive"]+neg["missing"])/neg["eligible"]
        upper=(pos["positive"]+pos["missing"])/pos["eligible"]-neg["positive"]/neg["eligible"]
        result["full_baseline_bounds_pp"]=[100*lower,100*upper]
    if interval:
        result["newcombe_95_pp"]=None
    if min(neg["observed"],pos["observed"])==0:
        return result
    p0,p1=neg["risk"],pos["risk"]
    rd=p1-p0
    result["rd_pp"]=100*rd
    if interval:
        l0,u0=wilson(neg["positive"],neg["observed"])
        l1,u1=wilson(pos["positive"],pos["observed"])
        result["newcombe_95_pp"]=[100*max(-1,rd-hypot(p1-l1,u0-p0)),100*min(1,rd+hypot(u1-p1,p0-l0))]
    return result


def stratify(rows):
    classes={}
    weighted_sum=0.
    support=0
    total=sum(r["any200"] is not None for r in rows)
    for level in BANDS:
        d=difference([r for r in rows if r["baseline_band"]==level],"any200",False)
        if d["rd_pp"] is not None:
            n=d["signal_negative"]["observed"]+d["signal_positive"]["observed"]
            weighted_sum+=n*d["rd_pp"]
            support+=n
        classes[level]=d
    return {"classes":classes,"supported":support,"outside_support":total-support,
            "rd_pp":weighted_sum/support if support else None}


def analyze(source,out):
    surveys,audit=read_surveys(source)
    panels={}
    ledger=[]
    for name in ("primary","inclusive_200","allow_partial_5T","use_mixed_numeric"):
        panels[name]={}
        for start in YEARS:
            rows,flow=eligible(surveys,start,name)
            info={"flow":flow,"any200":difference(rows,"any200")}
            if name=="primary":
                ledger.extend(rows)
                info.update(any300=difference(rows,"any300"),mean200=difference(rows,"mean200"),by_baseline_height=stratify(rows))
            panels[name][str(start)]=info
    out.mkdir(parents=True,exist_ok=True)
    with (out/"stand-windows.csv").open("w",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(ledger[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(ledger)
    (out/"forecasts.json").write_text(json.dumps({"audit":audit,"panels":panels},indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("release12_csv",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    analyze(args.release12_csv,args.output)
