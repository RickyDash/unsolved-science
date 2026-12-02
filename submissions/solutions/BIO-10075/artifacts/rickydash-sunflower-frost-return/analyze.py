"""Freeze demographic-census forecasts of a flowering plant's return and test on the later field plots."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from math import log
from pathlib import Path
from statistics import mean, median
import numpy as np
from scipy.special import expit

ARMS = ("control", "snow.removal")
MODELS = ("constant", "size_stalks", "plus_damage")


def source(path):
    with gzip.open(path, "rt", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def number(raw):
    if raw in (None, "", "NA"):
        return None
    v = float(raw)
    if not np.isfinite(v) or v < 0 or not v.is_integer():
        raise ValueError(f"Unexpected non-count {raw!r}")
    return int(v)


def clean(raw, historical, drop_all_repeated=False):
    target = [
        r for r in raw if not historical or (r["population"] == "mid" and 1998 <= int(r["year"]) <= 2012)
    ]
    grouped = defaultdict(list)
    for r in target:
        key = (r["year"], r["plant.ID"]) if historical else (r["plot"], r["plant.ID"])
        grouped[key].append(r)
    tally = Counter()
    rows = []
    for items in grouped.values():
        r = items[0]
        if len(items) > 1:
            tally["repeated_keys"] += 1
            if any(a != r for a in items[1:]):
                tally["conflicting_keys_omitted"] += 1
                tally["conflicting_rows_omitted"] += len(items)
                continue
            tally["identical_repeated_keys"] += 1
            tally["extra_exact_rows"] += len(items) - 1
            if drop_all_repeated:
                continue
        if r["pflowerT"] != "1":
            tally["no_confirmed_initial_flowering"] += 1
            continue
        size = number(r["sizeT"])
        stalks = number(r["fertilityT" if historical else "fertiliityT"])
        lost = number(r["abort.stalks" if historical else "abort.stalksT"])
        if not size or not stalks or lost is None or lost > stalks or (historical and r["presentT"] != "1"):
            tally["invalid_initial_fields"] += 1
            continue
        code = r["pflowerT1"]
        outcome = int(code) if code in ("0", "1") else None
        count = number(r["fertilityT1"])
        if outcome is not None and count is not None and outcome != int(count > 0):
            outcome = None
            tally["inconsistent_followup"] += 1
        elif outcome is None:
            tally["missing_followup"] += 1
        rows.append(
            dict(
                plant=r["plant.ID"],
                year=int(r["year"]) if historical else 2014,
                pair=0 if historical else int(r["plot.pair"]),
                plot="" if historical else r["plot"],
                arm="historical" if historical else r["treatment"],
                rosettes=size,
                stalks=stalks,
                aborted=lost,
                fraction=lost / stalks,
                outcome=outcome,
            )
        )
    tally.update(
        input_rows=len(raw),
        scope_rows=len(target),
        keys=len(grouped),
        predictor_eligible=len(rows),
        known_outcome=sum(r["outcome"] is not None for r in rows),
    )
    return rows, dict(tally)


def features(rows):
    return np.array([[np.log1p(r["rosettes"]), np.log1p(r["stalks"]), r["fraction"]] for r in rows])


def fit(rows, equal_years=True):
    x = features(rows)
    y = np.array([r["outcome"] for r in rows], float)
    year_counts = Counter(r["year"] for r in rows)
    w = (
        np.array([len(rows) / (len(year_counts) * year_counts[r["year"]]) for r in rows])
        if equal_years
        else np.ones_like(y)
    )
    prevalence = float(np.average(y, weights=w))
    parameters = {"constant": {"p": prevalence}}
    for model, n in (("size_stalks", 2), ("plus_damage", 3)):
        a = x[:, :n]
        center = np.average(a, axis=0, weights=w)
        scale = np.sqrt(np.average((a - center) ** 2, axis=0, weights=w))
        if (scale <= 0).any() or not 0 < prevalence < 1:
            raise ValueError("Insufficient variation for logistic regression")
        design = np.column_stack((np.ones(len(a)), (a - center) / scale))
        ridge = np.diag([0.0] + [1.0] * n)
        coef = np.array([log(prevalence / (1 - prevalence))] + [0.0] * n)
        for _ in range(80):
            pred = expit(design @ coef)
            grad = design.T @ (w * (pred - y)) + ridge @ coef
            hessian = design.T @ ((w * pred * (1 - pred))[:, None] * design) + ridge
            update = np.linalg.solve(hessian, grad)
            coef -= update
            if np.max(np.abs(update)) < 1e-12:
                break
        else:
            raise ValueError("Logistic solver did not converge")
        if np.max(np.abs(design.T @ (w * (expit(design @ coef) - y)) + ridge @ coef)) > 1e-7:
            raise ValueError("Penalized score equation did not converge")
        parameters[model] = {"center": center.tolist(), "scale": scale.tolist(), "coef": coef.tolist()}
    return parameters


def predict(rows, params):
    x = features(rows)
    forecasts = {"constant": np.full(len(rows), params["constant"]["p"])}
    for name, n in (("size_stalks", 2), ("plus_damage", 3)):
        p = params[name]
        z = (x[:, :n] - p["center"]) / p["scale"]
        forecasts[name] = expit(p["coef"][0] + z @ p["coef"][1:])
    return [dict(r, **{m: float(forecasts[m][i]) for m in MODELS}) for i, r in enumerate(rows)]


def groupby(rows, key):
    by = defaultdict(list)
    for r in rows:
        by[r[key]].append(r)
    return dict(sorted(by.items()))


def performance(rows):
    y = np.array([r["outcome"] for r in rows], dtype=float)
    metrics = {"observed": float(y.mean())}
    for m in MODELS:
        p = np.array([r[m] for r in rows])
        metrics[m + "_brier"] = float(np.mean((y - p) ** 2))
        metrics[m + "_logloss"] = float(np.mean(-y * np.log(p) - (1 - y) * np.log1p(-p)))
        metrics[m + "_predicted"] = float(p.mean())
    metrics["damage_minus_base_brier"] = metrics["plus_damage_brier"] - metrics["size_stalks_brier"]
    return metrics


def average(values):
    return {key: mean(v[key] for v in values) for key in values[0]}


def plot_scores(rows):
    known = [r for r in rows if r["outcome"] is not None]
    by_arm = defaultdict(dict)
    pairs = {}
    plot_stats = {}
    for label, group in groupby(known, "plot").items():
        pkeys = {(r["pair"], r["arm"]) for r in group}
        if len(pkeys) != 1:
            raise ValueError("Ambiguous field plot")
        pair, arm = pkeys.pop()
        if arm not in ARMS or arm in by_arm[pair]:
            raise ValueError("Unexpected plot pair or treatment")
        stats = performance(group)
        by_arm[pair][arm] = stats
        plot_stats[label] = {"n": len(group), "pair": pair, "arm": arm, **stats}
    complete = sorted(p for p in by_arm if set(by_arm[p]) == set(ARMS))
    if not complete:
        raise ValueError("No complete field pairs")
    for pair in complete:
        pairs[str(pair)] = average([by_arm[pair][arm] for arm in ARMS])
    return {
        "complete_pairs": complete,
        "scored_plants": sum(r["pair"] in complete for r in known),
        "primary": average(list(pairs.values())),
        "by_pair": pairs,
        "by_plot": plot_stats,
        "by_arm": {a: average([by_arm[p][a] for p in complete]) for a in ARMS},
        "pooled_plant": performance([r for r in known if r["pair"] in complete]),
    }


def within_plot(rows):
    data = {}
    for site, gr in groupby([r for r in rows if r["outcome"] is not None], "plot").items():
        yes = [r for r in gr if r["outcome"] == 1]
        no = [r for r in gr if r["outcome"] == 0]
        if not yes or not no:
            continue
        site_result = {}
        for model in ("size_stalks", "plus_damage"):
            diff = np.subtract.outer([r[model] for r in yes], [r[model] for r in no])
            site_result[model] = float(np.mean((diff > 1e-12) + 0.5 * (np.abs(diff) <= 1e-12)))
        data[site] = site_result
    return {"plots": data, "means": average(list(data.values())) if data else None}


def missing_bounds(rows):
    endpoints = {}
    for site, gr in groupby(rows, "plot").items():
        ranges = []
        for r in gr:
            ys = (0, 1) if r["outcome"] is None else (r["outcome"],)
            values = [(r["plus_damage"] - y) ** 2 - (r["size_stalks"] - y) ** 2 for y in ys]
            ranges.append((min(values), max(values)))
        endpoints[(gr[0]["pair"], gr[0]["arm"])] = np.mean(ranges, axis=0)
    pairs = [p for p in sorted({p for p, _ in endpoints}) if all((p, a) in endpoints for a in ARMS)]
    means = np.mean([endpoints[p, a] for p in pairs for a in ARMS], axis=0)
    return {
        "missing": sum(r["outcome"] is None for r in rows),
        "pairs": pairs,
        "min": float(means[0]),
        "max": float(means[1]),
    }


def plot_mean_diagnostic(rows, params, individual_scores):
    """Keep each plant's size and stalk count, replacing its damage by its plot mean."""
    substituted = []
    exposure = {}
    for plot, group in groupby(rows, "plot").items():
        mean_damage = mean(r["fraction"] for r in group)
        substituted.extend(dict(r, fraction=mean_damage) for r in group)
        exposure[plot] = {
            "n": len(group),
            "zero_loss": sum(r["aborted"] == 0 for r in group),
            "full_loss": sum(r["aborted"] == r["stalks"] for r in group),
            "mean_fraction": mean_damage,
        }
    scores = plot_scores(predict(substituted, params))

    def comparison(actual, shared):
        return {
            "plot_mean_damage_brier": shared["plus_damage_brier"],
            "individual_minus_plot_mean_brier": actual["plus_damage_brier"] - shared["plus_damage_brier"],
        }

    return {
        "primary": comparison(individual_scores["primary"], scores["primary"]),
        "by_arm": {a: comparison(individual_scores["by_arm"][a], scores["by_arm"][a]) for a in ARMS},
        "exposure_by_plot": exposure,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("input"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    hist = source(args.input / "history.csv.gz")
    natural, h_audit = clean(hist, True)
    test, e_audit = clean(source(args.input / "experiment.csv.gz"), False)
    train = [r for r in natural if r["outcome"] is not None]
    params = fit(train)
    predicted = predict(test, params)
    summary = plot_scores(predicted)
    drop_year = {}
    years = groupby(train, "year")
    for y in years:
        sub = [r for r in train if r["year"] != y]
        drop_year[str(y)] = plot_scores(predict(test, fit(sub)))["primary"]["damage_minus_base_brier"]
    no_repeats, _ = clean(hist, True, True)
    no_repeats = [r for r in no_repeats if r["outcome"] is not None]
    bounds = {
        v: [min(r[v] for r in train), max(r[v] for r in train)] for v in ("rosettes", "stalks", "fraction")
    }
    covered = [r for r in predicted if all(lo <= r[var] <= hi for var, (lo, hi) in bounds.items())]
    r0, s0 = median(r["rosettes"] for r in train), median(r["stalks"] for r in train)
    risk = predict([{"rosettes": r0, "stalks": s0, "fraction": v} for v in (0.0, 1.0)], params)
    support = {
        str(y): {
            "known": len(rs),
            "unique_plants": len({r["plant"] for r in rs}),
            "mean_loss_fraction": mean(r["fraction"] for r in rs),
            "flowering_fraction": mean(r["outcome"] for r in rs),
        }
        for y, rs in years.items()
    }
    report = {
        "audit": {"historical": h_audit, "experiment": e_audit},
        "parameters": params,
        "historical_unique_plants": len({r["plant"] for r in train}),
        "training_years": support,
        "median_plant": {
            "rosettes": r0,
            "stalks": s0,
            "p_zero_loss": risk[0]["plus_damage"],
            "p_full_loss": risk[1]["plus_damage"],
        },
        "holdout": summary,
        "within_plot_ranking": within_plot(predicted),
        "missing_outcome_bounds": missing_bounds(predicted),
        "posthoc_plot_mean_diagnostic": plot_mean_diagnostic(test, params, summary),
        "sensitivity": {
            "leave_one_training_year": drop_year,
            "leave_one_test_pair": {
                str(pair): plot_scores([r for r in predicted if r["pair"] != pair])["primary"][
                    "damage_minus_base_brier"
                ]
                for pair in summary["complete_pairs"]
            },
            "plant_weighted_fit": plot_scores(predict(test, fit(train, False)))["primary"],
            "omit_any_repeated_historical_key": {
                "n_training": len(no_repeats),
                "metrics": plot_scores(predict(test, fit(no_repeats)))["primary"],
            },
            "historical_numeric_ranges": bounds,
            "within_historical_range": plot_scores(covered)["primary"],
            "within_range_n": sum(r["outcome"] is not None for r in covered),
        },
    }
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "predictions.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=predicted[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(predicted)
    (args.out / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(
        "observational training records",
        len(train),
        "held-out plants",
        summary["scored_plants"],
        "pairs",
        len(summary["complete_pairs"]),
    )
    print("Brier", {m: summary["primary"][m + "_brier"] for m in MODELS})


if __name__ == "__main__":
    main()
