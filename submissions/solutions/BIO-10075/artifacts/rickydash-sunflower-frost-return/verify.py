"""Rebuild the held-out forecasts from the published field tables with pandas and scikit-learn."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

MODELS = ("constant", "size_stalks", "plus_damage")


def raw_table(folder, stem):
    plain = folder / (stem + ".csv")
    return pd.read_csv(
        plain if plain.exists() else folder / (stem + ".csv.gz"), dtype=str, keep_default_na=False
    )


def field_records(raw, historical, omit_repeats=False):
    if historical:
        rows = raw.loc[raw.population.eq("mid") & raw.year.astype(int).between(1998, 2012)].copy()
        key = ["year", "plant.ID"]
        stalk, aborted = "fertilityT", "abort.stalks"
    else:
        rows = raw.copy()
        key = ["plot", "plant.ID"]
        stalk, aborted = "fertiliityT", "abort.stalksT"
    if not omit_repeats:
        rows = rows.drop_duplicates()
    rows = rows.loc[~rows.duplicated(key, keep=False)]
    rows = rows.loc[rows.pflowerT.eq("1")]
    if historical:
        rows = rows.loc[rows.presentT.eq("1")]
    values = rows[["sizeT", stalk, aborted, "pflowerT1", "fertilityT1"]].apply(
        pd.to_numeric, errors="coerce"
    )
    values.columns = ["rosettes", "stalks", "aborted", "outcome", "next_stalks"]
    baseline = values[["rosettes", "stalks", "aborted"]]
    valid = (
        baseline.notna().all(axis=1)
        & baseline.mod(1).eq(0).all(axis=1)
        & values.rosettes.gt(0)
        & values.stalks.gt(0)
        & values.aborted.between(0, values.stalks)
    )
    values = values.loc[valid].copy()
    consistent = values.outcome.isin([0, 1]) & (
        values.next_stalks.isna() | values.next_stalks.gt(0).eq(values.outcome)
    )
    values.loc[~consistent, "outcome"] = np.nan
    cols = rows.loc[values.index]
    values["plant"] = cols["plant.ID"]
    values["year"] = cols.year.astype(int) if historical else 2014
    values["fraction"] = values.aborted.div(values.stalks)
    if not historical:
        values["arm"] = cols.treatment
        values["plot"] = cols["plot"]
        values["pair"] = cols["plot.pair"].astype(int)
    return values.reset_index(drop=True)


def forecast(train, test, equal_year=True):
    y = train.outcome.to_numpy()
    w = (
        len(train) / (train.year.nunique() * train.groupby("year").year.transform("size")).to_numpy()
        if equal_year
        else np.ones(len(train))
    )

    def matrix(frame):
        return np.column_stack([np.log1p(frame.rosettes), np.log1p(frame.stalks), frame.fraction])

    x, xt = matrix(train), matrix(test)
    # Explicit normalized frequency weights and second moment give the training-only transform.
    weights = w / w.sum()
    center = weights @ x
    scale = np.sqrt(weights @ ((x - center) ** 2))
    out = test.copy()
    out["constant"] = float(weights @ y)
    for width, model in ((2, "size_stalks"), (3, "plus_damage")):
        xz = ((x - center) / scale)[:, :width]
        zt = ((xt - center) / scale)[:, :width]
        lr = LogisticRegression(C=1.0, solver="newton-cholesky", tol=1e-12, max_iter=100)
        lr.fit(xz, y, sample_weight=w)
        out[model] = lr.predict_proba(zt)[:, 1]
    return out


def losses(frame):
    out = frame[["pair", "arm", "plot"]].copy()
    y = frame.outcome
    out["observed"] = y
    for model in MODELS:
        p = frame[model]
        out[model + "_predicted"] = p
        out[model + "_brier"] = (p - y) ** 2
        out[model + "_logloss"] = -np.where(y.eq(1), np.log(p), np.log1p(-p))
    out["damage_minus_base_brier"] = out.plus_damage_brier - out.size_stalks_brier
    return out


def panels(predictions):
    scored = losses(predictions.dropna(subset=["outcome"]))
    plots = scored.groupby(["pair", "arm", "plot"]).mean()
    assert plots.index.droplevel("plot").is_unique
    assert all(count == 2 for count in plots.groupby(level="pair").size())
    return (plots, plots.groupby(level="pair").mean(), plots.groupby(level="arm").mean())


def match(calculated, expected):
    np.testing.assert_allclose(calculated, expected, rtol=0, atol=1e-8)


def check_metrics(calc, recorded):
    for metric, val in calc.items():
        match(val, recorded[metric])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("input"), help="Original CSV or lossless csv.gz")
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()
    saved = json.loads((args.results / "results.json").read_text())
    history = raw_table(args.input, "history")
    scope = history.loc[history.population.eq("mid") & history.year.astype(int).between(1998, 2012)]
    identity = ["year", "plant.ID"]
    multiples = scope.groupby(identity).size()
    distinct = scope.drop_duplicates().groupby(identity).size()
    history_audit = saved["audit"]["historical"]
    assert len(scope) == history_audit["scope_rows"]
    assert multiples.gt(1).sum() == history_audit["repeated_keys"]
    assert distinct.gt(1).sum() == history_audit["conflicting_keys_omitted"]
    assert multiples[distinct.gt(1)].sum() == history_audit["conflicting_rows_omitted"]
    assert (multiples[distinct.eq(1)] - 1).sum() == history_audit["extra_exact_rows"]
    eligible = field_records(history, True)
    train = eligible.dropna(subset=["outcome"])
    test = field_records(raw_table(args.input, "experiment"), False)
    for data, label in [(eligible, "historical"), (test, "experiment")]:
        assert len(data) == saved["audit"][label]["predictor_eligible"]
        assert data.outcome.notna().sum() == saved["audit"][label]["known_outcome"]
    assert train.plant.nunique() == saved["historical_unique_plants"]
    for yr, group in train.groupby("year"):
        expected = saved["training_years"][str(yr)]
        assert len(group) == expected["known"]
        match(
            [group.fraction.mean(), group.outcome.mean()],
            [expected["mean_loss_fraction"], expected["flowering_fraction"]],
        )
    pred = forecast(train, test)
    median_plant = pd.DataFrame(
        {
            "rosettes": [train.rosettes.median()] * 2,
            "stalks": [train.stalks.median()] * 2,
            "fraction": [0.0, 1.0],
        }
    )
    median_forecast = forecast(train, median_plant).plus_damage.to_numpy()
    match(median_forecast, [saved["median_plant"][k] for k in ("p_zero_loss", "p_full_loss")])
    key = ["plot", "plant"]
    assert not pred.duplicated(key).any()
    actual = pred.set_index(key).sort_index()
    stored = (
        pd.read_csv(args.results / "predictions.csv", dtype={"plot": str, "plant": str})
        .set_index(key)
        .sort_index()
    )
    assert actual.index.equals(stored.index) and actual.arm.equals(stored.arm)
    cols = ["pair", "year", "rosettes", "stalks", "aborted", "fraction", "outcome", *MODELS]
    match(actual[cols], stored[cols])
    plots, pairs, arms = panels(pred)
    report = saved["holdout"]
    check_metrics(pairs.mean(), report["primary"])
    check_metrics(losses(pred).drop(columns=["pair", "arm", "plot"]).mean(), report["pooled_plant"])
    for (_, _, plot), row in plots.iterrows():
        check_metrics(row, report["by_plot"][plot])
    for pair, row in pairs.iterrows():
        check_metrics(row, report["by_pair"][str(pair)])
    for arm, row in arms.iterrows():
        check_metrics(row, report["by_arm"][arm])
    auc_values = {model: [] for model in MODELS[1:]}
    for plot, g in pred.groupby("plot"):
        if g.outcome.nunique() == 2:
            for model in MODELS[1:]:
                value = roc_auc_score(g.outcome, g[model])
                match(value, saved["within_plot_ranking"]["plots"][plot][model])
                auc_values[model].append(value)
        else:
            assert plot not in saved["within_plot_ranking"]["plots"]
        exposure = saved["posthoc_plot_mean_diagnostic"]["exposure_by_plot"][plot]
        match(
            [len(g), g.fraction.mean(), g.fraction.eq(0).sum(), g.fraction.eq(1).sum()],
            [exposure[k] for k in ("n", "mean_fraction", "zero_loss", "full_loss")],
        )
    for model, values in auc_values.items():
        match(np.mean(values), saved["within_plot_ranking"]["means"][model])
    sens = saved["sensitivity"]
    for year in train.year.unique():
        delta = panels(forecast(train.loc[train.year.ne(year)], test))[1].damage_minus_base_brier.mean()
        match(delta, sens["leave_one_training_year"][str(year)])
    for pair in pairs.index:
        match(pairs.drop(pair).damage_minus_base_brier.mean(), sens["leave_one_test_pair"][str(pair)])
    check_metrics(panels(forecast(train, test, equal_year=False))[1].mean(), sens["plant_weighted_fit"])
    unique_only = field_records(history, True, omit_repeats=True).dropna(subset=["outcome"])
    assert len(unique_only) == sens["omit_any_repeated_historical_key"]["n_training"]
    check_metrics(
        panels(forecast(unique_only, test))[1].mean(), sens["omit_any_repeated_historical_key"]["metrics"]
    )
    coverage = np.ones(len(pred), dtype=bool)
    for col in ("rosettes", "stalks", "fraction"):
        low, high = train[col].min(), train[col].max()
        match([low, high], sens["historical_numeric_ranges"][col])
        coverage &= pred[col].between(low, high)
    assert coverage.sum() == sens["within_range_n"]
    check_metrics(panels(pred.loc[coverage])[1].mean(), sens["within_historical_range"])
    assert test.outcome.isna().sum() == saved["missing_outcome_bounds"]["missing"] == 0
    delta = pairs.damage_minus_base_brier.mean()
    match([delta, delta], [saved["missing_outcome_bounds"][k] for k in ("min", "max")])
    shared = test.copy()
    shared["fraction"] = test.groupby("plot").fraction.transform("mean")
    _, avg_pairs, avg_arms = panels(forecast(train, shared))
    diag = saved["posthoc_plot_mean_diagnostic"]
    for individual, substituted, block in [(pairs.mean(), avg_pairs.mean(), diag["primary"])] + [
        (arms.loc[a], avg_arms.loc[a], diag["by_arm"][a]) for a in arms.index
    ]:
        match(substituted.plus_damage_brier, block["plot_mean_damage_brier"])
        match(
            individual.plus_damage_brier - substituted.plus_damage_brier,
            block["individual_minus_plot_mean_brier"],
        )
    print(
        f"Independent fit verified {len(train)} training records, {len(pred)} held-out plants, "
        f"{len(plots)} plots, {len(pairs)} pair scores and {train.year.nunique()} year omissions."
    )
    print(
        f"Individual damage minus size/stalk Brier: {delta:+.8f}; "
        f"individual minus shared plot damage: {diag['primary']['individual_minus_plot_mean_brier']:+.8f}"
    )


if __name__ == "__main__":
    main()
