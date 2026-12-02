#!/usr/bin/env python3
"""Verify leave-one-out errors via the PRESS identity and a QR decomposition."""
import argparse
import json
from pathlib import Path

import numpy as np

from audit import SENSORS, read_inputs


def press_errors(x, y):
    design = np.column_stack((np.ones(len(y)), x))
    q, _ = np.linalg.qr(design)
    errors = y - q @ (q.T @ y)
    leverage = np.sum(q**2, axis=1)
    return errors / (1 - leverage)


def check(xlsx, expected):
    data = read_inputs(xlsx)
    common = np.isfinite(data).all(axis=1)
    for i, sensor in enumerate(SENSORS, 3):
        cols = data[:, [0, 1, 2, i]]
        for keep, key in [(np.isfinite(cols).all(axis=1), "device_specific_pairs"),
                          (common, "all_seven_outputs_present")]:
            y, ffm, weight, device = cols[keep].T
            for label, x in (("ffm", ffm), ("ffm_and_sensor", np.column_stack([ffm, device])),
                             ("body_mass", weight), ("body_mass_and_sensor", np.column_stack([weight, device])),
                             ("sensor_only_calibrated", device)):
                err = press_errors(x, y)
                vals = expected[key][sensor][label]
                assert abs(np.mean(abs(err)) - vals["mae_kcal_day"]) < 0.000051
                assert abs(np.sqrt(np.mean(err**2)) - vals["rmse_kcal_day"]) < 0.000051
                if key == "device_specific_pairs" and label in ("ffm", "ffm_and_sensor"):
                    subset = expected["common_test_people_using_device_specific_training"][sensor][label]
                    assert abs(np.mean(abs(err[common[keep]])) - subset["mae_kcal_day"]) < 0.000051


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workbook", type=Path)
    p.add_argument("result", type=Path)
    a = p.parse_args()
    check(a.workbook, json.loads(a.result.read_text()))
    print("PRESS cross-check passed for all five models, seven outputs and both cohort definitions.")
