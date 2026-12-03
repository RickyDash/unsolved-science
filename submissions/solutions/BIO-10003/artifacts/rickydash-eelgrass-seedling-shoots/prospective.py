"""Score the six-site unique-tag field test of May shoot class and July eelgrass re-detection."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
from fractions import Fraction
import json
from pathlib import Path

AREA_COLUMNS=("site","area","baseline_date")
PLANT_COLUMNS=("site","area","tag","shoots")
SEARCH_COLUMNS=("site","area","survey_date","coverage")
OUTCOME_COLUMNS=("site","tag","status")


def records(path, columns):
    with path.open(encoding="utf-8-sig",newline="") as file:
        reader=csv.DictReader(file)
        if reader.fieldnames is None or sorted(reader.fieldnames)!=sorted(columns):
            raise ValueError(f"Expected columns {', '.join(columns)} in {path.name}")
        for i,row in enumerate(reader,2):
            if None in row or any(not row[k] or not row[k].strip() for k in columns):
                raise ValueError(f"Incomplete row in {path.name} at line {i}")
            yield {k:row[k].strip() for k in columns}


def evaluate(areas, plants, searches, outcomes):
    baselines={}
    for row in areas:
        key=row["site"],row["area"]
        day=date.fromisoformat(row["baseline_date"])
        if key in baselines or day.month!=5:
            raise ValueError("Duplicate registered area or baseline census outside May")
        baselines[key]=day
    sites={s for s,_ in baselines}
    if len(sites)<6:
        raise ValueError("At least six other registered sites are required")
    enrolled={}
    counts=Counter()
    for row in plants:
        key=row["site"],row["tag"]
        if (row["site"],row["area"]) not in baselines or key in enrolled:
            raise ValueError("Unknown search area or duplicate plant tag at a site")
        if not row["shoots"].isdigit() or int(row["shoots"])<1:
            raise ValueError("Every enrolled plant needs a positive whole May shoot count")
        group="multi" if int(row["shoots"])>1 else "single"
        enrolled[key]=group
        counts[row["site"],group]+=1
    for site in sites:
        if min(counts[site,"multi"],counts[site,"single"])<10:
            raise ValueError("Every registered site needs at least ten plants in each May group")
    finished=set()
    for row in searches:
        key=row["site"],row["area"]
        if key not in baselines or key in finished:
            raise ValueError("Unregistered or duplicate terminal area search")
        end=date.fromisoformat(row["survey_date"])
        age=(end-baselines[key]).days
        if row["coverage"]!="complete" or end.month!=7 or not 42<=age<=80:
            raise ValueError("A registered search was incomplete or outside the July window")
        finished.add(key)
    if finished!=set(baselines):
        raise ValueError("A registered area lacks a terminal search")
    detected=Counter()
    observed=set()
    for row in outcomes:
        key=row["site"],row["tag"]
        if key not in enrolled or key in observed:
            raise ValueError("Unregistered or duplicate terminal plant record")
        if row["status"] not in ("redetected","not_redetected"):
            raise ValueError("At least one terminal status is unresolved")
        observed.add(key)
        detected[key[0],enrolled[key]]+=row["status"]=="redetected"
    if observed!=set(enrolled):
        raise ValueError("A registered individual lacks a terminal status")
    local={}
    differences=[]
    for site in sorted(sites):
        multi=Fraction(detected[site,"multi"],counts[site,"multi"])
        single=Fraction(detected[site,"single"],counts[site,"single"])
        difference=100*(multi-single)
        differences.append(difference)
        local[site]={"multi":counts[site,"multi"],"single":counts[site,"single"],
                     "multi_redetected":detected[site,"multi"],"single_redetected":detected[site,"single"],
                     "difference_pp":float(difference)}
    overall=sum(differences)/len(differences)
    return {"outcome":"met" if overall>=10 else "falsified","equal_site_difference_pp":float(overall),
            "registered_sites":len(sites),"registered_plants":len(enrolled),"sites":local}


def score(areas,plants,searches,outcomes):
    try:
        return evaluate(areas,plants,searches,outcomes)
    except (ValueError,KeyError) as error:
        return {"outcome":"inconclusive","reason":str(error)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for f in ("areas","plants","searches","outcomes"):
        parser.add_argument(f,type=Path)
    args=parser.parse_args()
    result=score(records(args.areas,AREA_COLUMNS), records(args.plants,PLANT_COLUMNS),
                 records(args.searches,SEARCH_COLUMNS),records(args.outcomes,OUTCOME_COLUMNS))
    print(json.dumps(result,indent=2,allow_nan=False))
