"""Independent archive selection in SQLite and logistic fits by two root searches."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
from zipfile import ZipFile

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit, logit


def select_source(path):
    if sha256(path.read_bytes()).hexdigest() != "a09a2e582d2d334170f9b0a7a4115fdcac1587b951619df6f3390affb2dfa57e":
        raise ValueError("Unexpected source archive.")
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE tree (id INTEGER PRIMARY KEY, event INTEGER, taxon TEXT,
                           height REAL, season TEXT, loss INTEGER CHECK(loss IN (0,1)));
        CREATE TABLE event (id INTEGER PRIMARY KEY, place TEXT, season TEXT);
        CREATE TABLE landscape_trial (id INTEGER);
    """)
    with ZipFile(path) as archive:
        def reader(member):
            return csv.DictReader(io.StringIO(archive.read(member).decode()))

        db.executemany("INSERT INTO tree VALUES (?,?,?,?,?,?)",
                       ((r[""], r["fireid"], r["SPECIES"], r["HT"], r["FIRESEASON"], r["killbin"])
                        for r in reader("data/topkill_dataset_pfe_lfe_fireid.csv")))
        db.executemany("INSERT INTO event VALUES (?,?,?)",
                       ((r["fireid"], r["Location"], r["FIRESEASON"])
                        for r in reader("data/pfe_and_lfe_fires.csv")))
        db.executemany("INSERT INTO landscape_trial VALUES (?)",
                       ((r["fireid"],) for r in reader("data/interim/topkill_afsaal_dataset_final_fireid_subset.csv")))
    selected = db.execute("""
        SELECT t.id, e.id, e.place, t.taxon, t.height, CASE t.loss WHEN 0 THEN 1 ELSE 0 END
        FROM tree AS t JOIN event AS e ON t.event = e.id
        WHERE t.season = 'DRY' AND e.season = t.season
          AND t.height BETWEEN 0.5 AND 3.5
          AND t.event NOT IN (SELECT id FROM landscape_trial)
        ORDER BY t.id
    """).fetchall()
    db.close()
    return selected


def profile_fit(x, y, weights):
    """For each slope solve the intercept score, then solve the slope score."""
    weights = weights / weights.sum()
    base = logit(np.dot(y, weights))
    if np.ptp(x) == 0:
        return base, 0.0

    def intercept(slope):
        offset = slope * x
        return brentq(lambda a: weights @ (expit(a + offset) - y),
                      base - max(offset) - 1, base - min(offset) + 1, xtol=2e-13)

    def score(slope):
        residual = expit(intercept(slope) + slope * x) - y
        return weights @ (residual * x) + 1e-8 * slope

    if score(0) >= 0:
        return base, 0.0
    upper = 1.0
    while score(upper) < 0:
        upper *= 2
    slope = brentq(score, 0, upper, xtol=2e-13)
    return intercept(slope), slope


