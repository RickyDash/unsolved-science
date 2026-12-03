"""Exact station occupancy conditional on seedling emergence and survivor counts."""
import argparse
import csv
import gzip
import hashlib
import io
import itertools
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from math import comb, prod
from pathlib import Path

GARR = "Garrapilos 2014-15"
EL = {"2018-19":("2019-06-03","2019-10-23"), "2019-20":("2020-03-17","2020-10-14")}
FILES = {"sowing_experiment_pistacia.csv":"edaea6f8e167568e03df8b5598863adb544d609a3fbcd897e9d354cd2f5abded",
         "quintero-seedling_emergence.csv":"e9c7976d067139ae0e811e7b73c49425899f63064879808f4961503e4aceae56"}
TIMES = ("early","late","unknown")
STAGES = {"post_emergence":("emerged","alive"), "emergence":("sown","emerged"),
          "all_sown_to_autumn":("sown","alive")}


@dataclass(frozen=True)
class Station:
    period: str
    habitat: str
    label: str
    sown: int
    emerged: int
    alive: int
    timed: dict


def read_csv(folder, name, delimiter):
    path = folder/name
    data = path.read_bytes() if path.exists() else gzip.decompress((folder/(name+".gz")).read_bytes())
    if hashlib.sha256(data).hexdigest() != FILES[name]:
        raise ValueError(f"Unexpected data release for {name}")
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""),delimiter=delimiter))


def station(key, seeds):
    # Seeds are (emerged, alive, days to emergence). Empty time is a separate category.
    timed = {t:[0,0] for t in TIMES}
    for emerged,alive,days in seeds:
        if alive > emerged or emerged not in (0,1) or alive not in (0,1):
            raise ValueError(f"Inconsistent seed history at {key}")
        if emerged:
            time = "unknown" if days is None else ("early" if days<=84 else "late")
            timed[time][0] += 1
            timed[time][1] += alive
    return Station(*key,len(seeds),sum(g for g,_,_ in seeds),sum(k for _,k,_ in seeds),timed)


def garrapilos(folder):
    records = read_csv(folder,"sowing_experiment_pistacia.csv",";")
    groups = defaultdict(list)
    for r in records:
        groups[r["period"],r["mh_type"],r["code_station"]].append(r)
    retained = []
    excluded = []
    partial = []
    for key,rows in sorted(groups.items()):
        if {int(r["seed"]) for r in rows} != set(range(1,10)) or len(rows)!=9:
            raise ValueError(f"Incomplete planting roster at {key}")
        flags = {r["disturbed"] for r in rows}
        if flags == {"yes"}:
            excluded.append([*key,"disturbed"])
            continue
        if flags != {"no"}:
            raise ValueError(f"Conflicting disturbance flags at {key}")
        known = []
        unknown = 0
        for r in rows:
            if r["Gfinal"] == "NA":
                if r["Surv"]!="NA":
                    raise ValueError(f"Survival with unknown emergence at {key}")
                unknown += 1
                continue
            g = int(r["Gfinal"])
            if g==0 and r["Surv"] not in ("NA","0"):
                raise ValueError(f"Living seedling without emergence at {key}")
            k = int(r["Surv"]) if g else 0
            days = None if r["Gtime"]=="NA" else 7*int(r["Gtime"])
            known.append((g,k,days))
        if unknown:
            partial.append((key,known,unknown))
            excluded.append([*key,"unrecorded emergence"])
        else:
            retained.append(station(key,known))
    return retained,excluded,partial,len(records)


def el_puntal(folder):
    records = read_csv(folder,"quintero-seedling_emergence.csv",",")
    reports = {}
    for season,(spring,october) in EL.items():
        by_census = {}
        for day in (spring,october):
            rows = [r for r in records if r["season"]==season and r["revision_date"]==day]
            by_census[day] = {r["seed_id"]:r for r in rows}
            if len(by_census[day])!=len(rows):
                raise ValueError(f"Repeated seed ID on {day}")
        start,end = by_census[spring],by_census[october]
        if start.keys()!=end.keys():
            raise ValueError(f"Inconsistent census roster in {season}")
        groups = defaultdict(list)
        for ident, r in end.items():
            pre = start[ident]
            fields = ("mh","germin_station","seed_position","emerged_status","sowing_date")
            if any(r[k]!=pre[k] for k in fields):
                raise ValueError(f"Unmatched emergence census for {ident}")
            groups[season,r["mh"],r["germin_station"]].append(r)
        retained,excluded = [],[]
        for key,rows in sorted(groups.items()):
            if len(rows)!=16 or len({r["seed_position"] for r in rows})!=16:
                raise ValueError(f"Incomplete seed positions at {key}")
            if any(r["alive"]=="censored" for r in rows):
                excluded.append([*key,"censored October census"])
                continue
            seeds = []
            for r in rows:
                g,k = int(r["emerged_status"]),int(r["alive"])
                days = None
                if g and r["emergence_date"] not in ("NA",""):
                    days = (date.fromisoformat(r["emergence_date"])-date.fromisoformat(r["sowing_date"])).days
                seeds.append((g,k,days))
            retained.append(station(key,seeds))
        reports["El Puntal "+season] = (retained,excluded)
    return reports,len(records)


def conditional_law(capacities, k):
    # Coefficients index the number of labels selected and the occupied stations.
    coeff = {(0,0):1}
    for capacity in capacities:
        new = defaultdict(int)
        for (used,occupied),weight in coeff.items():
            for take in range(min(capacity,k-used)+1):
                new[used+take,occupied+int(take>0)] += weight*comb(capacity,take)
        coeff = new
    law = {o:w for (n,o),w in coeff.items() if n==k}
    denominator = comb(sum(capacities),k)
    if sum(law.values())!=denominator:
        raise ArithmeticError("Reference distribution lost allocation weight")
    return law


