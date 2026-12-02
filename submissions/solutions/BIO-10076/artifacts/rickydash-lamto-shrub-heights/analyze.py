"""Link Lamto stem and harvest records, then compare biomass measurement protocols."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

import numpy as np
import xlrd

DIGEST = "3be58f102a297d6842502233c70f9dbb1a47b2b915f19f518bd3dd63cf1a05c5"
PROTOCOLS = ("all_heights", "thickest", "maximum", "no_heights", "tie_short", "tie_tall")
MODELS = (*PROTOCOLS, "substituted")
COHORTS = ("same_id", "all_unique")


def sheet_rows(book, name):
    sheet = book.sheet_by_name(name)
    columns = sheet.row_values(2)
    for index in range(3, sheet.nrows):
        record = dict(zip(columns, sheet.row_values(index), strict=True))
        if record["Growth.form"] == "Shrub":
            yield record


def field_tables(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected S2.xls release")
    book = xlrd.open_workbook(path)
    plants = {}
    stems = defaultdict(list)
    for row in sheet_rows(book, "data1"):
        key = (row["Species"], row["Sample.id"])
        assert key not in plants and min(row["AGB"], row["r"], row["Db2H"], row["Db"], row["H"]) > 0
        assert row["n"] == int(row["n"])
        plants[key] = row
    for row in sheet_rows(book, "data2"):
        assert min(row["db"], row["h"]) > 0
        key = (row["Species"], row["Sample.id"])
        assert row["Stem.id"].rsplit(".", 1)[0] == key[1]
        stems[key].append(row)
    assert plants.keys() == stems.keys()
    for key, group in stems.items():
        assert len({row["Stem.id"] for row in group}) == plants[key]["n"] == len(group)
        group.sort(key=lambda r: int(r["Stem.id"].rsplit(".", 1)[1]))
    return plants, stems


def geometry(group, diameter_shift=0.0, height_shift=0.0):
    d2 = [(r["db"] + diameter_shift) ** 2 for r in group]
    h = [r["h"] + height_shift for r in group]
    return math.sqrt(sum(d2)), max(h), sum(x * y for x, y in zip(d2, h, strict=True))


def compatible(plants, stems, scale):
    """A matching edge uses species, count and three geometry intervals, never site or mass."""
    candidates = defaultdict(list)
    for key, rows in stems.items():
        low = geometry(rows, -0.005 * scale, -0.0005 * scale)
        high = geometry(rows, 0.005 * scale, 0.0005 * scale)
        for pk, p in plants.items():
            if key[0] != pk[0] or len(rows) != p["n"]:
                continue
            fields = ("Db", "H", "Db2H")
            margins = (0.005 * scale, 0.0005 * scale, 0.005 * scale)
            if all(
                lo - m - 1e-10 <= p[f] <= hi + m + 1e-10
                for lo, hi, m, f in zip(low, high, margins, fields, strict=True)
            ):
                candidates[pk].append(key)
    hits_per_group = Counter(k for keys in candidates.values() for k in keys)
    return {
        pk: found[0]
        for pk, found in candidates.items()
        if len(found) == 1 and hits_per_group[found[0]] == 1
    }


def ifo(volume):
    return 0.0931 * volume**0.9135


def assemble(plants, stems):
    matches = compatible(plants, stems, 1.0)
    records, audit = [], []
    for pk, p in plants.items():
        match = matches.get(pk)
        geo = geometry(stems[pk])
        info = {
            "plant_id": pk[1],
            "species": pk[0],
            "site": p["Site"],
            "n": int(p["n"]),
            "plant_H_m": p["H"],
            "plant_Db_cm": p["Db"],
            "plant_Db2H": p["Db2H"],
            "same_id_H_m": geo[1],
            "same_id_Db_cm": geo[0],
            "same_id_Db2H": geo[2],
            "stem_group": match[1] if match else "",
            "status": ("same_id" if pk == match else "geometry_only") if match else "unresolved",
        }
        audit.append(info)
        if match is None:
            continue
        group = stems[match]
        area = sum(r["db"] ** 2 for r in group)
        longest = max(r["h"] for r in group)
        largest_d = max(r["db"] for r in group)
        ties = [r for r in group if r["db"] == largest_d]
        density_area = p["r"] * area
        weights = [p["r"] * r["db"] ** 2 * r["h"] for r in group]
        values = {
            "all_heights": sum(weights),
            "thickest": density_area * ties[0]["h"],
            "maximum": density_area * longest,
            "no_heights": density_area,
            "tie_short": density_area * min(r["h"] for r in ties),
            "tie_tall": density_area * max(r["h"] for r in ties),
        }
        info.update(
            {
                "matched_H_m": longest,
                "matched_Db_cm": math.sqrt(area),
                "matched_Db2H": values["all_heights"] / p["r"],
                "thickest_stem_id": ties[0]["Stem.id"],
                "thickest_height_m": ties[0]["h"],
                "thickest_ties": len(ties),
            }
        )
        records.append(
            {
                "plant_id": pk[1],
                "site": p["Site"],
                "species": pk[0],
                "status": info["status"],
                "n": int(p["n"]),
                "kg": p["AGB"],
                "density": p["r"],
                "ties": len(ties),
                **values,
                "ifo_pooled": ifo(sum(weights)),
                "ifo_stemwise": sum(ifo(w) for w in weights),
                "ifo_thickest": ifo(values["thickest"]),
            }
        )
    return records, audit


def design(records, model):
    return np.asarray([[1, math.log(p[model]), math.log(p["n"])] for p in records])


def fit(records, model):
    x = design(records, model)
    y = np.log([p["kg"] for p in records])
    beta, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    if rank != x.shape[1]:
        raise ValueError("Rank-deficient training design")
    return beta


def predict(records, cohort, blocking):
    individual = []
    folds = {}
    for level in sorted({p[blocking] for p in records}):
        training = [p for p in records if p[blocking] != level]
        test = [p for p in records if p[blocking] == level]
        coefficients = {m: fit(training, m) for m in PROTOCOLS}
        logpred = {m: design(test, m) @ coefficients[m] for m in PROTOCOLS}
        logpred["substituted"] = design(test, "thickest") @ coefficients["all_heights"]
        actual = np.log([p["kg"] for p in test])
        loss = {m: np.abs(logpred[m] - actual) for m in MODELS}
        folds[level] = {
            "train": len(training),
            "test": len(test),
            "mean_absolute_log_error": {m: float(np.mean(loss[m])) for m in MODELS},
            "mean_absolute_kg_error": {
                m: float(np.mean(np.abs(np.exp(logpred[m]) - np.exp(actual)))) for m in MODELS
            },
            "paired_one_minus_all": float(np.mean(loss["thickest"] - loss["all_heights"])),
            "coefficients": {m: b.tolist() for m, b in coefficients.items()},
        }
        for i, p in enumerate(test):
            individual.append(
                {
                    "cohort": cohort,
                    "blocking": blocking,
                    "plant_id": p["plant_id"],
                    "species": p["species"],
                    "site": p["site"],
                    "n": p["n"],
                    "observed_kg": p["kg"],
                    **{m + "_log_kg": float(logpred[m][i]) for m in MODELS},
                }
            )
    summary = {
        metric: {m: mean(f[metric][m] for f in folds.values()) for m in MODELS}
        for metric in ("mean_absolute_log_error", "mean_absolute_kg_error")
    }
    summary["paired_one_minus_all"] = mean(f["paired_one_minus_all"] for f in folds.values())
    summary["ratio_geometric_mean_fold_error"] = math.exp(summary["paired_one_minus_all"])
    return {"held_out": folds, "equal_group": summary}, individual


def external(records):
    methods = ("ifo_pooled", "ifo_stemwise", "ifo_thickest")
    return {
        m: {
            "mean_absolute_log_error": mean(abs(math.log(p[m] / p["kg"])) for p in records),
            "mean_absolute_kg_error": mean(abs(p[m] - p["kg"]) for p in records),
            "pooled_percent_bias": 100 * (sum(p[m] for p in records) / sum(p["kg"] for p in records) - 1),
        }
        for m in methods
    }


def save_csv(path, rows):
    columns = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(path, out):
    plants, stems = field_tables(path)
    records, audit = assemble(plants, stems)
    results = {
        "linkage": {
            "plant_records": len(plants),
            "all_stems": sum(map(len, stems.values())),
            "same_id_volume_disagrees_over_2pct": sum(
                abs(p["same_id_Db2H"] / p["plant_Db2H"] - 1) > 0.02 for p in audit
            ),
            "statuses": dict(Counter(p["status"] for p in audit)),
            "tolerance_sensitivity": {},
        },
        "published_aggregate_check": {
            "published_bias_percent": 78.76,
            "reproduced_bias_percent": 100
            * (sum(ifo(p["rDb2H"]) for p in plants.values()) / sum(p["AGB"] for p in plants.values()) - 1),
        },
        "cohorts": {},
        "frozen_primary": {},
    }
    for scale in (0.5, 1.0, 2.0):
        mapping = compatible(plants, stems, scale)
        results["linkage"]["tolerance_sensitivity"][str(scale)] = {
            "unique": len(mapping),
            "same_id": sum(a == b for a, b in mapping.items()),
        }
    individual = []
    for cohort in COHORTS:
        data = [p for p in records if cohort == "all_unique" or p["status"] == "same_id"]
        score = {
            "plants": len(data),
            "stems": sum(p["n"] for p in data),
            "range_stem_count": [min(p["n"] for p in data), max(p["n"] for p in data)],
            "height_readings_omitted": sum(p["n"] - 1 for p in data),
            "tied_thickest": sum(p["ties"] > 1 for p in data),
            "external": external(data),
            "species_by_site": dict(Counter(p["species"] + "/" + p["site"] for p in data)),
        }
        for grouping in ("site", "species"):
            score[grouping], pred = predict(data, cohort, grouping)
            individual.extend(pred)
        results["cohorts"][cohort] = score
        if cohort == "same_id":
            results["frozen_primary"] = {m: fit(data, m).tolist() for m in ("all_heights", "thickest")}
    out.mkdir(parents=True, exist_ok=True)
    save_csv(out / "linkage.csv", audit)
    save_csv(out / "predictors.csv", records)
    save_csv(out / "held-out.csv", individual)
    (out / "scores.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    analyze(args.input, args.out)
