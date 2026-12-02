"""Score the original Fairbanks viability forecasts on the 24.7-year field recovery."""

from argparse import ArgumentParser
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import fmean

METHODS = ("curve", "last", "updated", "zero")
PAIRS = {
    "curve_minus_last": ("curve", "last"),
    "curve_minus_updated": ("curve", "updated"),
    "last_minus_updated": ("last", "updated"),
}


def load(path):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    for p in rows:
        for field in ("B", "R", "original_19_7", "retabulated_19_7", "observed_24_7", "se_24_7"):
            p[field] = float(p[field])
        p["planned_packets"] = int(p["planned_packets"])
    assert len(rows) == len({(p["species"], p["depth_cm"]) for p in rows}) == 21
    groups = defaultdict(set)
    for p in rows:
        groups[p["species"]].add(p["depth_cm"])
        assert p["planned_packets"] == (8 if p["depth_cm"] == "pooled" else 4)
        assert 0 < p["R"] < 1 and p["B"] > 0
    assert len(groups) == 17 and all(v in ({"pooled"}, {"2", "15"}) for v in groups.values())
    return rows


def integer_mean(value, bags):
    """Identify a bag-average count from a printed tenth when the bag denominator is known."""
    centers = [k / bags for k in range(100 * bags + 1) if abs(k / bags - value) <= 0.05000000001]
    if len(centers) != 1:
        raise ValueError(f"{value} with {bags} bags identifies {len(centers)} possible means")
    return centers[0]


def predict(rows, use_later_table=False, integer=False):
    values = []
    for p in rows:
        v = p["retabulated_19_7"] if use_later_table else p["original_19_7"]
        y = p["observed_24_7"]
        if integer:
            v = integer_mean(v, p["planned_packets"])
            y = integer_mean(y, p["planned_packets"])
        preds = {"curve": p["B"] * p["R"] ** 24.7, "last": v, "updated": v * p["R"] ** 5, "zero": 0.0}
        values.append(
            {
                "species": p["species"],
                "depth_cm": p["depth_cm"],
                "observed": y,
                "observed_se": p["se_24_7"],
                **preds,
                **{f"{m}_absolute_error": abs(z - y) for m, z in preds.items()},
            }
        )
    return values


def species_groups(rows):
    groups = defaultdict(list)
    for p in rows:
        groups[p["species"]].append(p)
    return groups


def loss_summary(groups):
    scores = {}
    for method in METHODS:

        def errors(g):
            return [p[method] - p["observed"] for p in g]

        signed = fmean(fmean(errors(g)) for g in groups)
        mae = fmean(fmean(abs(z) for z in errors(g)) for g in groups)
        mse = fmean(fmean(z * z for z in errors(g)) for g in groups)
        scores[method] = {
            "mean_absolute_error": mae,
            "mean_signed_error": signed,
            "root_mean_squared_error": math.sqrt(mse),
        }
    differences = {
        k: scores[a]["mean_absolute_error"] - scores[b]["mean_absolute_error"]
        for k, (a, b) in PAIRS.items()
    }
    return {"methods": scores, "differences": differences}


def score_rows(r):
    groups = species_groups(r)
    return {
        "equal_species": loss_summary(list(groups.values())),
        "equal_rows": loss_summary([r]),
        "by_species": {s: loss_summary([g]) for s, g in groups.items()},
        "omit_one_species": {
            s: loss_summary([g for t, g in groups.items() if t != s])["differences"] for s in groups
        },
    }


def interval(v, margin, ceiling):
    return max(0, v - margin), min(ceiling, v + margin)


def abs_range(pred, obs):
    return max(0.0, pred[0] - obs[1], obs[0] - pred[1]), max(abs(pred[1] - obs[0]), abs(obs[1] - pred[0]))


def rounding_bounds(rows):
    """Conservative componentwise bounds under last-displayed-digit rounding."""
    groups = defaultdict(list)
    for r in rows:
        b = (r["B"] - 0.05, r["B"] + 0.05)
        rate = interval(r["R"], 0.005, 1)
        last = interval(r["original_19_7"], 0.05, 100)
        observed = interval(r["observed_24_7"], 0.05, 100)
        pred = {
            "curve": (b[0] * rate[0] ** 24.7, b[1] * rate[1] ** 24.7),
            "last": last,
            "updated": (last[0] * rate[0] ** 5, last[1] * rate[1] ** 5),
            "zero": (0, 0),
        }
        loss = {m: abs_range(pred[m], observed) for m in METHODS}
        groups[r["species"]].append(loss)

    def species_mean(m, index):
        return fmean(fmean(p[m][index] for p in cells) for cells in groups.values())

    intervals = {m: [species_mean(m, 0), species_mean(m, 1)] for m in METHODS}
    return {
        "mean_absolute_error": intervals,
        "differences": {
            key: [intervals[a][0] - intervals[b][1], intervals[a][1] - intervals[b][0]]
            for key, (a, b) in PAIRS.items()
        },
    }


def save_rows(path, records):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def run(source, out):
    rows = load(source)
    data = predict(rows)
    primary = score_rows(data)
    comparison = [
        (p["species"], p["depth_cm"], p["original_19_7"], p["retabulated_19_7"])
        for p in rows
        if p["original_19_7"] != p["retabulated_19_7"]
    ]
    sums = {}
    for label, records in [
        ("primary", data),
        ("later_early_table", predict(rows, use_later_table=True)),
        ("integer_means", predict(rows, integer=True)),
    ]:
        sums[label] = score_rows(records) if label != "primary" else primary
    results = {
        "scope": {
            "species": len(species_groups(rows)),
            "table_rows": len(rows),
            "planned_packets_per_census": sum(p["planned_packets"] for p in rows),
            "initial_seeds_in_planned_packets_per_census": 100 * sum(p["planned_packets"] for p in rows),
            "positive_mean_at_24_7": sum(p["observed_24_7"] > 0 for p in rows),
            "positive_species_at_24_7": len({p["species"] for p in rows if p["observed_24_7"] > 0}),
            "retabulated_early_values": comparison,
        },
        **sums,
        "rounding_bounds": rounding_bounds(rows),
    }
    # Post-score illustration. Both alternatives print as 0.98 at two decimals.
    examples = {}
    for rate in (0.976, 0.984):
        perturbed = [dict(row, R=rate) if row["species"] == "American dragonhead" else row for row in rows]
        examples[str(rate)] = loss_summary(list(species_groups(predict(perturbed)).values()))["differences"]
    results["dragonhead_rate_examples"] = examples
    out.mkdir(parents=True, exist_ok=True)
    save_rows(out / "predictions.csv", data)
    (out / "scores.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.input, args.out)
