"""Score the measured and local-mean winds against observed first landings."""
import argparse
import csv
import json
import math
from collections import defaultdict
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import mean

CAMPAIGNS = ("spring", "summer", "autumn")
MODELS = ("individual_m", "peer_m", "inclusive_m", "calibrated_m", "spring_reference_m")


@dataclass(frozen=True)
class Rules:
    fall: float = 3.0
    minimum: int = 2
    band: bool = False
    pool_dates: bool = False
    equal_seed: bool = False


def load(path):
    with path.open(newline="") as handle:
        return [dict(row=int(r["source_row"]), date=r["date"], season=r["season"], location=int(r["location"]),
                     height=int(r["height_m"]), wind=float(r["wind_ms"]), landing=float(r["distance_cm"])/100)
                for r in csv.DictReader(handle)]


def key(r):
    return r["season"], r["location"], r["height"], r["group_date"]


def weights(rows, equal_seed):
    if equal_seed:
        return [1.0/len(rows)] * len(rows) if rows else []
    children = defaultdict(set)
    counts = defaultdict(int)
    for r in rows:
        group = key(r)
        for i, value in enumerate(group):
            children[group[:i]].add(value)
        counts[group] += 1
    result = []
    for r in rows:
        group = key(r)
        denominator = counts[group] * math.prod(len(children[group[:i]]) for i in range(4))
        result.append(1.0/denominator)
    assert not result or abs(math.fsum(result)-1) < 1e-12
    return result


def prepare(data, rules):
    samples = [r for r in data if not rules.band or 8 <= 3.6*r["wind"] <= 25]
    blocks = defaultdict(list)
    spring = defaultdict(list)
    for r in samples:
        day = "all" if rules.pool_dates else r["date"]
        blocks[r["season"],r["location"],r["height"],day].append(r)
        if r["season"] == "spring":
            spring[r["location"],r["height"]].append(r["wind"])
    results = []
    for (_,location,height,day), group in blocks.items():
        n = len(group)
        if n < rules.minimum:
            continue
        u = math.fsum(r["wind"] for r in group)
        scale = height / rules.fall
        reference = spring.get((location,height),[])
        for r in group:
            this = scale*r["wind"]
            other = scale*(u-r["wind"])/(n-1)
            results.append({**r, "group_date":day, "n":n, "peer_wind_ms":(u-r["wind"])/(n-1),
                            "individual_m":this, "peer_m":other, "inclusive_m":scale*u/n, "update_m":this-other,
                            "spring_reference_m":scale*mean(reference) if reference else None})
    results.sort(key=lambda x:x["row"])
    return results, samples


def coefficient(rows, w):
    denom = math.fsum(m*r["update_m"]**2 for r,m in zip(rows,w))
    if not denom:
        return None, denom
    cross = math.fsum(m*r["update_m"]*(r["landing"]-r["peer_m"]) for r,m in zip(rows,w))
    return cross/denom, denom


def losses(rows, w, model):
    valid = [(r[model]-r["landing"],v) for r,v in zip(rows,w) if r[model] is not None]
    if not valid:
        return None
    mass = math.fsum(v for _,v in valid)
    mse = math.fsum(v*e*e for e,v in valid)/mass
    return {"n":len(valid), "mse_m2":mse, "rmse_m":math.sqrt(mse),
            "mae_m":math.fsum(v*abs(e) for e,v in valid)/mass, "bias_m":math.fsum(v*e for e,v in valid)/mass}


