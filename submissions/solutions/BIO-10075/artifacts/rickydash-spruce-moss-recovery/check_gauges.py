"""Audit daily water records against separately released half-hourly measurements."""
import argparse
from collections import Counter
import csv
from datetime import date, timedelta
import io
import json
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile

PLOTS = (4, 6, 7, 8, 10, 11, 13, 16, 17, 19, 20, 21)
HALF_HOUR = "WEW_WT_HalfHour_Updated_20250408.csv"
DAILY = "WEW_Daily_WT_Updated_20250408.csv"


def columns(datum):
    if datum == "absolute":
        return {plot: f"WTelev_{plot:02}" for plot in PLOTS}
    return {plot: ("WTNorm_" if plot in (4, 7, 8, 11, 13, 20) else "WTNorm") + f"{plot:02}" for plot in PLOTS}


def valid_buckets(collection, chamber, year, datum):
    per_month = [[v for (p, yr, month, _, d), v in collection.items()
                  if (p, yr, month, d) == (chamber, year, m, datum)] for m in (7, 8)]
    if min(map(len, per_month)) < 25:
        return None
    return mean(per_month[0] + per_month[1])


def audit(archive, episodes):
    ids = {col: (p, datum) for datum in ("absolute", "hollow") for p, col in columns(datum).items()}
    half_hours, release = {}, {}
    date_lut = {(y, day): (date(y, 1, 1) + timedelta(days=day-1)).month for y in range(2018, 2025)
                for day in range(1, 367)}
    with ZipFile(archive) as z:
        for member in (HALF_HOUR, DAILY):
            with io.TextIOWrapper(z.open(member), encoding="utf-8-sig", newline="") as f:
                data = csv.DictReader(f)
                assert set(ids).issubset(data.fieldnames)
                for row in data:
                    year, doy = int(row["Year"]), int(row["DOY"])
                    month = date_lut.get((year, doy))
                    if month not in (7, 8):
                        continue
                    for col, (p, d) in ids.items():
                        value = float(row[col])
                        if value == -9999:
                            continue
                        key = p, year, month, doy, d
                        if member == DAILY:
                            assert key not in release
                            release[key] = value
                        else:
                            acc = half_hours.setdefault(key, [0.0, 0])
                            acc[0] += value
                            acc[1] += 1
    derived = {k:s/n for k,(s,n) in half_hours.items()}
    overlap = set(release) & set(derived)
    differences = {}
    for d in ("absolute", "hollow"):
        errors = [1000*abs(derived[k] - release[k]) for k in overlap if k[-1] == d]
        differences[d] = dict(overlap_days=len(errors), median_abs_difference_mm=round(median(errors),6),
                              max_abs_difference_mm=round(max(errors),6), within_1mm_days=sum(e<=1.000001 for e in errors))
    cached = {}
    def season(p, y, datum):
        key = p,y,datum
        if key not in cached:
            cached[key] = valid_buckets(derived,p,y,datum)
        return cached[key]
    summaries = {}
    with episodes.open(newline="") as f:
        registered = list(csv.DictReader(f))
    for datum in ("absolute", "hollow"):
        results = []
        for r in registered:
            plot, y = int(r["plot"]), int(r["year"])
            a,b = season(plot,y-1,datum), season(plot,y,datum)
            step = None if None in (a,b) else (b-a)*1000
            printed = float(r[datum+"_rise_mm"]) if r[datum+"_rise_mm"] else None
            results.append(dict(plot=plot,year=y,archive_change_mm=printed,
                                half_hour_change_mm=None if step is None else round(step,6),
                                archive_class=None if printed is None else int(printed>=100),
                                half_hour_class=None if step is None else int(step>=100)))
        shared = [r for r in results if r["archive_class"] is not None and r["half_hour_class"] is not None]
        summaries[datum] = dict(scored=len(shared), matching=sum(r["archive_class"]==r["half_hour_class"] for r in shared),
                                rise_count=sum(r["half_hour_class"]==1 for r in results),
                                max_abs_change_difference_mm=round(max(abs(r["archive_change_mm"]-r["half_hour_change_mm"]) for r in shared),6),
                                unavailable=[[r["plot"],r["year"]] for r in results if r not in shared],
                                different=[r for r in shared if r["archive_class"]!=r["half_hour_class"]])
    return dict(period="July and August 2018–2024", values_in_halfhour_only=len(set(derived)-set(release)),
                values_in_daily_only=len(set(release)-set(derived)), compared_daily_values=differences,
                half_hour_counts_per_valid_day=dict(sorted(Counter(n for _,n in half_hours.values()).items())),
                eligible_episode_comparison=summaries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("episodes", type=Path)
    parser.add_argument("out", type=Path)
    args=parser.parse_args()
    report=audit(args.archive,args.episodes)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(report["compared_daily_values"],report["eligible_episode_comparison"])
