"""Compare repeat Douglas-fir seedling occupancy to relabeling four microplots."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import random
from statistics import mean

from extract import FIELDS, intervals

HERE = Path(__file__).resolve().parent
SEED = 10076
DRAWS = 10000


def features(r):
    pre = r["pre_mask"]
    post = r["post_mask"]
    a, b = pre.bit_count(), post.bit_count()
    overlap = (pre & post).bit_count()
    null = a * b / 4
    satellite_null = (pre & 14).bit_count() * (post & 14).bit_count() / 3
    return {**r, "a": a, "b": b, "overlap": overlap, "null": null, "excess": overlap - null,
            "satellite_excess": (pre & post & 14).bit_count() - satellite_null}


def describe(rows):
    if not rows:
        return {"n": 0}
    return {"n": len(rows), "counties": len({r["county"] for r in rows}),
            "mean_observed": mean(r["overlap"] for r in rows), "mean_expected": mean(r["null"] for r in rows),
            "mean_excess": mean(r["excess"] for r in rows),
            "mean_satellite_excess": mean(r["satellite_excess"] for r in rows),
            "initially_absent": sum(r["a"] == 0 for r in rows),
            "later_absent": sum(r["b"] == 0 for r in rows),
            "initially_present_later_absent": sum(r["a"] > 0 and r["b"] == 0 for r in rows)}


def quantile(sorted_values, p):
    offset = (len(sorted_values) - 1) * p
    i = int(offset)
    return sorted_values[i] + (offset - i) * (sorted_values[min(i + 1, len(sorted_values)-1)] - sorted_values[i])


def county_interval(rows):
    units = defaultdict(list)
    for r in rows:
        units[r["county"]].append(r["excess"])
    if len(units) < 2:
        return None
    by_county = [(sum(v), len(v)) for _, v in sorted(units.items())]
    rng = random.Random(SEED)
    values = []
    for _ in range(DRAWS):
        chosen = rng.choices(by_county, k=len(by_county))
        values.append(sum(s for s, _ in chosen) / sum(n for _, n in chosen))
    values.sort()
    return [quantile(values, .025), quantile(values, .975)]


def stratum(r):
    return r["unit"], r["forest_type"], r["a"], r["b"]


def match(fires, controls, window, same_duration=False):
    pools = defaultdict(list)
    for r in controls:
        pools[stratum(r)].append(r)
    pairs, scores = [], []
    for fire in fires:
        refs = [r for r in pools[stratum(fire)]
                if (window is None or abs(r["post_year"] - fire["post_year"]) <= window)
                and (not same_duration or r["post_year"] - r["pre_year"] == fire["post_year"] - fire["pre_year"])]
        if not refs:
            continue
        for r in refs:
            pairs.append((fire["post_cn"], r["post_cn"]))
        scores.append((fire, mean(r["excess"] for r in refs), mean(r["satellite_excess"] for r in refs)))
    if not scores:
        return {"fire_plots": 0, "reference_plots": 0}, pairs
    return {
        "fire_plots": len(scores), "reference_plots": len({b for _, b in pairs}), "pairs": len(pairs),
        "fire_mean": mean(f["excess"] for f, _, _ in scores),
        "reference_standardized_mean": mean(ref for _, ref, _ in scores),
        "difference": mean(f["excess"] - ref for f, ref, _ in scores),
        "satellite_difference":mean(f["satellite_excess"] - ref for f, _, ref in scores)
    }, pairs


def write_rows(path, fields, data):
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def run(archive, destination):
    destination.mkdir(parents=True, exist_ok=True)
    raw, flow = intervals(archive)
    rows = [features(r) for r in raw]
    write_rows(destination / "intervals.csv", FIELDS, rows)
    groups = {name: [r for r in rows if r["group"] == name] for name in ("fire","reference")}
    informative = {g: [r for r in members if 0 < r["a"] < 4 and 0 < r["b"] < 4]
                   for g, members in groups.items()}
    fire, ref = informative["fire"], informative["reference"]
    result = {"flow": flow, "all": {g: describe(v) for g, v in groups.items()},
              "partial_at_both_visits": {g: describe(v) for g, v in informative.items()},
              "fire_county_bootstrap_95": county_interval(fire), "matched": {}, "leave_county_out": {},
              "margins": {}, "measurement_years_fire_partial": sorted({r["post_year"] for r in fire}),
              "disturbance_years_fire_partial": sorted({r["fire_year"] for r in fire})}
    for name, members in groups.items():
        counts = Counter((r["a"],r["b"]) for r in members)
        result["margins"][name] = [[counts[a,b] for b in range(5)] for a in range(5)]
    match_rows = []
    result["fire_two_or_more_years_since_event"] = describe([r for r in fire if r["post_year"] - r["fire_year"] >= 2])
    result["fire_interval_length_range"] = [min(r["post_year"]-r["pre_year"] for r in fire),
                                           max(r["post_year"]-r["pre_year"] for r in fire)] if fire else []
    for name, window, duration in [("within_two_years", 2, False), ("no_year_caliper", None, False),
                                   ("same_duration_within_two_years", 2, True)]:
        result["matched"][name], pairs = match(fire, ref, window, duration)
        match_rows.extend({"panel": name, "fire_cn": f, "reference_cn": r} for f, r in pairs)
    write_rows(destination / "matches.csv", ["panel","fire_cn","reference_cn"], match_rows)
    for county in sorted({r["county"] for r in fire + ref}):
        kept_fire = [r for r in fire if r["county"] != county]
        kept_ref = [r for r in ref if r["county"] != county]
        subset, _ = match(kept_fire, kept_ref, 2)
        result["leave_county_out"][str(county)] = {
            "fire_n":len(kept_fire), "fire_mean":mean(r["excess"] for r in kept_fire) if kept_fire else None,
            "matched_n":subset["fire_plots"],"matched_difference":subset.get("difference")}
    (destination / "results.json").write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=HERE / "field-inputs.zip")
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.archive, args.out_dir)
    print(json.dumps({k:result[k] for k in ("partial_at_both_visits","fire_county_bootstrap_95","matched")}, indent=2))