def summarize(rows, equal_seed):
    w = weights(rows,equal_seed)
    errors = {m:losses(rows,w,m) for m in MODELS}
    beta, energy = coefficient(rows,w)
    blocks = defaultdict(list)
    for r in rows:
        blocks[key(r)].append(r)
    improved = 0
    ties = 0
    for group in blocks.values():
        difference = math.fsum((r["peer_m"]-r["landing"])**2-(r["individual_m"]-r["landing"])**2 for r in group)
        improved += difference > 1e-11
        ties += abs(difference) <= 1e-11
    fixed, local = errors["individual_m"], errors["peer_m"]
    delta = fraction = gain = None
    if fixed and local:
        delta = fixed["rmse_m"]-local["rmse_m"]
        fraction = -delta/local["rmse_m"] if local["rmse_m"] else None
        gain = local["mse_m2"]-fixed["mse_m2"]
        if beta is not None:
            assert abs(gain-energy*(2*beta-1)) < 1e-10
    return {"n":len(rows), "locations":sorted({r["location"] for r in rows}),
            "dates":sorted({r["date"] for r in rows}), "groups":len(blocks),
            "groups_improving":improved,"groups_tied":ties, "errors":errors,
            "rmse_difference_m":delta,"relative_rmse_improvement":fraction,
            "mse_saved_m2":gain,"update_energy_m2":energy,"diagnostic_beta":beta}


def evaluate(raw, rules):
    rows, samples = prepare(raw,rules)
    pilot = [r for r in rows if r["season"]=="spring"]
    beta,_ = coefficient(pilot,weights(pilot,rules.equal_seed))
    for r in rows:
        r["calibrated_m"] = None if beta is None else r["peer_m"]+beta*r["update_m"]
    periods = {"later":[r for r in rows if r["season"]!="spring"]}
    periods.update({name:[r for r in rows if r["season"]==name] for name in CAMPAIGNS})
    result={"retained_source_rows":len(samples),"rows_without_group":len(samples)-len(rows),"spring_beta":beta,
            "panels":{p:summarize(rs,rules.equal_seed) for p,rs in periods.items()}}
    return result,rows


def rounded(obj):
    if isinstance(obj,float):
        return round(obj,10)
    if isinstance(obj,dict):
        return {k:rounded(v) for k,v in obj.items()}
    if isinstance(obj,list):
        return [rounded(v) for v in obj]
    return obj


def write_csv(path, rows):
    with path.open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=rows[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rounded(r) for r in rows)


def run(source, destination):
    data=load(source)
    primary,rows=evaluate(data,Rules())
    base=Rules()
    variants={"method_wind_band":replace(base,band=True),"at_least_five":replace(base,minimum=5),
              "fall_2_4_ms":replace(base,fall=2.4),"fall_3_6_ms":replace(base,fall=3.6),
              "pooled_dates":replace(base,pool_dates=True),"equal_release":replace(base,equal_seed=True)}
    later_dates=sorted({r["date"] for r in data if r["season"]!="spring"})
    results={"primary":primary,"variants":{name:evaluate(data,rule)[0] for name,rule in variants.items()},
             "omit_location":{},"omit_later_date":{}}
    for p in sorted({r["location"] for r in data}):
        omitted=evaluate([r for r in data if r["location"]!=p],base)[0]
        results["omit_location"][p]={"spring_beta":omitted["spring_beta"],"later":omitted["panels"]["later"]}
    for day in later_dates:
        omitted=evaluate([r for r in data if r["date"]!=day],base)[0]
        results["omit_later_date"][day]=omitted["panels"]["later"]
    groups=defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    summaries=[]
    for (season,p,h,day),records in sorted(groups.items()):
        wt=weights(records,False)
        predicted=losses(records,wt,"individual_m")
        reference=losses(records,wt,"peer_m")
        summaries.append(dict(season=season,location=p,height_m=h,date=day,n=len(records),
                              mean_wind_ms=mean(r["wind"] for r in records),mean_observed_m=mean(r["landing"] for r in records),
                              individual_rmse_m=predicted["rmse_m"],peer_rmse_m=reference["rmse_m"],
                              squared_loss_saved_m2=reference["mse_m2"]-predicted["mse_m2"]))
    destination.mkdir(parents=True,exist_ok=True)
    write_csv(destination/"predictions.csv",rows)
    write_csv(destination/"groups.csv",summaries)
    (destination/"scores.json").write_text(json.dumps(rounded(results),indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=Path("input/releases.csv"))
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    run(a.input,a.out)
