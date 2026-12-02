"""Leave out one participant at a time when testing pegboard change against oral SDMT."""
import argparse
import io
import json
from pathlib import Path

import numpy as np
import openpyxl
from scipy.stats import pearsonr

from sources import ROOT, source_bytes

ARMS = ("Experimental Group", "Active Control Group")
VISITS = ("B1", "B2", "B3", "I1", "I2", "I3")
DRAWS = 10_000
SEED = 20771


def visits(data, measure):
    """Find the six labelled visits for each participant in each arm."""
    book = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    sheet = book.active
    records = {}
    for row in range(1, sheet.max_row + 1):
        label = sheet.cell(row, 1).value
        if isinstance(label, str) and label.strip() in ARMS:
            arm = label.strip()
            headers = [cell.value for cell in sheet[row + 1]]
            columns = []
            for visit in VISITS:
                start = headers.index(visit) + 1
                end = next(col for col in range(start + 1, len(headers) + 1)
                           if headers[col - 1] is not None)
                matches = [col for col in range(start, end)
                           if sheet.cell(row + 2, col).value == measure]
                assert len(matches) == 1, (visit, measure)
                columns.append(matches[0])
        if type(label) is int:
            key = (arm, label)
            assert key not in records
            scores = [sheet.cell(row, col).value for col in columns]
            assert all(isinstance(x, (int, float)) and np.isfinite(x) for x in scores)
            records[key] = scores
    keys = [(arm, person) for arm in ARMS for person in range(1, 11)]
    assert set(records) == set(keys)
    return np.array([records[key] for key in keys], dtype=float)


def cv(x, y, weights):
    """Each row of weights is a sample. Delete all copies of the test identity."""
    weights = np.atleast_2d(weights)
    n_draws, n_people = weights.shape
    arms = np.repeat([0, 1], 10)
    totals = np.zeros((n_draws, 4))
    valid = np.ones(n_draws, dtype=bool)
    for person in range(n_people):
        training = weights.copy()
        training[:, person] = 0
        own_arm = arms[person]
        means_x, means_y = [], []
        cross = np.zeros(n_draws)
        squares = np.zeros(n_draws)
        for arm in (0, 1):
            mask = arms == arm
            w = training[:, mask]
            count = w.sum(axis=1)
            valid &= (count > 0) | (weights[:, person] == 0)
            mx = (w * x[mask]).sum(axis=1) / np.maximum(count, 1)
            my = (w * y[mask]).sum(axis=1) / np.maximum(count, 1)
            dx = x[mask] - mx[:, None]
            cross += (w * dx * (y[mask] - my[:, None])).sum(axis=1)
            squares += (w * dx**2).sum(axis=1)
            means_x.append(mx)
            means_y.append(my)
        has_slope = squares > 1e-12
        valid &= has_slope | (weights[:, person] == 0)
        slope = np.divide(cross, squares, out=np.zeros(n_draws), where=has_slope)
        e0 = y[person] - means_y[own_arm]
        e1 = e0 - slope * (x[person] - means_x[own_arm])
        totals += weights[:, person, None] * np.column_stack(
            (e0**2, e1**2, abs(e0), abs(e1)))
    scores = totals / weights.sum(axis=1)[:, None]
    scores[:, :2] = np.sqrt(scores[:, :2])
    return scores, valid


def bootstrap_weights():
    rng = np.random.Generator(np.random.PCG64(SEED))
    blocks = []
    for _ in ARMS:
        sampled = rng.integers(0, 10, size=(DRAWS, 10))
        block = np.zeros((DRAWS, 10), dtype=int)
        np.add.at(block, (np.arange(DRAWS)[:, None], sampled), 1)
        blocks.append(block)
    return np.column_stack(blocks)


def metrics(x, y, weights):
    point, ok = cv(x, y, np.ones((1, len(x)), dtype=int))
    assert ok.all()
    rmse0, rmse1, mae0, mae1 = point[0]
    boot, valid = cv(x, y, weights)
    gains = boot[valid, 0] - boot[valid, 1]
    leave_one, ok = cv(x, y, np.ones((len(x), len(x)), dtype=int) - np.eye(len(x), dtype=int))
    assert ok.all()
    delete_gains = leave_one[:, 0] - leave_one[:, 1]
    return dict(arm_only_rmse=rmse0, with_assembly_rmse=rmse1, rmse_gain=rmse0 - rmse1,
                gain_percentile_95=np.quantile(gains, [0.025, 0.975]).tolist(),
                arm_only_mae=mae0, with_assembly_mae=mae1,
                valid_draws=int(valid.sum()), draws=len(valid),
                delete_one_gain_range=[min(delete_gains), max(delete_gains)])


def association(x, y):
    test = pearsonr(x, y)
    return {"r": test.statistic, "two_sided_p": test.pvalue}


def endpoints(peg, oral):
    baseline_x, after_x = peg[:, :3].mean(axis=1), peg[:, 3:].mean(axis=1)
    baseline_y, after_y = oral[:, :3].mean(axis=1), oral[:, 3:].mean(axis=1)
    dx, dy = after_x - baseline_x, after_y - baseline_y
    descriptions = {}
    for i, arm in enumerate(ARMS):
        rows = slice(10*i, 10*(i+1))
        descriptions[arm] = {
            "n": 10,
            "oral_means": [baseline_y[rows].mean(), after_y[rows].mean()],
            "assembly_means": [baseline_x[rows].mean(), after_x[rows].mean()],
            "mean_oral_change": dy[rows].mean(), "mean_assembly_change": dx[rows].mean(),
            "intervention_level_association": association(after_x[rows], after_y[rows]),
            "phase_change_association": association(dx[rows], dy[rows]),
        }
    weights = bootstrap_weights()
    return {"arms": descriptions,
            "phase_change_validation": metrics(dx, dy, weights),
            "week12_change_validation": metrics(peg[:, 4] - baseline_x,
                                                 oral[:, 5] - oral[:, 4], weights)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "result.json")
    args = parser.parse_args()
    sdmt = source_bytes(args.cache, "SDMT.xlsx")
    oral = visits(sdmt, "Score")
    errors = visits(sdmt, "Mistakes")
    assembly = visits(source_bytes(args.cache, "Pegboard.xlsx"), "Assembly")
    data = endpoints(assembly, oral)
    data["participants"] = len(oral)
    data["visits_per_participant"] = len(VISITS)
    data["separately_recorded_mistakes"] = int(errors.sum())
    args.out.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
