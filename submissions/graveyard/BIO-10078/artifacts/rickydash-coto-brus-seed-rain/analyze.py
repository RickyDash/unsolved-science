"""Match historical seed-trap detections to standing seedling counts on permanent transects."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
from statistics import fmean
from urllib.request import Request, urlopen
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
SEEDS = "Seed_Rain_2012-2013.csv"
RECRUITS = "Tree_recruits_2015.csv"
PLANTED = {"ERYPOE", "INGEDU", "TERAMA", "VOCGUA"}
FORM_SETS = {"trees": {"TREE"}, "woody": {"TREE", "SHRUB", "PALM"}}


def load_sources(download):
    manifest = json.loads((HERE / "sources.json").read_text())
    data = {}
    with zipfile.ZipFile(HERE / "source_tables.zip") as archive:
        for source in manifest:
            name = source["name"]
            if download:
                with urlopen(Request(source["url"], headers={"User-Agent": "Coto-Brus-reproduction/1.0"}), timeout=60) as response:
                    content = response.read()
            else:
                content = archive.read(name)
            if hashlib.sha256(content).hexdigest() != source["sha256"]:
                raise ValueError(f"Source checksum mismatch for {name}")
            data[name] = content
    return data


def records(content):
    return list(csv.DictReader(io.StringIO(content.decode("latin-1"), newline="")))


def crosswalk(seeds, recruits):
    census_codes = defaultdict(set)
    for plant in recruits:
        code = plant["code"]
        census_codes[code.replace("_", "").upper()].add(code)
    definitions = defaultdict(set)
    for seed in seeds:
        definitions[seed["code"]].add((seed["genus"], seed["species"], seed["form"]))
    mapping = []
    for code, labels in sorted(definitions.items()):
        if len(labels) != 1 or code in PLANTED:
            continue
        genus, species, form = next(iter(labels))
        candidates = census_codes.get(code, set())
        if not genus or not species or form not in FORM_SETS["woody"] or len(candidates) != 1:
            continue
        mapping.append({"code": code, "seed_genus": genus, "seed_species": species, "seed_form": form,
                        "recruit_code": next(iter(candidates))})
    return mapping


def station(row):
    return row["site"], row["treat"], row["isl"], row["rep"]


def station_sets(seeds, recruits):
    seen_seed = {station(r) for r in seeds}
    seen_census = {station(r) for r in recruits}
    shared_stations = seen_seed & seen_census
    units = {}
    for site, treatment, size in sorted({s[:3] for s in shared_stations}):
        if treatment in ("C", "P") and size == "N":
            reps, area = "ABCD", 20
        elif treatment == "I" and size in ("M", "L"):
            reps, area = "AB", 12 if size == "M" else 14
        else:
            continue
        key = (site, treatment, size)
        if all((*key, r) in shared_stations for r in reps):
            units[key] = (reps, area)
    return units


def build_contrasts(seeds, recruits, mapping):
    detections = {(station(r), r["code"]) for r in seeds if int(r["abun"]) > 0}
    counts = Counter()
    for r in recruits:
        if r["szcl"] == "SDL":
            counts[station(r), r["code"]] += int(r["abun"])
    output = []
    for unit, (reps, area) in station_sets(seeds, recruits).items():
        for item in mapping:
            code = item["code"]
            hits = np.array([((*unit, r), code) in detections for r in reps])
            if not hits.any() or hits.all():
                continue
            abund = np.array([counts[(*unit, r), item["recruit_code"]] for r in reps])
            density = abund * 100 / area
            occurrence = abund > 0
            output.append({"site": unit[0], "treatment": unit[1], "island_size": unit[2],
                           "code": code, "form": item["seed_form"], "reps": reps, "seedling_area_m2_per_rep": area,
                           "seed_positive_reps": "".join(r for r, hit in zip(reps, hits) if hit),
                           "seedlings_in_rep_order": ",".join(str(x) for x in abund),
                           "positive_density": float(density[hits].mean()), "negative_density": float(density[~hits].mean()),
                           "density_difference": float(density[hits].mean() - density[~hits].mean()),
                           "occurrence_difference": float(occurrence[hits].mean() - occurrence[~hits].mean()),
                           "all_zero": int(abund.sum() == 0)})
    return output


def mean_metrics(rows):
    return {k: fmean(r[k] for r in rows) for k in
            ("positive_density", "negative_density", "density_difference", "occurrence_difference")}


def summarize(rows):
    by_plot = defaultdict(list)
    for row in rows:
        by_plot[row["site"], row["treatment"]].append(row)
    by_site = defaultdict(list)
    for (site, _), within_plot in sorted(by_plot.items()):
        by_site[site].append(mean_metrics(within_plot))
    site_effects = {site: mean_metrics(plots) for site, plots in sorted(by_site.items())}
    effects = [v["density_difference"] for v in site_effects.values()]
    omissions = [fmean(effects[:i] + effects[i + 1:]) for i in range(len(effects))] if len(effects) >= 2 else []
    return {"strata": len(rows), "taxa": sorted({r["code"] for r in rows}), "plots": len(by_plot),
            "sites": len(site_effects), "all_zero_strata": sum(r["all_zero"] for r in rows),
            "equal_site": mean_metrics(list(site_effects.values())), "equal_stratum": mean_metrics(rows),
            "positive_sites": sum(e > 0 for e in effects), "zero_sites": sum(e == 0 for e in effects),
            "leave_one_site_out_density_range": [min(omissions), max(omissions)] if omissions else None,
            "site_effects": site_effects}


def save_csv(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(out, download):
    data = load_sources(download)
    seeds, recruits = records(data[SEEDS]), records(data[RECRUITS])
    mapping = crosswalk(seeds, recruits)
    strata = build_contrasts(seeds, recruits, mapping)
    standard = [r for r in strata if r["treatment"] in ("C", "P")]
    primary = [r for r in standard if r["form"] == "TREE"]
    panels = {"primary": primary, "standard_woody": standard,
              "island_tree": [r for r in strata if r["treatment"] == "I" and r["form"] == "TREE"],
              "natural_regeneration_tree": [r for r in primary if r["treatment"] == "C"],
              "plantation_tree": [r for r in primary if r["treatment"] == "P"]}
    units = station_sets(seeds, recruits)
    metrics = {"source_rows": {"seeds": len(seeds), "recruits": len(recruits)},
               "complete_station_groups": [list(key) for key in sorted(units)],
               "panels": {name: summarize(rows) for name, rows in panels.items() if rows}}
    out.mkdir(parents=True, exist_ok=True)
    save_csv(out / "matched_taxa.csv", mapping)
    save_csv(out / "contrasts.csv", strata)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--download", action="store_true", help="retrieve checksum-pinned repository copies")
    args = parser.parse_args()
    run(args.out_dir, args.download)
