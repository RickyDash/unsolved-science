"""Score the registered, new-woodland lentisc trial from a seed roster and autumn assessment."""
import argparse
import csv
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean

from analyze import expectation

KEY = ("woodland","habitat","station","seed")
HABITATS = {"tree","fruiting_shrub","other_shrub"}
UNKNOWN = {"","NA","unknown"}


def load(path, fields):
    data = {}
    with path.open(newline="",encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if not set(KEY+fields)<=set(reader.fieldnames or ()):
            raise ValueError(f"Missing columns in {path.name}")
        for row in reader:
            key = tuple(row[x].strip() for x in KEY)
            if any(x in UNKNOWN for x in key) or key in data:
                raise ValueError("Unresolved or duplicate registered identity")
            data[key] = tuple(row[x].strip() for x in fields)
    return data


def trial(roster_file, field_file):
    roster = load(roster_file,("mother",))
    outcome = load(field_file,("emerged","alive_october"))
    if outcome.keys()-roster.keys():
        raise ValueError("Assessment contains unregistered seeds")
    stations,donors = defaultdict(list),defaultdict(set)
    for key,(mother,) in roster.items():
        woodland,habitat,place,_ = key
        if mother in UNKNOWN or habitat not in HABITATS:
            raise ValueError("Unresolved seed donor or habitat")
        donors[woodland].add(mother)
        g,k = outcome.get(key,("",""))
        if g not in UNKNOWN|{"0","1"} or k not in UNKNOWN|{"0","1"} or (g=="0" and k=="1"):
            raise ValueError("Invalid seedling outcome")
        stations[woodland,habitat,place].append(None if g in UNKNOWN or k in UNKNOWN else (int(g),int(k)))
    if len(donors)<3 or any(len(mothers)<10 for mothers in donors.values()):
        raise ValueError("At least three woodlands and ten seed mothers per woodland are required")
    groups = defaultdict(list)
    total = defaultdict(int)
    for (wood,habitat,_),seeds in stations.items():
        if len(seeds)!=9:
            raise ValueError("A registered station does not have nine seeds")
        cell = (wood,habitat)
        total[cell] += 1
        if None not in seeds:
            groups[cell].append((sum(g for g,_ in seeds),sum(k for _,k in seeds)))
    sites = {}
    for wood in sorted(donors):
        occupied = survivors = complete = 0
        expected = Fraction(0)
        for habitat in sorted(HABITATS):
            cell = wood,habitat
            rows = groups[cell]
            if total[cell]<10 or len(rows)<8 or len(rows)*5<total[cell]*4:
                raise ValueError("Too few registered or completely observed stations in a habitat")
            capacities = [g for g,_ in rows]
            k = sum(s for _,s in rows)
            expected += expectation(capacities,k)
            occupied += sum(s>0 for _,s in rows)
            survivors += k
            complete += len(rows)
        if survivors<8 or expected==0:
            raise ValueError("Insufficient surviving recruits in a registered woodland")
        sites[wood] = {"occupied":occupied,"expected":expected,"survivors":survivors,
                       "complete":complete,"registered":sum(total[wood,h] for h in HABITATS),
                       "relative_deficit":1-occupied/expected}
    effect = mean(s["relative_deficit"] for s in sites.values())
    return {"status":"meets_prediction" if effect>=Fraction(1,10) else "falsified",
            "woodlands":sites,"equal_woodland_mean_relative_deficit":effect,"margin":Fraction(1,10)}


def score(roster,observations):
    try:
        return trial(roster,observations)
    except ValueError as error:
        return {"status":"inconclusive","reason":str(error)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("registered_roster",type=Path)
    p.add_argument("assessments",type=Path)
    args=p.parse_args()
    print(json.dumps(score(args.registered_roster,args.assessments),default=float,indent=2))
