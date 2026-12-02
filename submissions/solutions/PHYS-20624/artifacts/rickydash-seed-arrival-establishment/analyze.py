"""Join seed-trap detections to added-seed establishment in two Costa Rican field archives."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

MEMBERS = {
    "Seed_rain_data.csv": "ec92707a9772e580245d9979e4fe978f1ca20727f8efc2bf3958230e8678d5c7",
    "Trap_location.csv": "b37afc41f47cbc479c6a1ab880a86205512b4c91fe0574e616c90f965b4626ea",
    "seedling_emergence.csv": "ef190566971836b766e9d4e7e5bb5ad90afe2ff52df40178e8b83338d9e66cd0",
    "seedling_survival.csv": "61c15796ce6ba5bddc89d4f412045080b3f8d5e15689e1bc08858417fb3dbe0d",
}
TREATMENTS = ("AN", "NR")


def rows(package, name):
    with ZipFile(package) as archive:
        raw = archive.read(name)
    if hashlib.sha256(raw).hexdigest() != MEMBERS[name]:
        raise ValueError(f"Unexpected version of {name}")
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def addition_stations(package):
    def key(row):
        return row["site"], row["treatment"], row["species"], int(row["station"])
    survival_rows = rows(package, "seedling_survival.csv")
    survival = {key(r): r for r in survival_rows}
    if len(survival) != len(survival_rows):
        raise ValueError("Duplicated survival station")
    stations = {}
    for r in rows(package, "seedling_emergence.csv"):
        k = key(r)
        if k in stations:
            raise ValueError("Duplicated emergence station")
        added, emerged = int(r["added_seeds"]), int(r["live_stems"])
        if emerged + int(r["failed"]) != added or added <= 0:
            raise ValueError("Emergence count mismatch")
        survived = 0
        if k in survival:
            s = survival[k]
            survived = int(s["survived_seedlings"])
            if int(s["germ_seeds"]) != emerged or survived + int(s["dead_seedlings"]) != emerged:
                raise ValueError("Emergence and survival counts disagree")
        elif emerged != 0:
            raise ValueError("Missing survival follow-up after emergence")
        stations[k] = (added, emerged, survived)
    if survival.keys() - stations.keys():
        raise ValueError("Survival station missing in emergence file")
    return stations


def build_panel(rain_zip, addition_zip):
    stations = addition_stations(addition_zip)
    trap_rows = rows(rain_zip, "Trap_location.csv")
    traps = {(r["Site"], r["Treatment"], int(r["Trap"])) for r in trap_rows}
    if len(traps) != len(trap_rows):
        raise ValueError("Duplicate trap")
    seeds = rows(rain_zip, "Seed_rain_data.csv")
    catches = defaultdict(Counter)
    for row in seeds:
        site, treatment, species = row["Site"], row["Treatment"], row["Species"]
        trap = int(row["Trap"].removeprefix("X"))
        n = int(row["seedsum"])
        if (site, treatment, trap) not in traps or n < 0:
            raise ValueError("Unrecognized trap or invalid seed count")
        if n:
            catches[site, treatment, species][trap] += n
    rain_sites = {s for s, t, _ in traps if t in TREATMENTS}
    sow_sites = {s for s, t, _, _ in stations if t in TREATMENTS}
    common_sites = sorted(rain_sites & sow_sites)
    sow_species = {sp for s, t, sp, _ in stations if s in common_sites and t in TREATMENTS}
    rain_species = {r["Species"] for r in seeds}
    common_species = sorted(sow_species & rain_species)
    panel = []
    for site in common_sites:
        for treatment in TREATMENTS:
            if {n for s, t, n in traps if (s, t) == (site, treatment)} != set(range(1, 17)):
                raise ValueError("Incomplete trap deployment roster")
            for species in sorted(sow_species):
                keys = [(site, treatment, species, i) for i in range(1, 5)]
                group = [stations[k] for k in keys]  # all four stations must exist
                caught = catches[site, treatment, species]
                panel.append({"site": site, "treatment": treatment, "species": species,
                              "positive_traps": len(caught), "seeds_caught": caught.total(),
                              "seeds_added": sum(g[0] for g in group),
                              "survived_added": sum(g[2] for g in group),
                              "positive_stations": sum(g[2] > 0 for g in group)})
    info = {"shared_sites": common_sites, "sites_only_in_rain": sorted(rain_sites - sow_sites),
            "sites_only_in_addition": sorted(sow_sites - rain_sites), "shared_species": common_species,
            "addition_species_absent_from_entire_rain_archive": sorted(sow_species - rain_species)}
    return info, panel


def cross_tab(cells, min_stations=1):
    tab = {"trap_yes_survivor_yes": 0, "trap_yes_survivor_no": 0,
           "trap_no_survivor_yes": 0, "trap_no_survivor_no": 0}
    for c in cells:
        catch = "yes" if c["positive_traps"] else "no"
        survivor = "yes" if c["positive_stations"] >= min_stations else "no"
        tab[f"trap_{catch}_survivor_{survivor}"] += 1
    return tab


def treatment_check(cells, min_stations=1):
    groups = {t: [c for c in cells if c["treatment"] == t] for t in TREATMENTS}
    tabs = {t: cross_tab(c, min_stations) for t, c in groups.items()}
    site_deltas = {}
    for s in sorted({c["site"] for c in cells}):
        shares = []
        for t in TREATMENTS:
            group = [c for c in groups[t] if c["site"] == s]
            shares.append(cross_tab(group, min_stations)["trap_no_survivor_yes"] / len(group))
        site_deltas[s] = shares[0] - shares[1]
    leave_one_out = [mean(v for k, v in site_deltas.items() if k != excluded) for excluded in site_deltas]
    return {"cells_per_treatment": {t: len(c) for t, c in groups.items()}, "tables": tabs,
            "trap_miss_given_survivor": {
                t: round(x["trap_no_survivor_yes"] / (x["trap_no_survivor_yes"] + x["trap_yes_survivor_yes"]), 6)
                for t, x in tabs.items()},
            "no_catch_with_survivor_share_AN_minus_NR": round(mean(site_deltas.values()), 6),
            "site_differences": {s: round(v, 6) for s, v in site_deltas.items()},
            "leave_one_site_out_range": [round(min(leave_one_out), 6), round(max(leave_one_out), 6)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rain_archive", type=Path, help="Dryad version 436925 zip")
    parser.add_argument("addition_archive", type=Path, help="Dryad version 371187 zip")
    args = parser.parse_args()
    info, panel = build_panel(args.rain_archive, args.addition_archive)
    primary = [c for c in panel if c["species"] in info["shared_species"]]
    info.update({"primary": treatment_check(primary),
                 "two_surviving_stations": treatment_check(primary, min_stations=2),
                 "include_all_eight_treating_unlisted_species_as_undetected": treatment_check(panel),
                 "by_species": {sp: {t: cross_tab([c for c in primary if c["species"] == sp and c["treatment"] == t])
                                     for t in TREATMENTS} for sp in info["shared_species"]}})
    print(json.dumps(info, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