def check(source, packet):
    obs = select_source(source)
    with (packet / "input/records.csv").open() as f:
        supplied = [(int(r["record"]), int(r["fire"]), r["landscape"], r["species"],
                     float(r["height_m"]), int(r["stem_persisted"])) for r in csv.DictReader(f)]
    if obs != supplied:
        raise ValueError("Independent source reconciliation failed.")
    published = json.loads((packet / "results/scores.json").read_text())
    with (packet / "results/forecasts.csv").open() as f:
        individual = {int(r["record"]): r for r in csv.DictReader(f)}
    with (packet / "results/fire_scores.csv").open() as f:
        fire_table = {(r["scenario"], int(r["fire"])): r for r in csv.DictReader(f)}
    max_p = max_loss = max_parameter = 0.0
    models = ("constant", "continuous", "onset_1m", "onset_2m")
    verified_events = set()
    for scenario in ("primary", "held_out_landscape", "height_to_3_5m"):
        rows = [r for r in obs if r[4] <= (3.5 if scenario == "height_to_3_5m" else 2.54)]
        event = np.array([r[1] for r in rows])
        holdout = np.array([r[2] if scenario == "held_out_landscape" else r[1] for r in rows])
        h = np.array([r[4] for r in rows])
        y = np.array([r[5] for r in rows])
        unique_events, inverse, counts = np.unique(event, return_inverse=True, return_counts=True)
        row_weights = 1.0 / counts[inverse]
        by_model = {}
        for model in models:
            x = {"constant": np.zeros(len(h)), "continuous": np.log(h),
                 "onset_1m": np.log(np.maximum(1., h)),
                 "onset_2m": np.log(np.maximum(1., h / 2))}[model]
            predicted = np.zeros(len(y))
            for group in set(holdout):
                test = holdout == group
                a, b = profile_fit(x[~test], y[~test], row_weights[~test])
                predicted[test] = expit(a + b * x[test])
            squared = (predicted - y) ** 2
            by_model[model] = np.array([squared[event == f].mean() for f in unique_events])
            for fire in unique_events:
                key = (scenario, int(fire))
                verified_events.add(key)
                fr = fire_table[key]
                part = event == fire
                if (int(fr["n"]), int(fr["stem_persisted"])) != (int(part.sum()), int(sum(y[part]))):
                    raise ValueError("Fire denominators or fates disagree.")
                max_loss = max(max_loss, abs(float(squared[part].mean()) - float(fr[model])))
            for agg, loss in [("equal_fire_brier", np.average(squared, weights=row_weights)),
                              ("stem_weighted_brier", squared.mean())]:
                max_loss = max(max_loss, abs(loss - published[scenario][agg][model]))
            if scenario == "primary":
                target = [float(individual[r[0]][model]) for r in rows]
                max_p = max(max_p, float(np.max(np.abs(predicted - target))))
                if model in ("continuous", "onset_2m"):
                    calculated = profile_fit(x, y, row_weights)
                    frozen = published["future_coefficients"][model]
                    max_parameter = max(max_parameter, abs(calculated[0] - frozen["intercept"]),
                                        abs(calculated[1] - frozen["slope"]))
        difference = by_model["onset_2m"] - by_model["continuous"]
        saved = published[scenario]
        max_loss = max(max_loss, abs(difference.mean() - saved["onset_2m_minus_continuous"]),
                       np.max(np.abs(np.quantile(difference, [.25, .5, .75]) - saved["fire_gain_q25_median_q75"])))
        if (int(sum(difference > 0)), int(sum(difference == 0))) != (saved["fires_favoring_continuous"], saved["fires_tied"]):
            raise ValueError("Fire direction counts disagree.")
        places = {r[1]: r[2] for r in rows}
        for site, mean_gain in saved["landscape_mean_fire_gains"].items():
            avg = np.mean([g for f, g in zip(unique_events, difference) if places[f] == site])
            max_loss = max(max_loss, abs(avg - mean_gain))
        if scenario == "primary":
            masks = (h < 1, (h >= 1) & (h < 2), h >= 2)
            for mask, b in zip(masks, published["primary_bands"]):
                if (int(mask.sum()), int(y[mask].sum())) != (b["n"], b["persisted"]):
                    raise ValueError("Height band counts disagree.")
    if set(fire_table) != verified_events or len(individual) != sum(r[4] <= 2.54 for r in obs):
        raise ValueError("Unexpected saved forecast or event.")
    if max_p > 1e-6 or max_loss > 1e-7 or max_parameter > 1e-5:
        raise ValueError(f"Fits diverge: {max_p}, {max_loss}, {max_parameter}")
    return {"source_records_reconciled": len(obs), "primary_records_checked": len(individual),
            "primary_probabilities_checked": len(individual) * len(models),
            "event_score_rows_checked": len(verified_events), "event_model_scores_checked": len(verified_events) * len(models),
            "model_scores_by_scenario_and_weighting_checked": 3 * 2 * len(models),
            "max_probability_difference": round(max_p, 11), "max_event_or_summary_brier_difference": round(float(max_loss), 11),
            "max_frozen_coefficient_difference": round(float(max_parameter), 11)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--packet", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = json.dumps(check(args.zip, args.packet), indent=2, allow_nan=False) + "\n"
    if args.out:
        args.out.write_text(report)
    print(report, end="")
