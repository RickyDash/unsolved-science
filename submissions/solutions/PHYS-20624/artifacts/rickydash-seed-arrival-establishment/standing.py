"""Check for standing stems in the seed-trap and seed-sowing comparison."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from analyze import TREATMENTS, build_panel


PLOT_FILE = "PlotQuadrantes.csv"
CENSUS_FILE = "ECOLAPPS_final_Schubert.et.al.2024.csv"
TAXON_FILE = "IslasMaster_abbreviated2025.csv"
DIGESTS = {
    PLOT_FILE: "de0b36b414fe04f0a9239110dee413057eca0d43ef78eeed5c2790aaabba11fe",
    CENSUS_FILE: "a47f93028d9fbd2855704bb96147fb7655d4240adde5f624cbb96cb839f2261a",
    TAXON_FILE: "956200a2ace93aeaaf2fd09840ef9ad59e5a78c3da13957dcff4ab214e4f1b03",
}
# Full binomials independently documented in the Joyce et al. seed-addition README.
SOWN = {"LAC_AGG": "Lacistema aggregatum", "OCO_PUB": "Ocotea puberula",
        "OTO_NOV": "Otoba novogranatensis", "PAL_PAD": "Palicourea padifolia",
        "PSE_MOL": "Pseudolmedia mollis", "QUE_BEN": "Quercus benthamii",
        "TRO_MEX": "Trophis mexicana"}


def read_member(archive, name):
    raw = archive.read(name)
    if hashlib.sha256(raw).hexdigest() != DIGESTS[name]:
        raise ValueError(f"Unexpected census version of {name}")
    return csv.DictReader(io.StringIO(raw.decode("latin-1")))


def census_counts(path, plots):
    counts = defaultdict(Counter)
    observed_plots = set()
    zero_counts = []
    with ZipFile(path) as z:
        names = defaultdict(set)
        for row in read_member(z, TAXON_FILE):
            if row["Especie"] in SOWN:
                names[row["Especie"]].add(row["Genus"].strip() + " " + row["Specific.Epithet"].strip())
        if names != {k: {v} for k, v in SOWN.items()}:
            raise ValueError("Census binomials do not match the sowing study")
        area = {}
        for row in read_member(z, PLOT_FILE):
            code = row["Site.Treat"]
            plot = (code[:2], code[2:])
            if plot in plots:
                if plot in area or int(row["N.Quad"]) <= 0:
                    raise ValueError(f"Invalid census plot roster: {plot}")
                area[plot] = 9 * int(row["N.Quad"])
        if set(area) != plots:
            raise ValueError("Census missing some target plots")
        for row in read_member(z, CENSUS_FILE):
            plot = (row["Sitio"], row["Trat"])
            if plot not in plots:
                continue
            observed_plots.add(plot)
            sp = row["Especie"]
            if sp not in SOWN or row["Origin"] != "Recruit" or row["Measured"] != "Empirical":
                continue
            size = row["Class"]
            n = int(row["No..indiv."])
            if size not in ("seedling", "sapling", "tree") or n < 0:
                raise ValueError("Invalid census size or abundance")
            if n == 0:
                zero_counts.append({"site": plot[0], "treatment": plot[1], "species": sp,
                                    "class": size, "reported_dbh": row["DAPmax"]})
            counts[(*plot, sp)][size] += n
    if observed_plots != plots:
        raise ValueError("Plot roster and census do not cover the same target plots")
    return counts, area, zero_counts


def summarize(cells):
    return {"n": len(cells), "any_stem_ge20cm_height": sum(c["n_all"] > 0 for c in cells),
            "any_stem_ge1cm_dbh": sum(c["n_ge1cm_dbh"] > 0 for c in cells),
            "any_tree_ge5cm_dbh": sum(c["n_ge5cm_dbh"] > 0 for c in cells)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("rain_zip", "addition_zip", "census_zip"):
        parser.add_argument(label, type=Path)
    args = parser.parse_args()
    info, parent = build_panel(args.rain_zip, args.addition_zip)
    if set(info["shared_species"]) != set(SOWN):
        raise ValueError("Expected seven species in the seed panel")
    counts, areas, zero_counts = census_counts(args.census_zip, {(c["site"], c["treatment"]) for c in parent})
    cells = []
    for c in parent:
        sp, site, tx = c["species"], c["site"], c["treatment"]
        if sp not in SOWN:
            continue
        n = counts[site, tx, sp]
        cells.append({"site": site, "treatment": tx, "species": sp, "caught": c["seeds_caught"] > 0,
                      "sown_survivor": c["survived_added"] > 0, "n_all": n.total(),
                      "n_ge1cm_dbh": n["sapling"] + n["tree"], "n_ge5cm_dbh": n["tree"]})
    by_treatment, details = {}, {}
    for tx in TREATMENTS:
        group = [c for c in cells if c["treatment"] == tx]
        strata = {}
        for trap in (False, True):
            for survived in (False, True):
                strata[f"caught_{int(trap)}_survivor_{int(survived)}"] = summarize(
                    [c for c in group if c["caught"] == trap and c["sown_survivor"] == survived])
        by_treatment[tx] = {"all_cells": summarize(group), "strata": strata}
        focal = [c for c in group if not c["caught"] and c["sown_survivor"]]
        details[tx] = {site: summarize([c for c in focal if c["site"] == site]) for site in info["shared_sites"]}
    result = {"zero_abundance_census_rows": zero_counts, "seed_panel_census_names": SOWN, "surveyed_census_area_m2": {s+t:v for (s,t),v in sorted(areas.items())},
              "by_treatment": by_treatment, "trap_zero_and_sown_survivor_by_site": details, "cells": cells}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
