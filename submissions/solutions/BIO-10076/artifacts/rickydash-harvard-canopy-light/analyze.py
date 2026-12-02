"""Score the fixed spring camera threshold against paired above- and below-canopy light."""
import argparse
from collections import defaultdict
import csv
from datetime import date
import gzip
from itertools import combinations
import json
from math import floor, isfinite
from pathlib import Path
from statistics import median

YEARS = range(2015, 2024)
SITES = ("b2", "c2", "c3", "e3", "f2", "f3")
SCENARIOS = {
    "primary": {},
    "gcc50": {"level": 0.50},
    "gcc90": {"level": 0.90},
    "two_days_earlier": {"shift": -2},
    "two_days_later": {"shift": 2},
    "nine_day_light": {"radius": 4},
    "alternate_light_references": {"start": 90, "summer": 185},
    "half_past_light": {"alignment": "half"},
    "hour_average_light": {"alignment": "both"},
}


def source_rows(folder, kind):
    with gzip.open(folder / (kind + ".csv.gz"), "rt", newline="") as stream:
        yield from csv.DictReader(stream)


def number(value):
    try:
        x = float(value)
        return x if isfinite(x) else None
    except (TypeError, ValueError):
        return None


def flagged(value):
    return str(value).strip().lower() in ("1", "1.0", "true", "yes", "y")


def supported_median(series, start, stop, minimum):
    obs = [series[d] for d in range(start, stop + 1) if d in series]
    return median(obs) if len(obs) >= minimum else None


def quantile(values, p):
    values = sorted(values)
    idx = p * (len(values) - 1)
    lo = floor(idx)
    return values[lo] + (idx - lo) * (values[min(lo + 1, len(values) - 1)] - values[lo])


def camera_series(folder):
    values = defaultdict(dict)
    for row in source_rows(folder, "camera"):
        day = date.fromisoformat(row["date"])
        gcc = number(row["gcc_90"])
        if (number(row["image_count"]) or 0) >= 3 and gcc is not None and not any(
            flagged(row[f]) for f in ["snow_flag", "outlierflag_gcc_90"]
        ):
            values[day.year][day.timetuple().tm_yday] = gcc
    smooth = {}
    for year in YEARS:
        smooth[year] = {}
        for day in range(90, 176):
            value = supported_median(values[year], day - 1, day + 1, 2)
            if value is not None:
                smooth[year][day] = value
    return smooth


def green_date(series, level):
    low = supported_median(series, 95, 109, 8)
    spring = [g for d, g in series.items() if 115 <= d <= 170]
    if low is None or len(spring) < 28:
        return None
    amp = quantile(spring, .95) - low
    if amp < .02:
        return None
    threshold = low + level * amp
    return next((d for d in range(110, 166) if min(series.get(d, 0), series.get(d + 1, 0)) >= threshold), None)


def daily_ratios(folder):
    above = {r["datetime"]: number(r["par.29"]) for r in source_rows(folder, "above")}
    under = {r["datetime"]: {s: number(r["par_" + s + "_ave"]) for s in SITES}
             for r in source_rows(folder, "under")}
    totals = defaultdict(lambda: [0.0, 0.0, 0])
    for stamp, top in above.items():
        if stamp[14:16] != "00" or top is None or not 50 <= top <= 2400:
            continue
        dt = date.fromisoformat(stamp[:10])
        day = dt.timetuple().tm_yday
        on = under.get(stamp, {})
        half = under.get(stamp[:14] + "30", {})
        for site in SITES:
            a, b = on.get(site), half.get(site)
            readings = {}
            if a is not None and 0 <= a <= 2400:
                readings["on"] = a
            if b is not None and 0 <= b <= 2400:
                readings["half"] = b
            if len(readings) == 2:
                readings["both"] = (a + b) / 2
            for label, value in readings.items():
                t = totals[(label, dt.year, site, day)]
                t[0] += value
                t[1] += top
                t[2] += 1
    series = defaultdict(dict)
    for (label, year, site, day), (lower, upper, count) in totals.items():
        if count >= 6:
            series[(label, year, site)][day] = lower / upper
    return series


def evaluate(green, light, *, level=.75, shift=0, radius=2, start=95, summer=180, alignment="on"):
    results = []
    for year in YEARS:
        trigger = green_date(green[year], level)
        for site in SITES:
            daily = light.get((alignment, year, site), {})
            base = supported_median(daily, start, start + 14, 8)
            leaf = supported_median(daily, summer, summer + 24, 13)
            event = None if trigger is None else trigger + shift
            at = None if event is None else supported_median(daily, event-radius, event+radius, radius+1)
            row = dict(year=year, plot=site, camera_doy=event, spring_T=base, event_T=at, summer_T=leaf,
                       remaining=None, light90_doy=None, lag_days=None, status="eligible")
            if event is None:
                row["status"] = "camera coverage or threshold"
            elif base is None or leaf is None:
                row["status"] = "light reference coverage"
            elif base - leaf <= .05:
                row["status"] = "light decline <= 0.05"
            elif at is None:
                row["status"] = "event light coverage"
            else:
                row["remaining"] = (at - leaf) / (base - leaf)
                near = set()
                for d in range(110, 180):
                    value = supported_median(daily, d-2, d+2, 3)
                    if value is not None and (value-leaf)/(base-leaf) <= .10:
                        near.add(d)
                first = next((d for d in sorted(near) if d+1 in near and d+2 in near), None)
                if first is not None:
                    row["light90_doy"] = first
                    row["lag_days"] = first - event
            results.append(row)
    return results


