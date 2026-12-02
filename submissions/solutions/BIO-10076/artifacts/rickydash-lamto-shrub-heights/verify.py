"""Independent workbook decoding, cross-sheet linkage and scalar two-predictor regressions."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from csv import DictReader
from hashlib import sha256
import json
from math import exp, fsum, isclose, log, sqrt
from pathlib import Path
from statistics import fmean

from python_calamine import CalamineWorkbook

FEATURES = ("all_heights", "thickest", "maximum", "no_heights", "tie_short", "tie_tall")


def close(a, b):
    if not isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-10):
        raise AssertionError(f"{a} differs from {b}")


def csv_rows(path):
    with path.open(newline="") as stream:
        return list(DictReader(stream))


def read_archive(path):
    assert (
        sha256(path.read_bytes()).hexdigest()
        == "3be58f102a297d6842502233c70f9dbb1a47b2b915f19f518bd3dd63cf1a05c5"
    )
    wb = CalamineWorkbook.from_path(str(path))

    def table(name):
        rows = wb.get_sheet_by_name(name).to_python()
        return [dict(zip(rows[2], v, strict=True)) for v in rows[3:]]

    plants = {r["Sample.id"]: r for r in table("data1") if r["Growth.form"] == "Shrub"}
    stem_sets = defaultdict(list)
    for r in table("data2"):
        if r["Growth.form"] == "Shrub":
            stem_sets[r["Sample.id"]].append((r["Species"], r["Stem.id"], r["db"], r["h"]))
    assert len(plants) == len(stem_sets) == 90 and plants.keys() == stem_sets.keys()
    for name, group in stem_sets.items():
        assert {t[0] for t in group} == {plants[name]["Species"]}
        assert len(group) == len({x[1] for x in group}) == plants[name]["n"]
    return plants, stem_sets


def fingerprint(rows, scale):
    diameter_margin = 0.005 * scale
    height_margin = 0.0005 * scale

    def end(sign):
        diam = [r[2] + sign * diameter_margin for r in rows]
        height = [r[3] + sign * height_margin for r in rows]
        return (
            sqrt(fsum(d * d for d in diam)),
            max(height),
            fsum(d * d * h for d, h in zip(diam, height, strict=True)),
        )

    return end(-1), end(1)


def match_records(plants, stems, scale):
    intervals = {k: fingerprint(s, scale) for k, s in stems.items()}
    edges = []
    for name, p in plants.items():
        allowance = [k * scale for k in (0.005, 0.0005, 0.005)]
        measured = [p[k] for k in ("Db", "H", "Db2H")]
        for stem_id, (low, high) in intervals.items():
            if p["Species"] != stems[stem_id][0][0] or p["n"] != len(stems[stem_id]):
                continue
            if all(
                max(l - obs, obs - h) <= epsilon + 1e-10
                for obs, l, h, epsilon in zip(measured, low, high, allowance, strict=True)
            ):
                edges.append((name, stem_id))
    plants_found = Counter(p for p, _ in edges)
    groups_found = Counter(g for _, g in edges)
    return {p: g for p, g in edges if plants_found[p] == groups_found[g] == 1}


def prepare(plants, stems, records, mapped, out):
    stored = {r["plant_id"]: r for r in csv_rows(out / "predictors.csv")}
    assert set(stored) == set(mapped) and len(records) == len(plants)
    rebuilt = []
    for r in records:
        pid = r["plant_id"]
        p = plants[pid]
        assert (p["Species"], p["Site"]) == (r["species"], r["site"])
        for named, raw in (("plant_H_m", "H"), ("plant_Db_cm", "Db"), ("plant_Db2H", "Db2H"), ("n", "n")):
            close(r[named], p[raw])
        same = fingerprint(stems[pid], 0)[0]
        for value, field in zip(same, ("same_id_Db_cm", "same_id_H_m", "same_id_Db2H"), strict=True):
            close(value, r[field])
        sid = mapped.get(pid)
        assert r["stem_group"] == (sid or "")
        status = "unresolved" if sid is None else ("same_id" if pid == sid else "geometry_only")
        assert r["status"] == status
        if sid is None:
            continue
        g = stems[sid]
        dg, hg, volume = fingerprint(g, 0)[0]
        thickest_d = max(z[2] for z in g)
        selected = sorted([z for z in g if z[2] == thickest_d], key=lambda z: int(z[1].split(".")[-1]))
        assert selected[0][1] == r["thickest_stem_id"]
        close(selected[0][3], r["thickest_height_m"])
        close(len(selected), r["thickest_ties"])
        for value, field in zip(
            (dg, hg, volume), ("matched_Db_cm", "matched_H_m", "matched_Db2H"), strict=True
        ):
            close(value, r[field])
        area_density = fsum(z[2] ** 2 for z in g) * p["r"]
        w = p["r"] * volume
        features = dict(
            zip(
                FEATURES,
                (
                    w,
                    area_density * selected[0][3],
                    area_density * hg,
                    area_density,
                    area_density * min(z[3] for z in selected),
                    area_density * max(z[3] for z in selected),
                ),
                strict=True,
            )
        )
        row = dict(
            plant_id=pid,
            kg=p["AGB"],
            site=p["Site"],
            species=p["Species"],
            status=status,
            n=int(p["n"]),
            density=p["r"],
            ties=len(selected),
            **features,
        )
        equation = lambda x: exp(log(0.0931) + 0.9135 * log(x))
        row.update(
            ifo_pooled=equation(w),
            ifo_thickest=equation(features["thickest"]),
            ifo_stemwise=fsum(equation(p["r"] * z[2] ** 2 * z[3]) for z in g),
        )
        for k, v in row.items():
            if isinstance(v, str):
                assert v == stored[pid][k]
            else:
                close(v, stored[pid][k])
        rebuilt.append(row)
    return rebuilt


def regression(training, method):
    # Center both predictors and solve the two normal equations explicitly.
    x = [log(q[method]) for q in training]
    z = [log(q["n"]) for q in training]
    y = [log(q["kg"]) for q in training]
    means = list(map(fmean, (x, z, y)))

    def cross(a, b):
        center_a, center_b = fmean(a), fmean(b)
        return fsum((u - center_a) * (v - center_b) for u, v in zip(a, b, strict=True))

    xx, zz, xz, xy, zy = cross(x, x), cross(z, z), cross(x, z), cross(x, y), cross(z, y)
    determinant = xx * zz - xz * xz
    assert determinant > 0
    b = (xy * zz - zy * xz) / determinant
    c = (zy * xx - xy * xz) / determinant
    return (means[2] - b * means[0] - c * means[1], b, c)


def verify_scores(data, results, held, cohort, grouping):
    groups = sorted({p[grouping] for p in data})
    scores = results["cohorts"][cohort][grouping]
    method_names = (*FEATURES, "substituted")
    all_losses = defaultdict(list)
    all_kg = defaultdict(list)
    for group in groups:
        train = [p for p in data if p[grouping] != group]
        test = [p for p in data if p[grouping] == group]
        fold = scores["held_out"][group]
        assert (len(train), len(test)) == (fold["train"], fold["test"])
        losses = defaultdict(list)
        kg_losses = defaultdict(list)
        for method in method_names:
            fitted = "all_heights" if method == "substituted" else method
            reading = "thickest" if method == "substituted" else method
            a, b, c = regression(train, fitted)
            for v, expected in zip((a, b, c), fold["coefficients"][fitted], strict=True):
                close(v, expected)
            for p in test:
                r = held[(cohort, grouping, p["plant_id"])]
                assert (r["site"], r["species"]) == (p["site"], p["species"])
                close(r["n"], p["n"])
                close(r["observed_kg"], p["kg"])
                estimate = a + b * log(p[reading]) + c * log(p["n"])
                close(estimate, r[method + "_log_kg"])
                losses[method].append(abs(estimate - log(p["kg"])))
                kg_losses[method].append(abs(exp(estimate) - p["kg"]))
            avg = fmean(losses[method])
            mae = fmean(kg_losses[method])
            all_losses[method].append(avg)
            all_kg[method].append(mae)
            close(avg, fold["mean_absolute_log_error"][method])
            close(mae, fold["mean_absolute_kg_error"][method])
        close(fmean(losses["thickest"]) - fmean(losses["all_heights"]), fold["paired_one_minus_all"])
    overall = scores["equal_group"]
    for method in method_names:
        close(fmean(all_losses[method]), overall["mean_absolute_log_error"][method])
        close(fmean(all_kg[method]), overall["mean_absolute_kg_error"][method])
    difference = fmean(all_losses["thickest"]) - fmean(all_losses["all_heights"])
    close(difference, overall["paired_one_minus_all"])
    close(exp(difference), overall["ratio_geometric_mean_fold_error"])


def main(path, out):
    plants, stems = read_archive(path)
    scores = json.loads((out / "scores.json").read_text())
    mapped = match_records(plants, stems, 1)
    for scale in (0.5, 1.0, 2.0):
        other = match_records(plants, stems, scale)
        assert other == mapped
        assert scores["linkage"]["tolerance_sensitivity"][str(scale)] == {
            "unique": len(other),
            "same_id": sum(k == v for k, v in other.items()),
        }
    links = csv_rows(out / "linkage.csv")
    assert len({r["plant_id"] for r in links}) == len(links) == len(plants)
    data = prepare(plants, stems, links, mapped, out)
    summary = scores["linkage"]
    assert len(plants) == summary["plant_records"] and sum(map(len, stems.values())) == summary["all_stems"]
    assert Counter(r["status"] for r in links) == summary["statuses"]
    assert (
        sum(abs(float(r["same_id_Db2H"]) / float(r["plant_Db2H"]) - 1) > 0.02 for r in links)
        == summary["same_id_volume_disagrees_over_2pct"]
    )
    published = scores["published_aggregate_check"]
    close(
        100
        * (
            fsum(0.0931 * p["rDb2H"] ** 0.9135 for p in plants.values())
            / fsum(p["AGB"] for p in plants.values())
            - 1
        ),
        published["reproduced_bias_percent"],
    )
    assert published["published_bias_percent"] == 78.76
    readback = csv_rows(out / "held-out.csv")
    held = {(k["cohort"], k["blocking"], k["plant_id"]): k for k in readback}
    total = 0
    for cohort in ("same_id", "all_unique"):
        group = [p for p in data if cohort == "all_unique" or p["status"] == "same_id"]
        total += 2 * len(group)
        s = scores["cohorts"][cohort]
        assert (len(group), sum(p["n"] for p in group)) == (s["plants"], s["stems"])
        assert s["height_readings_omitted"] == s["stems"] - s["plants"]
        assert s["tied_thickest"] == sum(p["ties"] > 1 for p in group)
        assert s["range_stem_count"] == [min(p["n"] for p in group), max(p["n"] for p in group)]
        assert s["species_by_site"] == Counter(p["species"] + "/" + p["site"] for p in group)
        for m, metrics in s["external"].items():
            close(fmean(abs(log(p[m]) - log(p["kg"])) for p in group), metrics["mean_absolute_log_error"])
            close(fmean(abs(p[m] - p["kg"]) for p in group), metrics["mean_absolute_kg_error"])
            close(
                100 * fsum(p[m] - p["kg"] for p in group) / fsum(p["kg"] for p in group),
                metrics["pooled_percent_bias"],
            )
        for grouping in ("site", "species"):
            verify_scores(group, scores, held, cohort, grouping)
        if cohort == "same_id":
            for m, coeff in scores["frozen_primary"].items():
                for v, expected in zip(regression(group, m), coeff, strict=True):
                    close(v, expected)
    assert total == len(held) == len(readback)
    print(
        f"Verified {len(plants)} plant link decisions, {len(data)} compatible predictor sets, "
        f"{total} held-out rows and {total * (len(FEATURES) + 1)} log predictions, plus every fold score, "
        "the external-equation scores and the frozen coefficients."
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    main(args.input, args.results)
