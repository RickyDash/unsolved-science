"""Bound July re-detection differences from May eelgrass shoot counts without row-order links."""

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from statistics import mean

SOURCE = "bae201c4c6986232e6b851500d217d06bdc69b194bc5c08575852fb9358d18ac"
GROUPS = ("multi", "single", "other")
PANELS = (
    ("july_cell", "July", "cell", False),
    ("july_quadrant", "July", "quadrant", False),
    ("july_location", "July", "location", False),
    ("july_singleton_cells", "July", "cell", True),
    ("june_cell", "June", "cell", False),
    ("august_cell", "August", "cell", False),
)


def read_source(path):
    data = path.read_bytes()
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    if sha256(data).hexdigest() != SOURCE:
        raise ValueError("Unexpected version of the field ledger")
    with io.StringIO(data.decode("utf-8-sig"), newline="") as file:
        visits = list(csv.DictReader(file))
    for row in visits:
        if row["Month"] not in ("May","June","July","August"):
            continue
        if (not row["Location"] or row["Quadrant"] not in ("1","2","3","4")
                or not re.fullmatch(r"\d+(?:-\d+)?",row["Seedling.Cell"])
                or row["Presence/Absence"] not in ("Present","Absent")):
            raise ValueError(f"Unrecognized visit record at {row['Location']}")
    return visits


def baseline_group(row):
    if row["Presence/Absence"] != "Present" or row["Seedling.Shoot.Num"] in ("", "NA"):
        return "other"
    count = int(row["Seedling.Shoot.Num"])
    if count < 1:
        raise ValueError("Present seedling has an invalid recorded shoot count")
    return "single" if count == 1 else "multi"


def blocks(visits, month, resolution):
    fields = {"cell":("Quadrant","Seedling.Cell"), "quadrant":("Quadrant",), "location":()}[resolution]
    before, after = defaultdict(Counter), defaultdict(Counter)
    for row in visits:
        key = (row["Location"], *(row[k] for k in fields))
        if row["Month"] == "May":
            before[key][baseline_group(row)] += 1
        elif row["Month"] == month:
            after[key][row["Presence/Absence"]] += 1
    if set(before) != set(after):
        raise ValueError(f"Roster keys differ between May and {month} at the {resolution} level")
    for key, initial in before.items():
        if initial.total() != after[key].total():
            raise ValueError(f"Roster sizes differ at {key} between May and {month}")
    return before, after


def allocate(groups, detections, priority):
    allocated = dict.fromkeys(GROUPS,0)
    for group in priority:
        n = min(groups[group], detections)
        allocated[group] = n
        detections -= n
    if detections:
        raise ValueError("More positive outcomes than assignable records")
    return allocated


def site_score(allocations, counts):
    return 100 * (Fraction(allocations["multi"],counts["multi"]) -
                  Fraction(allocations["single"],counts["single"]))


def panel(visits, name, month, resolution, singletons):
    before, after = blocks(visits, month, resolution)
    locations = sorted({k[0] for k in before})
    strata, sites, bounds = [], [], {}
    for loc in locations:
        keys = sorted(k for k in before if k[0] == loc and (not singletons or before[k].total()==1))
        counts = Counter()
        low_alloc, high_alloc = Counter(), Counter()
        kept_detections = 0
        for key in keys:
            group = before[key]
            positive = after[key]["Present"]
            kept_detections += positive
            counts.update(group)
            low = allocate(group, positive, ("single","other","multi"))
            high = allocate(group, positive, ("multi","other","single"))
            low_alloc.update(low)
            high_alloc.update(high)
            strata.append({"panel":name,"location":loc,"quadrant":key[1] if len(key)>1 else "",
                           "cell":key[2] if len(key)>2 else "",
                           **{g:group[g] for g in GROUPS},"endpoint_present":positive,
                           **{"lower_"+g:low[g] for g in GROUPS},
                           **{"upper_"+g:high[g] for g in GROUPS}})
        eligible = counts["multi"]>0 and counts["single"]>0
        low = high = None
        if eligible:
            low = site_score(low_alloc, counts)
            high = site_score(high_alloc, counts)
            bounds[loc] = low, high
        sites.append({"panel":name,"location":loc,"eligible":int(eligible),"strata":len(keys),
                      "shared_strata":sum(before[k].total()>1 for k in keys),"roster_rows":counts.total(),
                      **{g:counts[g] for g in GROUPS},"endpoint_present":kept_detections,
                      **{"lower_"+g:low_alloc[g] for g in GROUPS},
                      **{"upper_"+g:high_alloc[g] for g in GROUPS},
                      "lower_pp":None if low is None else float(low),
                      "upper_pp":None if high is None else float(high)})
    if not bounds:
        raise ValueError(f"No site has both May classes for {name}")
    lower,upper = zip(*bounds.values(),strict=True)
    eligible_rows=[row for row in sites if row["eligible"]]
    overall={"month":month,"matching":resolution,"singleton_cells_only":singletons,
             "eligible_locations":list(bounds), "omitted_locations":[s for s in locations if s not in bounds],
             **{k:sum(row[k] for row in eligible_rows)
                for k in ("roster_rows","strata","shared_strata","multi","single","other","endpoint_present")},
             "lower_pp":float(mean(lower)),"upper_pp":float(mean(upper))}
    if name=="july_cell":
        overall["leave_one_location_out"]={}
        for loc in bounds:
            remain=[pair for k,pair in bounds.items() if k!=loc]
            if remain:
                low, high = zip(*remain,strict=True)
                overall["leave_one_location_out"][loc] = {"lower_pp":float(mean(low)), "upper_pp":float(mean(high))}
    return overall, sites, strata


def save_csv(path, rows):
    with path.open("w",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(path, output):
    visits=read_source(path)
    output.mkdir(parents=True,exist_ok=True)
    sites, strata = [], []
    results={"source_rows":len(visits), "may_roster_rows":sum(r["Month"]=="May" for r in visits), "panels":{}}
    for spec in PANELS:
        overall, local, groups = panel(visits,*spec)
        results["panels"][spec[0]]=overall
        sites.extend(local)
        strata.extend(groups)
    save_csv(output/"location_bounds.csv",sites)
    save_csv(output/"assignment_bounds.csv",strata)
    (output/"bounds.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    print(json.dumps(analyze(args.ledger,args.output)["panels"]["july_cell"],indent=2))
