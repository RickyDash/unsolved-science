"""Score registered moss and water-level comparisons. All decision boundaries use fractions."""
import argparse
import csv
import json
from collections import defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction as Q
from pathlib import Path
from statistics import mean


@dataclass(frozen=True)
class Rules:
    rise_mm: int = 100
    cover_limit: int = 50
    gain: int = 10
    days: int = 25
    datum: str = "absolute"
    include_other: bool = False
    start: int = 2019


def read_inputs(folder):
    moss, treatment, water = {}, {}, {}
    with (folder / "cover.csv").open(encoding="utf-8-sig", newline="") as handle:
        for r in csv.DictReader(handle):
            chamber, year = int(r["Plot"]), int(r["Year"])
            heat = r["Treatment_temperature"]
            if heat == "amb" or Q(heat) <= 0:
                continue
            key = chamber, year
            assert key not in moss
            moss[key] = (sum(Q(r[k]) for k in ("AngFal_Hum", "AngFal_Hol", "Mag_Hum")), Q(r["other"]))
            label = str(Q(heat)), r["Treatment_CO2"]
            assert treatment.setdefault(chamber, label) == label
    with (folder / "water-months.csv").open(newline="") as handle:
        for r in csv.DictReader(handle):
            key = int(r["plot"]), int(r["year"]), int(r["month"]), r["datum"]
            assert key not in water
            water[key] = int(r["valid_days"]), int(r["sum_mm"])
    return moss, treatment, water


def summer(water, chamber, year, datum, days):
    months = [water.get((chamber, year, m, datum), (0, 0)) for m in (7, 8)]
    if any(n < days for n, _ in months):
        return None
    return Q(sum(s for _, s in months), sum(n for n, _ in months))


def water_rise(water, chamber, year, datum, days):
    previous, current = [summer(water, chamber, y, datum, days) for y in (year - 1, year)]
    return None if previous is None or current is None else current - previous


def make_panel(inputs, rules):
    moss, treatments, water = inputs
    cover = {key: assigned + (other if rules.include_other else 0)
             for key, (assigned, other) in moss.items()}
    panel = []
    for year in range(rules.start, 2025):
        for chamber, (heat, co2) in sorted(treatments.items()):
            base = cover.get((chamber, year - 1))
            if base is None or base >= rules.cover_limit:
                continue
            first, second = [cover.get((chamber, y)) for y in (year, year + 1)]
            delta, later = [None if v is None else v - base for v in (first, second)]
            rises = {k: water_rise(water, chamber, year, k, rules.days) for k in ("absolute", "hollow")}
            required = list(rises.values()) if rules.datum == "both" else [rises[rules.datum]]
            if any(v is not None and v < rules.rise_mm for v in required):
                exposure = "other"
            elif all(v is not None for v in required):
                exposure = "rise"
            else:
                exposure = "unknown"
            hits = [None if v is None else int(v >= rules.gain) for v in (delta, later)]
            sustained = 0 if 0 in hits else (None if None in hits else 1)
            panel.append(dict(year=year, plot=chamber, warming_c=Q(heat), co2=co2, baseline_cover=base,
                              autumn_cover=first, next_autumn_cover=second, absolute_rise_mm=rises["absolute"],
                              hollow_rise_mm=rises["hollow"], exposure=exposure, change_pp=delta,
                              later_change_pp=later, immediate=hits[0], sustained=sustained))
    return panel


def year_balanced(rows, key, missing=None):
    groups = defaultdict(list)
    for r in rows:
        value = r[key] if r[key] is not None else missing
        if value is not None:
            groups[r["year"]].append(value)
    return mean(mean(v) for v in groups.values()) if groups else None


def summarize_class(rows):
    return {
        "episodes": len(rows), "years": sorted({r["year"] for r in rows}), "plots": sorted({r["plot"] for r in rows}),
        "immediate_hits": sum(r["immediate"] or 0 for r in rows),
        "sustained_hits": sum(r["sustained"] or 0 for r in rows),
        "unknown_sustained": sum(r["sustained"] is None for r in rows),
        "mean_change_pp": year_balanced(rows, "change_pp"), "mean_later_change_pp": year_balanced(rows, "later_change_pp"),
        "immediate_frequency": year_balanced(rows, "immediate"), "sustained_frequency": year_balanced(rows, "sustained"),
        "sustained_bounds": [year_balanced(rows, "sustained", v) for v in (0, 1)]
    }


def compare_within_plot(panel):
    effects = {"change_pp": [], "sustained": []}
    informative = []
    for chamber in sorted({r["plot"] for r in panel}):
        classes = [[r for r in panel if r["plot"] == chamber and r["exposure"] == c] for c in ("rise", "other")]
        if not all(classes):
            continue
        informative.append(chamber)
        for key in effects:
            values = [[r[key] for r in group if r[key] is not None] for group in classes]
            if all(values):
                effects[key].append(mean(values[0]) - mean(values[1]))
    return {"plots": informative, **{key: mean(v) if v else None for key, v in effects.items()}}


def score(panel):
    return {"eligible": len(panel), "unknown_water": sum(r["exposure"] == "unknown" for r in panel),
            **{c: summarize_class([r for r in panel if r["exposure"] == c]) for c in ("rise", "other")},
            "within_plot_rise_minus_other": compare_within_plot(panel)}


def output_value(v):
    if isinstance(v, Q):
        return round(float(v), 9)
    if isinstance(v, dict):
        return {k: output_value(value) for k, value in v.items()}
    if isinstance(v, list):
        return [output_value(value) for value in v]
    return v


def run(source, out):
    inputs = read_inputs(source)
    base = Rules()
    panel = make_panel(inputs, base)
    variants = {"rise_5cm": replace(base, rise_mm=50), "rise_15cm": replace(base, rise_mm=150),
                "all_days": replace(base, days=31), "baseline_under_30": replace(base, cover_limit=30),
                "include_mixed_category": replace(base, include_other=True), "gain_5pp": replace(base, gain=5),
                "relative_to_hollow": replace(base, datum="hollow"), "both_datums": replace(base, datum="both"),
                "recent_release_years": replace(base, start=2022)}
    results = {"primary": score(panel),
               "variants": {name: score(make_panel(inputs, r)) for name, r in variants.items()},
               "by_year": {y: score([r for r in panel if r["year"] == y]) for y in range(2019, 2025)},
               "omit_year": {y: score([r for r in panel if r["year"] != y]) for y in range(2019, 2025)},
               "omit_plot": {p: score([r for r in panel if r["plot"] != p]) for p in sorted(inputs[1])}}
    out.mkdir(parents=True, exist_ok=True)
    with (out / "episodes.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=panel[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output_value(r) for r in panel)
    (out / "scores.json").write_text(json.dumps(output_value(results), indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("input"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.input, args.out)