def med(values):
    return median(values) if values else None


def comparisons(rows, group):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r[group]].append(r["remaining"])
    return {str(key): median([abs(a-b) for a,b in combinations(values, 2)])
            for key, values in sorted(grouped.items()) if len(values) >= 2}


def summarize(rows):
    eligible = [r for r in rows if r["status"] == "eligible"]
    annual = {}
    for year in YEARS:
        sub = [r for r in eligible if r["year"] == year]
        if sub:
            annual[str(year)] = {"plots":len(sub), "camera_doy":sub[0]["camera_doy"],
                                 "median_remaining":median([r["remaining"] for r in sub]),
                                 "near_summer":sum(r["remaining"] <= .10 for r in sub),
                                 "median_lag_days":med([r["lag_days"] for r in sub if r["lag_days"] is not None])}
    within = comparisons(eligible, "year")
    between = comparisons(eligible, "plot")
    central = [a["median_remaining"] for a in annual.values()]
    lags = [a["median_lag_days"] for a in annual.values() if a["median_lag_days"] is not None]
    return {"eligible":len(eligible), "years":len(annual), "plots":len({r["plot"] for r in eligible}),
            "median_annual_remaining":med(central), "min_annual_remaining":min(central, default=None),
            "max_annual_remaining":max(central, default=None),
            "near_summer_count":sum(r["remaining"]<=.10 for r in eligible),
            "lag_count":sum(r["lag_days"] is not None for r in eligible), "median_annual_lag_days":med(lags),
            "within_year_pair_difference":med(list(within.values())), "within_plot_pair_difference":med(list(between.values())),
            "pair_differences_by_year":within, "pair_differences_by_plot":between, "annual":annual}


def balanced_panel(rows):
    present = {(r["year"], r["plot"]) for r in rows if r["status"]=="eligible"}
    choices = []
    for n in range(2,len(SITES)+1):
        for sites in combinations(SITES,n):
            years = [y for y in YEARS if all((y,s) in present for s in sites)]
            if len(years)>=3:
                choices.append((-len(years)*n,-len(years),sites,years))
    if not choices:
        return None
    _,_,sites,years = min(choices)
    kept = [r for r in rows if r["plot"] in sites and r["year"] in years]
    return {"selected_plots":list(sites),"selected_years":years,"results":summarize(kept)}


def diagnostics(rows):
    eligible = [r for r in rows if r["status"] == "eligible"]
    years = sorted({r["year"] for r in eligible})
    levels = {}
    for key in ("spring_T", "event_T", "summer_T", "event_minus_summer"):
        yearly = []
        for year in years:
            part = [r for r in eligible if r["year"] == year]
            obs = [r["event_T"] - r["summer_T"] if key == "event_minus_summer" else r[key] for r in part]
            yearly.append(median(obs))
        levels[key] = med(yearly)
    return {
        "annual_median_transmission": levels,
        "counts_at_tolerances": {str(t):sum(r["remaining"] <= t for r in eligible) for t in (.10,.15,.20)},
        "minimum_remaining": min((r["remaining"] for r in eligible), default=None),
        "maximum_remaining": max((r["remaining"] for r in eligible), default=None),
        "leave_one_year_out": {str(year): med([median([r["remaining"] for r in eligible if r["year"] == y])
                                               for y in years if y != year]) for year in years},
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,default=Path("input"))
    p.add_argument("--out",type=Path,default=Path("results"))
    args=p.parse_args()
    green=camera_series(args.input)
    light=daily_ratios(args.input)
    args.out.mkdir(parents=True,exist_ok=True)
    with (args.out/"sensor_year.csv").open("w",newline="") as stream:
        summary={}
        for name, changes in SCENARIOS.items():
            rows=evaluate(green,light,**changes)
            if name=="primary":
                writer=csv.DictWriter(stream,fieldnames=["scenario",*rows[0]],lineterminator="\n")
                writer.writeheader()
                panel=balanced_panel(rows)
                detail=diagnostics(rows)
            writer.writerows(dict(scenario=name,**r) for r in rows)
            summary[name]=summarize(rows)
    record={"comparisons":summary,"primary_balanced_panel":panel,"primary_diagnostics":detail}
    (args.out/"results.json").write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    print("primary", {k:v for k,v in summary["primary"].items() if not isinstance(v,dict)})


if __name__=="__main__":
    main()
