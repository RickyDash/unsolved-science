"""Test next-survey loss at two initially occupied, fixed Tampa Bay field marks."""
import argparse
from collections import defaultdict
import csv
from datetime import date
import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from statistics import mean


def records(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_rows(path, rows):
    if not rows:
        raise ValueError(f"No rows for {path.name}")
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def distance(a, b):
    lat1, lat2 = radians(float(a["lat"])), radians(float(b["lat"]))
    dy = lat2 - lat1
    dx = radians(float(b["lon"]) - float(a["lon"]))
    h = sin(dy/2)**2 + cos(lat1)*cos(lat2)*sin(dx/2)**2
    return 6371.0088 * 2 * asin(sqrt(min(1,h)))


def match_stations(folder):
    points = records(folder/"transects.csv")
    stations = records(folder/"stations.csv")
    targets = {r["segment"] for r in records(folder/"targets.csv")}
    output = {}
    for point in points:
        segment = point["segment"]
        if segment not in targets:
            continue
        km, station = min((distance(point,s),int(s["station"])) for s in stations if s["segment"] == segment)
        output[point["transect"]] = {"segment":segment,"station":station,"distance_km":km}
    return output


def annual_water(folder):
    targets = {r["segment"]:(float(r["target_per_m"]),float(r["secchi_constant"]))
               for r in records(folder/"targets.csv")}
    groups = defaultdict(list)
    for r in records(folder/"water-months.csv"):
        if r["mean_secchi_m"]:
            groups[(r["segment"],int(r["station"]),int(r["year"]))].append((int(r["month"]),float(r["mean_secchi_m"])))
    result = {}
    for (segment, station, year), months in groups.items():
        assert len(set(m for m,_ in months)) == len(months)
        annual = mean(v for _,v in months)
        threshold, constant = targets[segment]
        kd = constant/annual
        result[station,year] = {"months":len(months),"quarters":len({(m-1)//3 for m,_ in months}),
                              "mean_secchi_m":annual,"attenuation_per_m":kd,"target_per_m":threshold,
                              "water_class":"attained" if kd < threshold else "failed"}
    return result


def annual_visits(folder):
    groups = defaultdict(dict)
    for r in records(folder/"field-marks.csv"):
        mark = int(r["mark_m"])
        day = date.fromisoformat(r["date"])
        marks = groups[r["transect"],day]
        if mark in marks:
            raise ValueError("Duplicate transect/date/meter mark")
        marks[mark] = r["status"]
    candidates = defaultdict(list)
    for (transect, day),marks in groups.items():
        candidates[transect,day.year].append((day,marks))
    return {k:min(v, key=lambda t:(-sum(s != "unknown" for s in t[1].values()),t[0])) for k,v in candidates.items()}


def loss(status):
    return {"present":0, "absent":1, "unknown":None}[status]


def transitions(visits, matches, annual, first_year, last_year, spacing=50):
    data = []
    for (tr, year),(day,marks) in sorted(visits.items()):
        if not first_year <= year <= last_year or tr not in matches:
            continue
        m = matches[tr]
        w = annual.get((m["station"],year))
        occupied = [p for p,s in marks.items() if s == "present"]
        if not w or not occupied:
            continue
        outer = max(occupied)
        inner = outer-spacing
        if marks.get(inner) != "present":
            continue
        later = visits.get((tr,year+1))
        next_day, later_marks = later if later else (None,{})
        gap = (next_day-day).days if next_day else None
        if gap is None or not 270 <= gap <= 460:
            later_marks = {}
        data.append({"transect":tr,"baseline_year":year,"baseline_date":day.isoformat(),**m,**w,
                     "outer_mark_m":outer,"inner_mark_m":inner,"spacing_m":spacing,
                     "confirmed_bare_seaward":any(marks.get(p)=="absent" for p in (outer+25,outer+50)),
                     "next_survey":next_day.isoformat() if next_day else None,"revisit_days":gap,
                     "outer_loss":loss(later_marks.get(outer,"unknown")),"inner_loss":loss(later_marks.get(inner,"unknown"))})
    return data


def eligible(data, radius=5, months=8, bracket=False):
    return [r for r in data if r["distance_km"] <= radius and r["months"] >= months and
            r["quarters"] == 4 and (not bracket or r["confirmed_bare_seaward"])]


def grouped(rows):
    groups = defaultdict(lambda:defaultdict(list))
    for r in rows:
        groups[r["transect"]][r["water_class"]].append(r)
    return {tr:g for tr,g in sorted(groups.items()) if {"failed","attained"} == set(g)}


def transect_effects(rows):
    complete = [r for r in rows if r["inner_loss"] is not None and r["outer_loss"] is not None]
    contrasts = []
    for tr,g in grouped(complete).items():
        item = {"transect":tr,"station":g["failed"][0]["station"]}
        for state,observations in g.items():
            item[state+"_n"] = len(observations)
            for position in ("outer","inner"):
                item[state+"_"+position] = mean(r[position+"_loss"] for r in observations)
        item["difference_pp"] = 100*((item["failed_outer"]-item["failed_inner"]) -
                                     (item["attained_outer"]-item["attained_inner"]))
        contrasts.append(item)
    return contrasts


def missing_bounds(rows):
    values = []
    for tr,g in grouped(rows).items():
        limits = {}
        for state,obs in g.items():
            grouped_limits = []
            for r in obs:
                o,i = r["outer_loss"],r["inner_loss"]
                grouped_limits.append(((0 if o is None else o)-(1 if i is None else i),
                                       (1 if o is None else o)-(0 if i is None else i)))
            limits[state] = [mean(pair[j] for pair in grouped_limits) for j in (0,1)]
        values.append((limits["failed"][0]-limits["attained"][1], limits["failed"][1]-limits["attained"][0]))
    return {"transects":len(values), "bounds_pp":[100*mean(v[j] for v in values) for j in (0,1)] if values else None}


def summary(rows):
    effects = transect_effects(rows)
    complete = [r for r in rows if None not in (r["outer_loss"],r["inner_loss"])]
    used = {x["transect"] for x in effects}
    reported = [r for r in complete if r["transect"] in used]
    output = {"eligible":len(rows),"outer_known":sum(r["outer_loss"] is not None for r in rows),
              "inner_known":sum(r["inner_loss"] is not None for r in rows),"both_known":len(complete),
              "eligible_transects":len({r["transect"] for r in rows}),"informative_transects":len(effects),
              "informative_stations":len({x["station"] for x in effects}),
              "informative_years":len({r["baseline_year"] for r in reported}),
              "informative_complete_pairs":len(reported),"equal_transect_contrast_pp":None,
              "outer_only_contrast_pp":None,"missing_outcome_bounds":missing_bounds(rows)}
    if effects:
        output["equal_transect_contrast_pp"] = mean(x["difference_pp"] for x in effects)
        output["outer_only_contrast_pp"] = 100*mean(x["failed_outer"]-x["attained_outer"] for x in effects)
        output["loss_by_class"] = {}
        for state in ("failed","attained"):
            subset = [r for r in reported if r["water_class"] == state]
            output["loss_by_class"][state] = {
                "pairs":len(subset),"outer_loss_pct":100*mean(x[state+"_outer"] for x in effects),
                "inner_loss_pct":100*mean(x[state+"_inner"] for x in effects),
                "outer_only_losses":sum(r["outer_loss"] == 1 and r["inner_loss"] == 0 for r in subset),
                "inner_only_losses":sum(r["outer_loss"] == 0 and r["inner_loss"] == 1 for r in subset),
                "both_lost":sum(r["outer_loss"] == r["inner_loss"] == 1 for r in subset),
                "both_retained":sum(r["outer_loss"] == r["inner_loss"] == 0 for r in subset)}
    return output


def influence(data, key):
    output = {}
    for value in sorted({r[key] for r in data}):
        effects = transect_effects([r for r in data if r[key] != value])
        output[str(value)] = {"transects":len(effects),"contrast_pp":mean(r["difference_pp"] for r in effects) if effects else None}
    return output


def run(folder, out, period):
    first_year,last_year = (2016,2025) if period == "modern" else (2001,2014)
    visits,matches,water = annual_visits(folder),match_stations(folder),annual_water(folder)
    pairs = transitions(visits,matches,water,first_year,last_year)
    primary = eligible(pairs)
    metrics = {
        "primary":summary(primary),"station_within_3km":summary(eligible(pairs,radius=3)),
        "all_12_water_months":summary(eligible(pairs,months=12)),
        "landward_100m":summary(eligible(transitions(visits,matches,water,first_year,last_year,spacing=100))),
        "bare_mark_beyond_outer":summary(eligible(pairs,bracket=True)),
        "omit_water_station":influence(primary,"station"),"omit_baseline_year":influence(primary,"baseline_year"),
        "primary_by_baseline_year":{str(y):sum(r["baseline_year"]==y for r in primary) for y in range(first_year,last_year+1)},
        "panel_flow":{"canonical_visits_including_followup":sum(first_year <= y <= last_year+1 for _,y in visits),"mapped_main_bay_transects":len(matches),
                      "initial_50m_pairs_with_water_before_filters":len(pairs)}}
    out.mkdir(parents=True,exist_ok=True)
    write_rows(out/"registered-pairs.csv",primary)
    write_rows(out/"transect-effects.csv",transect_effects(primary))
    (out/"scores.json").write_text(json.dumps(metrics,indent=2,allow_nan=False)+"\n")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=Path("input"))
    parser.add_argument("--out",type=Path,default=Path("results"))
    parser.add_argument("--period",choices=("modern","earlier"),default="modern")
    args = parser.parse_args()
    run(args.input,args.out,args.period)