def expectation(capacities, k):
    total = sum(capacities)
    return sum((1-Fraction(comb(total-n,k),comb(total,k)) for n in capacities),Fraction(0))


def summarize(stations, stage):
    cap_name,succ_name = STAGES[stage]
    strata = defaultdict(list)
    for s in stations:
        strata[s.period,s.habitat].append(s)
    law = {0:1}
    expected = Fraction(0)
    observed = total_capacity = total_success = 0
    details = {}
    for key,group in sorted(strata.items()):
        caps = [getattr(s,cap_name) for s in group]
        counts = [getattr(s,succ_name) for s in group]
        k = sum(counts)
        obs = sum(c>0 for c in counts)
        e = expectation(caps,k)
        local = conditional_law(caps,k)
        combined = defaultdict(int)
        for left,wl in law.items():
            for right,wr in local.items():
                combined[left+right] += wl*wr
        law = combined
        details[" / ".join(key)] = {"stations":len(group),"capacity":sum(caps),"successes":k,
                                    "occupied":obs,"expected":e}
        total_capacity += sum(caps)
        total_success += k
        observed += obs
        expected += e
    denom = sum(law.values())
    mean = Fraction(sum(o*w for o,w in law.items()),denom)
    if mean != expected:
        raise ArithmeticError("Reference mean differs from hypergeometric expectation")
    cumulative = 0
    limits = []
    levels = [Fraction(1,40),Fraction(39,40)]
    for o,w in sorted(law.items()):
        cumulative += w
        while levels and cumulative>=levels[0]*denom:
            limits.append(o)
            levels.pop(0)
    difference = expected-observed
    return {"stations":len(stations),"capacity":total_capacity,"successes":total_success,"occupied":observed,
            "expected":expected,"deficit_count":difference,"deficit_per_100_stations":100*difference/len(stations),
            "relative_deficit":difference/expected if expected else None,
            "lower_tail":Fraction(sum(w for o,w in law.items() if o<=observed),denom),
            "reference_95":limits,"strata":details,
            "probability":{str(o):Fraction(w,denom) for o,w in sorted(law.items())}}


def time_conditioned(stations):
    groups = defaultdict(list)
    for s in stations:
        groups[s.period,s.habitat].append(s)
    expected = Fraction(0)
    for group in groups.values():
        totals = {t:(sum(s.timed[t][0] for s in group),sum(s.timed[t][1] for s in group)) for t in TIMES}
        for s in group:
            no_survival = prod(Fraction(comb(n-s.timed[t][0],k),comb(n,k)) for t,(n,k) in totals.items())
            expected += 1-no_survival
    obs = sum(s.alive>0 for s in stations)
    return {"occupied":obs,"expected":expected,"relative_deficit":1-obs/expected if expected else None,
            "unknown_time_germinants":sum(s.timed["unknown"][0] for s in stations)}


def output_json(path, obj):
    def real(v):
        if isinstance(v,Fraction):
            return float(v)
        raise TypeError(type(v))
    path.write_text(json.dumps(obj,default=real,indent=2,allow_nan=False)+"\n")


def analyze(folder, out):
    garr,exclusions,partial,n1 = garrapilos(folder)
    studies,n2 = el_puntal(folder)
    studies = {GARR:(garr,exclusions),**studies}
    result = {"input_rows":{"Garrapilos":n1,"El Puntal":n2},"cohorts":{}}
    table = []
    for name,(retained,excluded) in studies.items():
        stages = {stage:summarize(retained,stage) for stage in STAGES}
        primary = stages["post_emergence"]
        obs = primary["occupied"]
        result["cohorts"][name] = {"complete":len(retained),"excluded":len(excluded),
            "sown_stations":len(retained)+len(excluded),"excluded_reasons":dict(Counter(r[-1] for r in excluded)),
            "all_station_occupancy_bounds":[obs,obs+len(excluded)],"stages":stages,
            "time_conditioned":time_conditioned(retained)}
        for s in retained:
            table.append([name,s.period,s.habitat,s.label,s.sown,s.emerged,s.alive,
                          *(x for t in TIMES for x in s.timed[t])])
    periods = sorted({s.period for s in garr})
    result["garrapilos_by_period"] = {p:summarize([s for s in garr if s.period==p],"post_emergence") for p in periods}
    if len(partial)!=1 or partial[0][2]!=2:
        raise ValueError("Unexpected missingness at intact stations")
    key,known,n = partial[0]
    completions = []
    for labels in itertools.product(((0,0),(1,0),(1,1)),repeat=n):
        s = station(key,known+[(g,k,None) for g,k in labels])
        score = summarize(garr+[s],"post_emergence")
        completions.append({"completion":labels,**{k:score[k] for k in ("occupied","expected","relative_deficit")}})
    result["partial_station_completions"] = completions
    out.mkdir(parents=True,exist_ok=True)
    output_json(out/"occupancy.json",result)
    with (out/"stations.csv").open("w",newline="") as stream:
        writer = csv.writer(stream,lineterminator="\n")
        writer.writerow(["cohort","period","habitat","station","sown","emerged","alive",
                         *[t+"_"+k for t in TIMES for k in ("emerged","alive")]])
        writer.writerows(table)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    analyze(args.input,args.output)
