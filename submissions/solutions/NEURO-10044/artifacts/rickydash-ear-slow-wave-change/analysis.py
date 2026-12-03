"""Reproduce the prespecified held-out comparison with participant-balanced errors."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path

import numpy as np

from epochs import night
from timing import landmark_errors
from waveio import HERE, Store


def write_json(path, data):
    Path(path).write_text(
        json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


def acquire(cache, expected, workers, studies=("EESM19", "EESM23")):
    store = Store(Path(cache), expected)
    levels = json.loads(store.metadata("EESM19", "task-sleep_events.json"))
    if any(levels[name]["levels"]["s4"] != "N2" for name in ("Scoring1", "Scoring2")):
        raise ValueError("Unexpected EESM19 stage definition")
    if "EESM23" in studies:
        levels = json.loads(
            store.metadata("EESM23", "task-sleep_acq-scoring_events.json")
        )
        if levels["scoring_idx"]["Levels"]["4"] != "N2":
            raise ValueError("Unexpected EESM23 stage definition")
    jobs = [
        (study, subject, session)
        for study in studies
        for subject in store.catalog[study]["subjects"]
        for session in ("ses-001", "ses-002")
    ]

    def measure(job):
        return "/".join(job), night(store, *job)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        # If a public source drops the connection, let the other nights complete
        # and populate the cache before surfacing the error for an exact replay.
        futures = [pool.submit(measure, job) for job in jobs]
    measured = dict(future.result() for future in futures)
    if expected is not None and store.used != expected:
        raise ValueError("Fragment inventory differs from the pinned inventory")
    return measured, store


def feature_digest(measured):
    # Only a digest and cohort-level summaries leave the local analysis.
    units = []
    for key, record in sorted(measured.items()):
        values = [
            None
            if record.get(field) is None
            else [round(float(v), 6) for v in record[field]]
            for field in ("primary", "alternate", "frontal")
        ]
        units.append(
            [
                key,
                record["status"],
                record["available"],
                record.get("sample_starts"),
                record.get("ear_leads"),
                record.get("paired_counts"),
                values,
            ]
        )
    return hashlib.sha256(json.dumps(units, separators=(",", ":")).encode()).hexdigest()


def grouped(measured, study, field, cols=(0, 1)):
    persons = defaultdict(list)
    for key, record in sorted(measured.items()):
        cohort, person, _ = key.split("/")
        value = record.get(field)
        if cohort == study and value is not None:
            persons[person].append([value[i] for i in cols])
    return [np.asarray(values) for values in persons.values()]


def moments(persons):
    stats = []
    for records in persons:
        x, y = records.T
        stats.append(
            [x.mean(), y.mean(), (x * x).mean(), (x * y).mean(), (y * y).mean()]
        )
    return np.asarray(stats)


def fit(stats):
    x, y, xx, xy, _ = stats.T
    var = xx - x * x
    slope = np.divide(xy - x * y, var, out=np.zeros_like(var), where=var > 1e-12)
    return y - slope * x, slope


def rmse(stats, intercept, slope):
    x, y, xx, xy, yy = stats.T
    mse = (
        yy
        + intercept**2
        + slope**2 * xx
        + 2 * intercept * slope * x
        - 2 * intercept * y
        - 2 * slope * xy
    )
    return np.sqrt(np.maximum(0, mse))


def training_calibrations(measured):
    training = {k: v for k, v in measured.items() if k.startswith("EESM19/")}
    calibrations = {}
    for name, field, cols in (
        ("primary_F3_M2", "primary", (0, 1)),
        ("alternating_F3_M2", "alternate", (0, 1)),
        ("common_support_F4_M1", "frontal", (0, 2)),
    ):
        cohort = grouped(training, "EESM19", field, cols)
        if len(cohort) < 2:
            calibrations[name] = {
                "people": len(cohort),
                "nights": sum(map(len, cohort)),
            }
            continue
        stats = moments(cohort).mean(axis=0)
        intercept, slope = fit(stats)
        calibrations[name] = {
            "people": len(cohort),
            "nights": sum(map(len, cohort)),
            "training_mean_scalp": round(float(stats[1]), 10),
            "intercept": round(float(intercept), 10),
            "slope": round(float(slope), 10),
        }
    return {
        "cohort": "EESM19",
        "screened_nights": len(training),
        "training_features_sha256_at_1e_6": feature_digest(training),
        "calibrations": calibrations,
    }


def comparison(train, test):
    if len(train) < 2 or len(test) < 2:
        return {
            "train_people": len(train),
            "test_people": len(test),
            "estimable": False,
            "train_nights": sum(map(len, train)),
            "test_nights": sum(map(len, test)),
        }
    u, v = moments(train), moments(test)
    m, n = u.mean(axis=0), v.mean(axis=0)
    a, b = fit(m)
    null, calibrated = rmse(n, m[1], 0), rmse(n, a, b)
    rng = np.random.default_rng(10044)
    boot_train = u[rng.integers(len(u), size=(10000, len(u)))].mean(axis=1)
    boot_test = v[rng.integers(len(v), size=(10000, len(v)))].mean(axis=1)
    ax, bx = fit(boot_train)
    gains = rmse(boot_test, boot_train[:, 1], 0) - rmse(boot_test, ax, bx)
    decl = [np.mean(r[:, 1] < 0) for r in test]
    same = [np.mean(np.sign(r[:, 0]) == np.sign(r[:, 1])) for r in test]
    return {
        "estimable": True,
        "train_people": len(train),
        "test_people": len(test),
        "train_nights": sum(map(len, train)),
        "test_nights": sum(map(len, test)),
        "training_mean_scalp": float(m[1]),
        "intercept": float(a),
        "slope": float(b),
        "heldout_fixed_mean_rmse": float(null),
        "heldout_calibrated_rmse": float(calibrated),
        "heldout_rmse_reduction": float(null - calibrated),
        "refitted_participant_bootstrap95": np.quantile(gains, [0.025, 0.975]).tolist(),
        "heldout_uncalibrated_rmse": float(rmse(n, 0, 1)),
        "heldout_uncalibrated_bias_ear_minus_scalp": float(n[0] - n[1]),
        "heldout_calibrated_bias_predicted_minus_scalp": float(a + b * n[0] - n[1]),
        "heldout_direction_agreement": float(np.mean(same)),
        "heldout_always_decline_accuracy": float(np.mean(decl)),
        "heldout_median_person_geometric_late_early_ratio": np.exp2(
            np.median(v[:, :2], axis=0)
        ).tolist(),
    }


def flow(measured, study):
    cohort = {k: r for k, r in measured.items() if k.startswith(study + "/")}
    accepted = [r for r in cohort.values() if r["status"] == "accepted"]
    windows = [r for r in cohort.values() if "sample_starts" in r]
    nights = Counter(
        k.split("/")[1] for k, r in cohort.items() if r["status"] == "accepted"
    )
    return {
        "screened_nights": len(cohort),
        "people_screened": len({k.split("/")[1] for k in cohort}),
        "night_status": dict(Counter(r["status"] for r in cohort.values())),
        "accepted_people": len(nights),
        "people_with_two_accepted_nights": sum(n == 2 for n in nights.values()),
        "scheduled_windows_after_clock_gate": sum(
            r.get("scheduled_windows", 0) for r in cohort.values()
        ),
        "scheduled_windows_overlapping_logged_ear_failures": sum(
            r.get("scheduled_drop_windows", 0) for r in cohort.values()
        ),
        "windows_on_readable_recordings_before_signal_qc": sum(
            len(r["sample_starts"]) for r in windows
        ),
        "windows_overlapping_ear_failures": sum(r["drop_windows"] for r in windows),
        "accepted_joint_windows_by_third": [
            sum(r["paired_counts"][j] for r in accepted) for j in (0, 1)
        ],
    }


def summarize(measured, store):
    if training_calibrations(measured) != json.loads(
        (HERE / "calibration.json").read_text()
    ):
        raise ValueError(
            "Training features or calibration coefficients differ from the frozen EESM19 fits"
        )
    primary = comparison(
        *(grouped(measured, c, "primary") for c in ("EESM19", "EESM23"))
    )
    alternate = comparison(
        *(grouped(measured, c, "alternate") for c in ("EESM19", "EESM23"))
    )
    common = comparison(
        *(grouped(measured, c, "frontal", (0, 2)) for c in ("EESM19", "EESM23"))
    )
    secondary = grouped(measured, "EESM23", "frontal", (1, 2))
    anatomical = {"people": len(secondary), "nights": sum(map(len, secondary))}
    if secondary:
        anatomical["F4_M1_vs_F3_M2_uncalibrated_rmse"] = float(
            rmse(moments(secondary).mean(axis=0), 0, 1)
        )
    return {
        "flow": {c: flow(measured, c) for c in ("EESM19", "EESM23")},
        "primary": primary,
        "alternating_ranks": alternate,
        "ear_against_F4_M1_on_three_derivation_support": common,
        "frontal_comparison": anatomical,
        "supplementary_withheld_trigger_errors": landmark_errors(store, measured),
        "night_feature_sha256_at_1e_6": feature_digest(measured),
        "sources": {
            "metadata_files_checked": len(store.meta_used),
            "partial_source_objects": len({k.split("/")[0] for k in store.used}),
            "ranges": len(store.used),
            "range_bytes": sum(int(k.split("-")[-1]) for k in store.used),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument(
        "--training-only",
        action="store_true",
        help="Recreate the frozen EESM19 calibration file.",
    )
    args = parser.parse_args()
    expected = json.loads((HERE / "fragments.json").read_text())
    if args.training_only:
        catalog = json.loads((HERE / "catalog.json").read_text())
        ids = {d["sha256"] for d in catalog["EESM19"]["files"].values()}
        expected = {k: v for k, v in expected.items() if k.split("/")[0] in ids}
        measures, _ = acquire(args.cache, expected, args.workers, ("EESM19",))
        write_json(args.output, training_calibrations(measures))
    else:
        measures, store = acquire(args.cache, expected, args.workers)
        write_json(args.output, summarize(measures, store))


if __name__ == "__main__":
    main()
