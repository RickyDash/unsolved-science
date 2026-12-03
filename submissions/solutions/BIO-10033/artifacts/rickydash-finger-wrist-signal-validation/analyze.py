"""Check the deposited free-living streams and the measured task contrast in the lab."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from inputs import sources


FIELDS = ("Subject_ID", "acc_x", "acc_y", "acc_z", "acc_mag", "waterloo", "fazio")
ACCELERATION = FIELDS[1:5]
TASKS = ("flipping-pages", "buttoning", "tying-shoes")
SITES = ("Finger", "Wrist")
SEED = 33043


def data_records(path):
    return loadmat(path, variable_names=[path.stem])[path.stem]


def digest(array):
    return (array.dtype.str, array.shape, sha256(array.tobytes(order="F")).digest())


def free_living(path):
    array = data_records(path)
    if array.dtype.names != FIELDS:
        raise ValueError("Unexpected free-living fields")
    fingerprint, scores, lengths, bad = {}, {}, {}, 0
    for row in array.ravel(order="F"):
        person = int(row["Subject_ID"].item())
        if person in fingerprint:
            raise ValueError("Duplicate participant key")
        shapes = [row[f].shape for f in ACCELERATION]
        if len(set(shapes)) != 1 or len(shapes[0]) != 2 or shapes[0][1] != 1:
            raise ValueError("Expected four matching one-column vectors in each person")
        lengths[person] = shapes[0][0]
        fingerprint[person] = {field: digest(row[field]) for field in FIELDS}
        scores[person] = (float(row["waterloo"].item()), float(row["fazio"].item()))
        bad += sum(int((~np.isfinite(row[f])).sum()) for f in ACCELERATION)
    return fingerprint, scores, lengths, bad


def compare_free_living(paths):
    finger, scores, lengths, bad = free_living(paths["freeLivingFingerData.mat"])
    wrist, wrist_scores, wrist_lengths, wrist_bad = free_living(paths["freeLivingWristData.mat"])
    if list(finger) != list(wrist):
        raise ValueError("Participant keys or their order differ")
    matches = {field: sum(finger[p][field] == wrist[p][field] for p in finger) for field in FIELDS}
    equal = all(count == len(finger) for count in matches.values())
    if not equal or wrist_scores != scores or wrist_lengths != lengths or wrist_bad != bad:
        raise ValueError("Pinned releases have diverged, reevaluate the location contrast")
    waterloo, fazio = np.asarray(list(scores.values())).T
    return {
        "participants": len(finger),
        "matching_person_fields": matches,
        "all_arrays_identical_in_type_shape_and_digest": equal,
        "sample_rows_per_field": sum(lengths.values()),
        "acceleration_values_compared_per_file": sum(lengths.values()) * len(ACCELERATION),
        "nonfinite_acceleration_values_per_file": bad,
        "sample_rows_per_record_range": [min(lengths.values()), max(lengths.values())],
        "waterloo_range": [float(min(waterloo)), float(max(waterloo))],
        "fazio_range": [float(min(fazio)), float(max(fazio))],
        "paired_questionnaire_r": round(float(np.corrcoef(waterloo, fazio)[0, 1]), 9),
        "published_finger_minus_wrist_r": {"waterloo": 0.33, "fazio": 0.32},
        "possible_location_delta_in_defined_r_under_identical_processing": 0.0,
    }


def motion_total(record, site, hand, trim):
    xyz = np.column_stack([record[f"{site}_{hand}_{axis}"].ravel() for axis in "xyz"])
    if trim:
        xyz = xyz[trim:-trim]
    if xyz.shape[0] < 2 or not np.isfinite(xyz).all():
        return None
    return float(np.linalg.norm(np.diff(xyz, axis=0), axis=1).sum())


def rank_probability(page, bilateral):
    difference = np.subtract.outer(page, bilateral)
    return float(((difference > 0) + 0.5 * (difference == 0)).mean())


def laboratory(path, trim=0):
    trials = data_records(path).ravel(order="F")
    by_person = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    task_counts, excluded = Counter(), 0
    axis_matches, trials_with_difference = 0, 0
    identical_hands = {site: {"axis_pairs": 0, "trials_all_three_axes": 0} for site in SITES}
    for trial in trials:
        task = str(trial["Task_Name"].item()).lstrip("-")
        same = [np.array_equal(trial[f"Finger_{h}_{a}"], trial[f"Wrist_{h}_{a}"], equal_nan=True)
                for h in ("Right", "Left") for a in "xyz"]
        axis_matches += sum(same)
        trials_with_difference += int(not all(same))
        for site in SITES:
            equal_hands = [np.array_equal(trial[f"{site}_Left_{a}"], trial[f"{site}_Right_{a}"], equal_nan=True)
                           for a in "xyz"]
            identical_hands[site]["axis_pairs"] += sum(equal_hands)
            identical_hands[site]["trials_all_three_axes"] += int(all(equal_hands))
        if task not in TASKS:
            continue
        person = int(trial["Subject_ID"].item())
        scores = {}
        for site in SITES:
            right, left = [motion_total(trial, site, hand, trim) for hand in ("Right", "Left")]
            if right is not None and left is not None and right + left > 0:
                scores[site] = abs(right-left) / (right+left)
        if len(scores) != 2:
            excluded += 1
            continue
        for site, score in scores.items():
            by_person[person][site][task].append(score)
        task_counts[task] += 1

    paired = []
    for person in sorted(by_person):
        cells = by_person[person]
        if all(cells[site][task] for site in SITES for task in TASKS):
            paired.append([np.mean([rank_probability(cells[site][TASKS[0]], cells[site][t])
                                     for t in TASKS[1:]]) for site in SITES])
    values = np.asarray(paired, dtype=float)
    diff = values[:, 0] - values[:, 1]
    draw = np.random.default_rng(SEED).integers(len(values), size=(20000, len(values)))
    lo, hi = np.quantile(diff[draw].mean(axis=1), [0.025, 0.975])
    finger_limits = np.quantile(values[:, 0][draw].mean(axis=1), [0.025, 0.975])
    return {
        "all_trials_in_archive": len(trials),
        "trials_with_at_least_one_different_site_axis": trials_with_difference,
        "same_site_axis_vectors": int(axis_matches),
        "site_axis_pairs_examined": len(trials)*6,
        "identical_left_right_channels": identical_hands,
        "task_counts_with_both_site_scores": dict(sorted(task_counts.items())),
        "target_trials_excluded_missing_or_degenerate": excluded,
        "participants_in_paired_task_analysis": len(values),
        "finger_task_rank_probability": round(float(values[:, 0].mean()), 9),
        "finger_task_rank_bootstrap_95_percentile": [round(float(i), 9) for i in finger_limits],
        "wrist_task_rank_probability": round(float(values[:, 1].mean()), 9),
        "finger_minus_wrist": round(float(diff.mean()), 9),
        "paired_bootstrap_95_percentile": [round(float(i), 9) for i in (lo, hi)],
        "participants_finger_higher_equal_lower": [int((diff>0).sum()), int((diff==0).sum()), int((diff<0).sum())],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=Path("source-cache"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = sources(args.source_dir)
    lab_path = paths["inLaboratoryData.mat"]
    result = {"free_living": compare_free_living(paths), "laboratory": laboratory(lab_path)}
    result["synchronization_sensitivity"] = {}
    for trim in (67, 134):
        recalculated = laboratory(lab_path, trim)
        result["synchronization_sensitivity"][str(trim)] = {
            k: recalculated[k] for k in ("participants_in_paired_task_analysis", "task_counts_with_both_site_scores",
                                         "finger_task_rank_probability", "wrist_task_rank_probability", "finger_minus_wrist")
        }
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
