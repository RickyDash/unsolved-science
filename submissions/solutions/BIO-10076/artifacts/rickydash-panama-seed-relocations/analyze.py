"""Time-forward, spatially buffered predictions of tagged palm-seed locations."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import gzip
import json
from pathlib import Path

import numpy as np


PANELS = {
    "primary": (50, 0, "utc"),
    "distinct_origin": (0, 0, "utc"),
    "buffer_100m": (100, 0, "utc"),
    "initial_10m": (50, 10, "utc"),
    "local_calendar": (50, 0, "local"),
}
MODELS = ("drift", "vector", "stay", "repeat")


def read_gz(path):
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(path, rows):
    if not rows:
        raise ValueError(f"No rows to write for {path.name}")
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def coordinate(value):
    raw = float(value)
    whole = round(raw)
    if abs(whole - raw) > 1e-5:
        raise ValueError("Unexpected coordinate precision in the reference archive")
    return whole


def prepare(source):
    refs = read_gz(source / "reference.csv.gz")
    events = read_gz(source / "events.csv.gz")
    deployed = {r["animal-id"]: r["deploy-on-date"] for r in refs}
    if len(deployed) != len(refs) or len({r["event-id"] for r in events}) != len(events):
        raise ValueError("Duplicate deployment or event key")
    tracks = defaultdict(lambda: defaultdict(set))
    for row in events:
        tag = row["individual-local-identifier"]
        if (
            row["utm-zone"] != "17N"
            or tag != row["tag-local-identifier"]
            or row["taxon-detail"] != "Astrocaryum standleyanum"
        ):
            raise ValueError("Unexpected tag, projection or species in the field archive")
        point = (coordinate(row["utm-easting"]), coordinate(row["utm-northing"]))
        tracks[tag][row["timestamp"]].add((*point, row["study-local-timestamp"][:10]))
    if tracks.keys() != deployed.keys():
        raise ValueError("Deployment table and tracked seed identities differ")
    cases = []
    counts = Counter()
    all_origins = set()
    clean_origins = set()
    for tag, records in sorted(tracks.items()):
        series = sorted(records.items())
        first_day = series[0][0][:10]
        origin_set = {fix[:2] for fix in series[0][1]}
        all_origins.update(origin_set)
        if first_day != deployed[tag]:
            counts["wrong_deployment_day"] += 1
            continue
        if any(len(fixes) != 1 for _, fixes in series):
            counts["ambiguous_timestamp"] += 1
            continue
        clean_origins.update(origin_set)
        fixes = []
        for stamp, values in series:
            east, north, local_day = next(iter(values))
            if not fixes or (east, north) != fixes[-1][:2]:
                fixes.append((east, north, stamp[:10], local_day))
        if len(fixes) < 3:
            counts["fewer_than_two_relocations"] += 1
            continue
        item = {"seed": tag, "deployment": deployed[tag], "later_fix": int(len(fixes) > 3)}
        for i, (east, north, utc, local) in enumerate(fixes[:3]):
            item.update({f"e{i}": east, f"n{i}": north, f"utc{i}": utc, f"local{i}": local})
        cases.append(item)
    counts["eligible_chains"] = len(cases)
    audit = {
        "events": len(events),
        "deployment_rows": len(refs),
        "distinct_coordinates_at_any_tied_or_untied_first_time": len(all_origins),
        "distinct_origins_on_unambiguous_tracks": len(clean_origins),
        "distinct_origins_on_eligible_chains": len({(c["e0"], c["n0"]) for c in cases}),
        "selection": dict(sorted(counts.items())),
    }
    return cases, audit


def day_number(text):
    return date.fromisoformat(text).toordinal()


def forecast(cases, radius, length_threshold, clock, omit=None):
    rows = [r for r in cases if (r["e0"], r["n0"]) != omit and r[f"{clock}0"] == r["deployment"]]
    origin = np.array([(r["e0"], r["n0"]) for r in rows], dtype=float)
    p1 = np.array([(r["e1"], r["n1"]) for r in rows], dtype=float)
    p2 = np.array([(r["e2"], r["n2"]) for r in rows], dtype=float)
    x, y = p1 - origin, p2 - p1
    known_x = np.linalg.norm(x, axis=1) >= length_threshold
    first_dates = np.array([day_number(r[f"{clock}1"]) for r in rows])
    second_dates = np.array([day_number(r[f"{clock}2"]) for r in rows])
    _, groups = np.unique(origin, axis=0, return_inverse=True)
    estimates = []
    for i in np.flatnonzero(known_x):
        spatial = np.sum((origin - origin[i]) ** 2, axis=1) > radius**2
        train = np.flatnonzero(known_x & spatial & (second_dates < first_dates[i]))
        if len(train) < 12:
            continue
        labels, inv, counts = np.unique(groups[train], return_inverse=True, return_counts=True)
        if len(labels) < 5:
            continue
        weights = 1.0 / counts[inv]
        xm = np.average(x[train], weights=weights, axis=0)
        ym = np.average(y[train], weights=weights, axis=0)
        dx = x[train] - xm
        denom = (weights[:, None] * dx**2).sum()
        beta = float((weights[:, None] * dx * (y[train] - ym)).sum() / denom) if denom else 0.0
        steps = {
            "drift": ym,
            "vector": ym + beta * (x[i] - xm),
            "stay": np.zeros(2),
            "repeat": x[i],
        }
        row = {
            "seed": rows[i]["seed"],
            "e0": rows[i]["e0"],
            "n0": rows[i]["n0"],
            "train_seeds": len(train),
            "train_origins": len(labels),
            "beta": beta,
            "later_fix": rows[i]["later_fix"],
        }
        for model, step in steps.items():
            row[model + "_east"] = float(p1[i, 0] + step[0])
            row[model + "_north"] = float(p1[i, 1] + step[1])
            row[model + "_error2"] = float(np.sum((step - y[i]) ** 2))
        estimates.append(row)
    return estimates, int(sum(known_x))


def summarize(forecasts):
    by_origin = defaultdict(list)
    for row in forecasts:
        by_origin[row["e0"], row["n0"]].append(row)
    if not by_origin:
        raise ValueError("No scored origins in this panel")
    per_origin = []
    for (east, north), seeds in sorted(by_origin.items()):
        record = {"e0": east, "n0": north, "count": len(seeds)}
        for model in MODELS:
            sq = np.asarray([r[model + "_error2"] for r in seeds])
            record[model + "_mse"] = float(sq.mean())
            record[model + "_mean_error"] = float(np.sqrt(sq).mean())
        per_origin.append(record)
    scores = {}
    for model in MODELS:
        scores[model] = {
            "origin_balanced_rms_m": float(
                np.sqrt(np.mean([r[model + "_mse"] for r in per_origin]))
            ),
            "origin_balanced_mean_m": float(
                np.mean([r[model + "_mean_error"] for r in per_origin])
            ),
            "seed_pooled_rms_m": float(np.sqrt(np.mean([r[model + "_error2"] for r in forecasts]))),
        }
    delta = scores["vector"]["origin_balanced_rms_m"] - scores["drift"]["origin_balanced_rms_m"]
    summary = {
        "targets": len(forecasts),
        "origins": len(per_origin),
        "scores": scores,
        "vector_minus_drift_rms_m": delta,
        "origins_with_lower_vector_mse": sum(r["vector_mse"] < r["drift_mse"] for r in per_origin),
        "slope_range": [min(r["beta"] for r in forecasts), max(r["beta"] for r in forecasts)],
    }
    return summary, per_origin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("outdir", type=Path)
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    cases, audit = prepare(args.inputs)
    write_rows(args.outdir / "chains.csv", cases)
    results = {"audit": audit, "panels": {}}
    forecasts = []
    origin_scores = []
    for panel, params in PANELS.items():
        rows, potential = forecast(cases, *params)
        sizes, origins = summarize(rows)
        sizes["candidate_chains"] = potential
        results["panels"][panel] = sizes
        forecasts.extend({"panel": panel, **r} for r in rows)
        origin_scores.extend({"panel": panel, **r} for r in origins)
    main_rows = [r for r in forecasts if r["panel"] == "primary"]
    followed = [r for r in main_rows if r["later_fix"]]
    results["primary_followed_again"] = summarize(followed)[0] if followed else None
    deletions = []
    for east, north in sorted({(r["e0"], r["n0"]) for r in main_rows}):
        rows, _ = forecast(cases, *PANELS["primary"], omit=(east, north))
        loss, _ = summarize(rows)
        deletions.append(
            {
                "omitted_e0": east,
                "omitted_n0": north,
                "targets": loss["targets"],
                "origins": loss["origins"],
                "delta_rms_m": loss["vector_minus_drift_rms_m"],
            }
        )
    results["primary_deletion_range_m"] = [
        min(r["delta_rms_m"] for r in deletions),
        max(r["delta_rms_m"] for r in deletions),
    ]
    write_rows(args.outdir / "forecasts.csv", forecasts)
    write_rows(args.outdir / "origins.csv", origin_scores)
    write_rows(args.outdir / "deletions.csv", deletions)
    (args.outdir / "results.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    for name, s in results["panels"].items():
        print(
            name,
            s["targets"],
            "targets,",
            s["origins"],
            "origins, vector-minus-drift RMS",
            f"{s['vector_minus_drift_rms_m']:+.4f} m",
        )


if __name__ == "__main__":
    main()
