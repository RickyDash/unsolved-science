"""Score the published Harrington Table 4 equation on LOGS treatment means."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean

MODELS = ("full", "linear", "zero")

def predictions(history):
    by_arm = defaultdict(list)
    for row in history:
        by_arm[row["site"], int(row["arm"])].append(row)
    out = []
    for (site, arm), rows in sorted(by_arm.items()):
        rows.sort(key=lambda r:int(r["year"]))
        previous = None
        for start, end in zip(rows, rows[1:]):
            y, z = int(start["year"]), int(end["year"])
            gap = z-y
            if gap <= 0 or int(end["age"])-int(start["age"]) != gap:
                raise ValueError((site, arm, y, z))
            s = 100 * float(start["n_ha"]) * (float(start["qmd_cm"])/25) ** 1.605 / 1470
            observed = float(end["dead_m3_ha"]) / gap
            if min(s, observed) < 0:
                raise ValueError("Negative stocking or reported mortality")
            linear = .008*s
            out.append(dict(site=site, arm=arm, start=y, end=z, age=int(start["age"]), years=gap, sdipct=s,
                            observed=observed, full=linear+.004*max(0.,s-52.1)**2,
                            linear=linear, zero=0., previous=previous))
            previous = observed
    return out


def balanced(rows, value):
    groups = defaultdict(lambda:defaultdict(list))
    for row in rows:
        groups[row["site"]][row["arm"]].append(value(row))
    return fmean(fmean(fmean(values) for values in arms.values()) for arms in groups.values())


def score(rows, models=MODELS):
    if not rows:
        return None
    result = {"intervals": len(rows), "sites": sorted({r["site"] for r in rows}),
              "site_arms":len({(r["site"],r["arm"]) for r in rows}),
              "observed_mean":balanced(rows, lambda r:r["observed"]), "models":{}}
    for m in models:
        result["models"][m] = {
            "mean": balanced(rows, lambda r:r[m]),
            "mae": balanced(rows, lambda r:abs(r[m]-r["observed"])),
            "rmse":math.sqrt(balanced(rows, lambda r:(r[m]-r["observed"])**2)),
            "bias":balanced(rows,lambda r:r[m]-r["observed"])}
    linear, full = (result["models"][m]["mae"] for m in ("linear","full"))
    result["linear_minus_full_mae"] = linear-full
    result["relative_mae_gain"] = (linear-full)/linear if linear else None
    return result


def run(rows):
    forecast = predictions(rows)
    main = [r for r in forecast if 3<=r["years"]<=5 and 52.1<r["sdipct"]<=75]
    panels = {"primary":main, "exact_four_years":[r for r in main if r["years"]==4],
              "two_to_seven_years":[r for r in forecast if 2<=r["years"]<=7 and 52.1<r["sdipct"]<=75],
              "young":[r for r in main if 16<=r["age"]<=30], "managed":[r for r in main if r["arm"]!=9],
              "unthinned":[r for r in main if r["arm"]==9],
              "all_above":[r for r in forecast if 3<=r["years"]<=5 and r["sdipct"]>52.1],
              "extrapolated_above75":[r for r in forecast if 3<=r["years"]<=5 and r["sdipct"]>75],
              "ten_to_75":[r for r in forecast if 3<=r["years"]<=5 and 10<=r["sdipct"]<=75]}
    sites = sorted({r["site"] for r in forecast})
    result = {"census_rows":len(rows),"total_intervals":len(forecast),"panels":{k:score(v) for k,v in panels.items()},
              "primary_by_site":{s:score([r for r in main if r["site"]==s]) for s in sites},
              "exclude_one_site":{s:score([r for r in main if r["site"]!=s]) for s in sites},
              "history_matched":score([r for r in main if r["previous"] is not None],MODELS+("previous",)),
              "primary_age_range":[min(r["age"] for r in main),max(r["age"] for r in main)] if main else [],
              "primary_density_range":[min(r["sdipct"] for r in main),max(r["sdipct"] for r in main)] if main else []}
    return forecast,result

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    with args.input.open(newline="") as f:
        estimates,summary=run(list(csv.DictReader(f)))
    args.out.mkdir(parents=True,exist_ok=True)
    with (args.out/"forecasts.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(estimates[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(estimates)
    (args.out/"scores.json").write_text(json.dumps(summary,allow_nan=False,indent=2)+"\n")
