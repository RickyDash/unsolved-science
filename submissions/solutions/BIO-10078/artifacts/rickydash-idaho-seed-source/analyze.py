"""Test a fixed 95 m mean seed-tree distance rule on later spring-centered conifer belts."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import mean, median

BINS = ("0_10","10_20","20_30","30_40")
SPECIES = ("PICO","PIEN","PIPO","PSME")
PUBLISHED = {"PICO":261,"PIEN":7,"PIPO":34,"PSME":521}


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def only(series):
    items = set(series)
    if len(items) != 1:
        raise ValueError(f"Expected one value within a sampling unit: {items}")
    return items.pop()


def rebuild(folder):
    sites = {s["Spring_Name"]:s for s in read(folder/"sites.csv")}
    groups = defaultdict(list)
    for row in read(folder/"transects.csv"):
        groups[(row["Spring_Name"],row["Transect_ID"])].append(row)
    if set(sites) != {k[0] for k in groups}:
        raise ValueError("Unmatched spring records")
    belts = []
    totals = Counter()
    for (spring,belt),rows in sorted(groups.items()):
        site = sites[spring]
        year = int(site["Fire_Year"])
        if int(site["Years_Since_Fire"]) != 2023-year:
            raise ValueError("Year and elapsed-time labels do not correspond")
        dist = only(r["Average_dist_to_live_tree"] for r in rows)
        width = float(only(r["Transect_width_m"] for r in rows))
        subgroups = defaultdict(list)
        for r in rows:
            subgroups[r["Distance_range_m"]].append(r)
        if set(subgroups) != set(BINS):
            raise ValueError(f"Incomplete belt at {spring} {belt}")
        overall = Counter()
        areas = []
        segments = {}
        for segment in BINS:
            obs = subgroups[segment]
            area = float(only(r["Area_m2"] for r in obs))
            if area<=0 or area != 10*width:
                raise ValueError("Inconsistent bin area and width")
            areas.append(area)
            ns = Counter()
            for r in obs:
                count = int(r["Count"])
                if count<0 or r["Species"] not in SPECIES:
                    raise ValueError("Unexpected species or count")
                ns[r["Species"]] += count
            segments[segment] = sum(ns.values())
            overall.update(ns)
        field_high = site["Burn_Severity"].strip().lower()=="high"
        if field_high:
            totals.update(overall)
        area_m2 = sum(areas)
        n = sum(overall.values())
        later_label = year in (1988,2006)
        diamond = "diamond" in site["Fire_Names"].lower() or bool(site["sev_2000"].strip())
        primary = field_high and later_label and not diamond
        belts.append(dict(spring=spring,belt=belt,fire_names=site["Fire_Names"],fire_year=year,
                     years_since_label=2023-year,fire_sequence=site["Severity_sequence"],
                     severity_1988=site["sev_1988"],severity_2000=site["sev_2000"],severity_2006=site["sev_2006"],
                     field_high=field_high,non2000_year=field_high and later_label,primary=primary,
                     distance_m=None if dist.strip() in ("","NA") else float(dist),width_m=width,area_m2=area_m2,
                     stems=n,occupied=int(n>0),density_ha=10000*n/area_m2,
                     **{s:overall[s] for s in SPECIES},**{"n_"+k:v for k,v in segments.items()}))
    assert dict(totals)==PUBLISHED
    assert len({r["spring"] for r in belts if r["field_high"]})==27 and sum(totals.values())==823
    return belts


def fraction(a,b):
    return a/b if b else None


def center(values,op=mean):
    return op(values) if values else None


def groups(rows, key):
    out = defaultdict(list)
    for r in rows:
        out[r[key]].append(r)
    return dict(sorted(out.items()))


def conditions(rows, cutoff, impute):
    scored = []
    for r in rows:
        d = r["distance_m"]
        if d is None and not impute:
            continue
        far = (500 if d is None else d)>cutoff
        scored.append(dict(r,far=far,correct=int((not far)==bool(r["occupied"]))))
    return scored


def assess(rows):
    far = [r for r in rows if r["far"]]
    near = [r for r in rows if not r["far"]]
    fp = sum(1-r["occupied"] for r in near)
    tp = len(near)-fp
    fn = sum(r["occupied"] for r in far)
    tn = len(far)-fn
    p = fraction(tp,tp+fn)
    n = fraction(tn,tn+fp)
    springs = groups(rows,"spring")
    distant_springs = groups(far,"spring")
    accuracy = fraction(tp+tn,len(rows))
    always = fraction(tp+fn,len(rows))
    heldout = []
    matched_density = {}
    for s,rs in springs.items():
        train = [mean(r["occupied"] for r in sub) for other,sub in springs.items() if other!=s]
        if train:
            prediction = mean(train)>=.5
            heldout.extend(r["occupied"]==prediction for r in rs)
        a = [r["density_ha"] for r in rs if not r["far"]]
        b = [r["density_ha"] for r in rs if r["far"]]
        if a and b:
            matched_density[s] = mean(a)-mean(b)
    ref_accuracy = center(heldout)
    paired = Counter()
    for r in far:
        ends = (r["n_0_10"]>0,r["n_30_40"]>0)
        paired[{(True,True):"both",(True,False):"margin_only",(False,True):"outer_only",(False,False):"neither"}[ends]]+=1
    details = {}
    for k,group in (("near",near),("far",far)):
        areas = [r["area_m2"] for r in group]
        dens = [r["density_ha"] for r in group]
        details[k]={"belts":len(group),"occupied":sum(r["occupied"] for r in group),
                    "density_mean_ha":center(dens),"density_median_ha":center(dens,median),
                    "min_area_m2":min(areas,default=None),"max_area_m2":max(areas,default=None),
                    "occupied_excluding_lodgepole":sum(r["stems"]>r["PICO"] for r in group)}
    return {"belts":len(rows),"springs":len(springs),"near":details["near"],"far":details["far"],
            "matrix":{"true_present":tp,"false_present":fp,"false_empty":fn,"true_empty":tn},
            "far_occupied_fraction":fraction(fn,len(far)),"accuracy":accuracy,"sensitivity":p,"specificity":n,
            "balanced_accuracy":mean([p,n]) if p is not None and n is not None else None,
            "always_present_accuracy":always,"leave_spring_out_majority_accuracy":ref_accuracy,
            "accuracy_minus_always_present":accuracy-always if accuracy is not None else None,
            "accuracy_minus_heldout_majority":accuracy-ref_accuracy if ref_accuracy is not None else None,
            "spring_weighted_accuracy":center([mean(r["correct"] for r in sub) for sub in springs.values()]),
            "spring_weighted_far_occupancy":center([mean(r["occupied"] for r in sub) for sub in distant_springs.values()]),
            "springs_with_far":len(distant_springs),"n_imputed":sum(r["distance_m"] is None for r in rows),
            "paired_segment_occupancy":{k:paired[k] for k in ("both","margin_only","outer_only","neither")},
            "matched_spring_density_difference":matched_density,"mean_matched_density_difference":center(list(matched_density.values()))}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,default=Path("input"))
    p.add_argument("--out",type=Path,default=Path("results"))
    args=p.parse_args()
    belts=rebuild(args.input)
    primary=[r for r in belts if r["primary"]]
    measured=conditions(primary,95,False)
    widths=Counter(r["width_m"] for r in measured)
    modal=min(widths,key=lambda w:(-widths[w],w))
    high=[r for r in belts if r["field_high"]]
    cases={
        "primary":measured,
        "year_labels_with_ambiguous_site":conditions([r for r in belts if r["non2000_year"]],95,False),
        "all_high_measured":conditions(high,95,False),
        "all_high_with_no_visible_tree_as_far":conditions(high,95,True),
        "all_high_below_500":conditions([r for r in high if r["distance_m"] is not None and r["distance_m"]<500],95,False),
        "kemp_area_range":[r for r in measured if 60<=r["area_m2"]<=600],
        "primary_modal_width":[r for r in measured if r["width_m"]==modal],
        "threshold_75":conditions(primary,75,False),"threshold_115":conditions(primary,115,False),
    }
    report={"cases":{k:assess(val) for k,val in cases.items()},"modal_width_m":modal,
            "source_reconciliation":{"all_springs":len({r["spring"] for r in belts}),"all_belts":len(belts),
                 "field_high_springs":len({r["spring"] for r in high}),"field_high_belts":len(high),
                 "field_high_stems_by_species":{s:sum(r[s] for r in high) for s in SPECIES}},
            "fire_labels":{str(year):assess(rs) for year,rs in groups(measured,"fire_year").items()},
            "omit_one_spring":{s:assess([r for r in measured if r["spring"]!=s]) for s in groups(measured,"spring")}}
    args.out.mkdir(parents=True,exist_ok=True)
    with (args.out/"belts.csv").open("w",newline="") as f:
        out=csv.DictWriter(f,belts[0].keys(),lineterminator="\n")
        out.writeheader()
        out.writerows(belts)
    (args.out/"results.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    p=report["cases"]["primary"]
    print("primary",p["belts"],p["springs"],p["matrix"],p["accuracy"],p["always_present_accuracy"],p["paired_segment_occupancy"])


if __name__=="__main__":
    main()
