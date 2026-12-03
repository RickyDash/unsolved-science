"""Evaluate the incremental forecast value of early ground light at held-out sites."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

MODEL_NAMES = ("zero", "year_one", "richness", "richness_light")
NAMES = ("intercept", "rich_gap_0", "rich_gap_1", "light_change_pp")


def arrays(rows):
    def col(name):
        return np.array([float(r[name]) for r in rows])
    def gap(kind, visit):
        return col(f"fenced_{kind}_{visit}") - col(f"open_{kind}_{visit}")
    contrast = 100 * (gap("par", 1) - gap("par", 0))
    x = np.column_stack([np.ones(len(rows)), gap("rich", 0), gap("rich", 1), contrast])
    return x, gap("rich", "target")


def fit(x, y, site):
    _, group, counts = np.unique(site, return_inverse=True, return_counts=True)
    weight = np.sqrt(1. / counts[group])
    beta, _, rank, _ = np.linalg.lstsq(weight[:, None] * x, weight * y, rcond=None)
    if rank != x.shape[1]:
        raise ValueError("Unidentifiable training coefficients.")
    return beta


def evaluate(records, name, chronological=False):
    site = np.array([r["site"] for r in records])
    first = np.array([int(r["baseline_year"]) + 1 for r in records])
    last = np.array([int(r["target_year"]) for r in records])
    x, y = arrays(records)
    detail, by_site, training_sizes = [], [], []
    targets = np.unique(site[first >= 2015]) if chronological else np.unique(site)
    for held in targets:
        test = site == held
        train = ~test
        if chronological:
            input_years = np.unique(first[test])
            if len(input_years) != 1:
                raise ValueError("Ambiguous first treatment year at a held-out site.")
            completed = {s for s in np.unique(site[train]) if max(last[site == s]) < input_years[0]}
            train = np.isin(site, sorted(completed))
        training_sizes.append(len(set(site[train])))
        pred = {"zero": np.zeros(sum(test)), "year_one": x[test, 2]}
        for model, columns in (("richness", 3), ("richness_light", 4)):
            beta = fit(x[train, :columns], y[train], site[train])
            pred[model] = x[test, :columns] @ beta
        mae = {m: float(np.mean(np.abs(p - y[test]))) for m, p in pred.items()}
        by_site.append({"scenario": name, "site": held, "blocks": int(sum(test)),
                        "training_sites": training_sizes[-1], **mae, "gain": mae["richness"] - mae["richness_light"]})
        for j, i in enumerate(np.flatnonzero(test)):
            detail.append({"scenario": name, "site": held, "block": records[i]["block"],
                           "observed_gap": int(y[i]), **{m: float(pred[m][j]) for m in MODEL_NAMES}})
    gains = np.array([r["gain"] for r in by_site])
    summary = {
        "sites": len(by_site), "blocks": len(detail), "training_sites_range": [min(training_sizes), max(training_sizes)],
        "equal_site_observed_gap": float(np.mean([np.mean(y[site == s]) for s in targets])),
        "equal_site_mae": {m: float(np.mean([r[m] for r in by_site])) for m in MODEL_NAMES},
        "equal_block_mae": {m: float(np.mean([abs(r[m] - r["observed_gap"]) for r in detail])) for m in MODEL_NAMES},
        "richness_minus_richness_light_mae": float(np.mean(gains)),
        "site_gain_quartiles": np.quantile(gains, [.25, .5, .75]).tolist(),
        "sites_favoring_light": int(sum(gains > 0)), "sites_tied": int(sum(gains == 0)),
    }
    return summary, detail, by_site


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)


def run(source, output):
    with source.open(newline="") as f:
        pairs = list(csv.DictReader(f))
    output.mkdir(parents=True, exist_ok=True)
    forecasts, sites, scores = [], [], {}
    for name, h in (("year5", 5), ("year3", 3), ("year7", 7), ("later_starts_year5", 5)):
        rows = [r for r in pairs if int(r["horizon"]) == h]
        scores[name], pred, group = evaluate(rows, name, name == "later_starts_year5")
        forecasts.extend(pred)
        sites.extend(group)
    main = [r for r in pairs if r["horizon"] == "5"]
    x, y = arrays(main)
    site = np.array([r["site"] for r in main])
    scores["frozen"] = {
        m: dict(zip(NAMES[:k], fit(x[:, :k], y, site).tolist()))
        for m, k in (("richness", 3), ("richness_light", 4))
    }
    scores["species_per_10pp_in_historical_fit"] = 10 * scores["frozen"]["richness_light"]["light_change_pp"]
    write_csv(output / "forecasts.csv", forecasts)
    write_csv(output / "site_errors.csv", sites)
    (output / "scores.json").write_text(json.dumps(scores, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.pairs, args.output)
