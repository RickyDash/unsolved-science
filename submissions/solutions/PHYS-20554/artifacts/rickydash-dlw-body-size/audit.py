#!/usr/bin/env python3
"""Compare held-out DLW estimates with and without an activity sensor's energy estimate."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from openpyxl import load_workbook


DIGEST = "d9b410c7967b31b9d9bac6818bd535feda05ef9cf74c7adc5524a7531379f337"
TARGET = "TEEValid_DLW_kcal·d-1"
SENSORS = ("PolarIgnite3(LOG)", "PolarIgnite3(SW)", "PolarVeritySense(LOG)",
           "PolarVeritySense(SW)", "GarminVívoactive(LOG)", "GENEActiv(LOG)", "GENEActiv(SW)")


def read_inputs(path):
    if sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected SHA-256 for OPARA-1565")
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        header, *rows = book["Criterion Validity TEE"].values
    finally:
        book.close()
    columns = [TARGET, "FatFreeMass_kg", "BodyMass_kg", *(f"TEEValid_{s}_kcal·d-1" for s in SENSORS)]
    indices = [header.index(c) for c in columns]
    ids, data = set(), []
    for row in rows:
        key = row[header.index("ID_Number")]
        fields = [row[i] for i in indices]
        if key is None and all(v in (None, "") for v in fields):
            continue
        if key is None or key in ids:
            raise ValueError("Missing or repeated participant identifier")
        ids.add(key)
        values = [np.nan if v in (None, "") else float(v) for v in fields]
        if any(not np.isnan(v) and (not np.isfinite(v) or v <= 0) for v in values):
            raise ValueError("Unexpected value in a measurement column")
        data.append(values)
    return np.array(data)


def loo_predictions(predictors, target):
    design = np.column_stack((np.ones(len(target)), predictors))
    pred = np.empty_like(target)
    for i in range(len(target)):
        train = np.arange(len(target)) != i
        coef, _, rank, _ = np.linalg.lstsq(design[train], target[train], rcond=None)
        if rank != design.shape[1]:
            raise ValueError("Rank-deficient training fold")
        pred[i] = design[i] @ coef
    return pred


def metrics(target, predicted):
    residual = target - predicted
    return {"mae_kcal_day": round(float(np.mean(abs(residual))), 4),
            "rmse_kcal_day": round(float(np.sqrt(np.mean(residual**2))), 4)}


def estimate(data, *, influence):
    y, ffm, weight, device = data.T
    bare = loo_predictions(ffm, y)
    combined = loo_predictions(np.column_stack((ffm, device)), y)
    delta = abs(y - bare) - abs(y - combined)
    summary = {
        "participants": len(y),
        "reference_mean_kcal_day": round(float(y.mean()), 4),
        "sensor_mean_kcal_day": round(float(device.mean()), 4),
        "raw_sensor_r_squared": round(float(np.corrcoef(y, device)[0, 1]**2), 6),
        "raw_sensor_mape_percent": round(float(np.mean(abs(device - y) / y) * 100), 4),
        "raw_sensor_inside_10pct": int(np.sum(abs(device - y) <= 0.1 * y)),
        "raw_sensor": metrics(y, device),
        "ffm": metrics(y, bare),
        "ffm_and_sensor": metrics(y, combined),
        "ffm_mae_reduction_kcal_day": round(float(delta.mean()), 4),
        "participants_lower_absolute_error_with_added_sensor": int((delta > 0).sum()),
        "sensor_only_calibrated": metrics(y, loo_predictions(device, y)),
        "body_mass": metrics(y, loo_predictions(weight, y)),
        "body_mass_and_sensor": metrics(y, loo_predictions(np.column_stack((weight, device)), y)),
    }
    if influence:
        changes = []
        for i in range(len(y)):
            keep = np.arange(len(y)) != i
            y2, f2, s2 = y[keep], ffm[keep], device[keep]
            pred1 = loo_predictions(f2, y2)
            pred2 = loo_predictions(np.column_stack((f2, s2)), y2)
            changes.append(float(np.mean(abs(y2 - pred1) - abs(y2 - pred2))))
        summary["ffm_mae_reduction_omit_one_rerun_range"] = [round(min(changes), 4), round(max(changes), 4)]
    return summary


def analyze(path):
    array = read_inputs(path)
    all_complete = np.isfinite(array).all(axis=1)
    analysis = {}
    common = {}
    common_test = {}
    for i, name in enumerate(SENSORS, 3):
        cols = array[:, [0, 1, 2, i]]
        valid = np.isfinite(cols).all(axis=1)
        analysis[name] = estimate(cols[valid], influence=True)
        target, ffm, weight, device = cols[valid].T
        held = all_complete[valid]
        basic = loo_predictions(ffm, target)[held]
        extra = loo_predictions(np.column_stack((ffm, device)), target)[held]
        delta = abs(target[held] - basic) - abs(target[held] - extra)
        common_test[name] = {"participants": int(held.sum()),
                             "ffm": metrics(target[held], basic),
                             "ffm_and_sensor": metrics(target[held], extra),
                             "ffm_mae_reduction_kcal_day": round(float(np.mean(delta)), 4)}
        common[name] = estimate(cols[all_complete], influence=False)
    reference = array[np.isfinite(array[:, 0]), 0]
    return {
        "participants_in_sheet": len(array), "reference_available": len(reference),
        "reference_mean_kcal_day": round(float(np.mean(reference)), 4),
        "reference_sd_kcal_day": round(float(np.std(reference, ddof=1)), 4),
        "device_specific_pairs": analysis,
        "common_complete_participants": int(all_complete.sum()),
        "all_seven_outputs_present": common,
        "common_test_people_using_device_specific_training": common_test,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workbook", type=Path)
    a = p.parse_args()
    print(json.dumps(analyze(a.workbook), indent=2, ensure_ascii=False, allow_nan=False))
