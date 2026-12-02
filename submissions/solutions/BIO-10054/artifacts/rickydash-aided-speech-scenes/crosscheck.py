"""Recheck aggregate hearing-aid results using spreadsheets, session files and explicit refits."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from subprocess import run
from zipfile import ZipFile

import numpy as np
from openpyxl import load_workbook
from scipy.io import loadmat
from scipy.special import betaincinv

CONDITIONS = ["S0N0", "S0N90", "LivingRoom1", "LivingRoom2", "Pub", "Underground"]
MODELS = ["scene_mean", "personal_midpoint_with_offset", "personal_midpoint_fitted"]
COLUMNS = [
    (aided, scene, (9 if aided else 2) + j)
    for aided in (False, True)
    for j, scene in enumerate(CONDITIONS)
]
SOURCE_PATTERN = re.compile(
    r"/OLSA/Source files/source data/VP(\d+)\.([A-Za-z0-9]+)(_T3)?\.(Data|Param)\.[^/]+\.mat$"
)


def tenths(value):
    x = Decimal(str(value)) * 10
    closest = x.to_integral_value()
    # The MATLAB exports store each decimal SRT as a double, within 1e-9 of a tick.
    if abs(x - closest) > Decimal("1e-9"):
        raise ValueError("Unexpected SRT precision")
    return int(closest)


def sheets_and_sessions(folder):
    with ZipFile(folder / "dictionary.zip") as z:
        info = load_workbook(
            BytesIO(z.read("General Information/Dataset_subject_info.xlsx")),
            read_only=True,
            data_only=True,
        )
        groups = {
            int(str(row[0]).strip()[2:]): int(row[1])
            for row in info["Info"].iter_rows(min_row=2, values_only=True)
            if row[0]
        }
        doc = run(
            ["pdftotext", "-raw", "-", "-"],
            input=z.read("General Information/Database documentation_09_09_2025.pdf"),
            capture_output=True,
            check=True,
        ).stdout.decode()
        assert re.search(
            r"Living Room 1 with\s+asymmetric masker sound locations.*?Living Room 2 with symmetric ones",
            doc,
            re.S,
        )

    workbook, saved, params = {}, {}, {}
    with ZipFile(folder / "source.zip") as z:
        book = load_workbook(
            BytesIO(z.read("Source and Excel files/OLSA/Summary Excel/OLSA_SRT_values.xlsx")),
            read_only=True,
            data_only=True,
        )
        rows = book["Tabelle1"].values
        header = next(rows)
        for aided, _, col in COLUMNS:
            assert f"Appointment {3 if aided else 2}" in header[col]
        people = set()
        for row in rows:
            if row[0] is None:
                continue
            person = int(str(row[0]).strip()[2:])
            assert person not in people
            people.add(person)
            for aided, scene, col in COLUMNS:
                if row[col] is not None:
                    workbook[person, aided, scene] = tenths(row[col])
        for member in z.namelist():
            m = SOURCE_PATTERN.search(member)
            if m is None:
                continue
            person, scene, visit, kind = m.groups()
            assert scene in CONDITIONS
            key = int(person), bool(visit), scene
            mat = loadmat(BytesIO(z.read(member)), simplify_cells=True)
            if kind == "Data":
                result = mat["Result"] if "Result" in mat else mat["Results"]
                assert result["TargetIntelligib"] == 0.5
                assert np.asarray(result["SNR"]).shape == np.asarray(result["Score"]).shape == (20,)
                assert np.isfinite(result["SNR"]).all() and np.isfinite(result["Score"]).all()
                assert key not in saved
                saved[key] = tenths(result["SRT"])
            else:
                assert key not in params
                params[key] = tenths(mat["Settings"]["Results"]["SRT"])
    assert people == groups.keys()
    expected = {
        (i, mode, c)
        for i, g in groups.items()
        for mode in (False, True)
        if not mode or g == 3
        for c in CONDITIONS
    }
    assert saved.keys() == workbook.keys() == expected
    assert saved == params
    return groups, workbook, saved


def check_sql(folder, workbook, groups):
    with ZipFile(folder / "sql.zip") as outer:
        with ZipFile(BytesIO(outer.read("SQL files/databasehearingresearch.zip"))) as inner:
            raw = inner.read(
                "databasehearingresearch/databasehearingresearch_olsa_srt_values.sql"
            ).decode()
    (block,) = re.findall(r"INSERT INTO [^\n]+? VALUES (.*?);", raw, re.S)
    as_json = "[" + block.replace("(", "[").replace(")", "]").replace("NULL", "null") + "]"
    rows = json.loads(as_json, parse_float=Decimal)
    readings = {}
    assert {r[0] for r in rows} == groups.keys() and len(rows) == len(groups)
    for row in rows:
        assert len(row) == 15
        for aided, scene, col in COLUMNS:
            if row[col] is not None:
                readings[row[0], aided, scene] = tenths(row[col])
    assert readings == workbook


def gains(readings, people):
    return np.array(
        [[readings[i, False, c] - readings[i, True, c] for c in CONDITIONS] for i in people]
    )


def reconstruct_models(values, weights):
    """Build each training fold by zeroing the test listener's entire weight."""
    x = (values[:, 0] + values[:, 1]) / 20
    y = values[:, 2:] / 10
    xy = x[:, None] * y
    total = weights.sum(axis=1)
    errors = np.zeros((len(weights), 3, 4))
    for i in range(len(x)):
        train = weights.copy()
        train[:, i] = 0
        n = train.sum(axis=1)
        xm = (train @ x) / n
        ym = (train @ y) / n[:, None]
        variance = train @ (x * x) - n * xm * xm
        if np.min(variance) < 1e-9:
            raise ValueError("Rank deficiency in literal leave-one-participant-out fit")
        slopes = (train @ xy - (n * xm)[:, None] * ym) / variance[:, None]
        dx = (x[i] - xm)[:, None]
        for j, pred in enumerate((ym, ym + dx, ym + slopes * dx)):
            errors[:, j, :] += weights[:, i, None] * (pred - y[i]) ** 2
    mse = errors / total[:, None, None]
    return np.sqrt(np.mean(mse, axis=2)), np.sqrt(mse)


def cell_positions(values):
    rows = []
    for row in values:
        lo, hi = sorted(row[:2])
        rows.append([val - lo if val < lo else val - hi if val > hi else 0 for val in row[2:]])
    return np.asarray(rows)


def recalculate(values, weights):
    n = len(values)
    positions = cell_positions(values)
    counts = (positions == 0).sum(axis=1)
    personal_worst = np.abs(positions).max(axis=1)
    all_four = int((counts == 4).sum())
    coverage = counts.sum() / (4 * n)
    drawn_coverage = (weights @ counts) * (100 / (4 * n))
    rms, by_scene = reconstruct_models(values, np.ones((1, n), dtype=int))
    random_fits = np.concatenate(
        [reconstruct_models(values, weights[i : i + 200])[0] for i in range(0, len(weights), 200)]
    )
    return {
        "participants": n,
        "means_benefit_db": values.mean(axis=0) / 10,
        "benefit_correlations": np.corrcoef(values, rowvar=False),
        "standard_second_lower": int(sum(row[1] < row[0] for row in values)),
        "standard_equal": int(sum(row[1] == row[0] for row in values)),
        "counts_inside_by_scene": (positions == 0).sum(axis=0),
        "scene_observations_inside": int(counts.sum()),
        "counts_below_by_scene": (positions < 0).sum(axis=0),
        "counts_above_by_scene": (positions > 0).sum(axis=0),
        "distribution_number_inside": [int((counts == k).sum()) for k in range(5)],
        "average_participant_coverage_percent": coverage * 100,
        "mean_coverage_bootstrap_95_percent": np.percentile(drawn_coverage, [2.5, 97.5]),
        "all_four_inside": all_four,
        "all_four_95_percent": np.array(
            [
                betaincinv(all_four, n - all_four + 1, 0.025),
                betaincinv(all_four + 1, n - all_four, 0.975),
            ]
        )
        * 100,
        "worst_excursion_median_db": np.median(personal_worst) / 10,
        "worst_excursion_p90_db": np.percentile(personal_worst, 90) / 10,
        "people_all_four_within_2db": int((personal_worst <= 20).sum()),
        "scene_observations_within_2db": int((np.abs(positions) <= 20).sum()),
        "rmse_db": dict(zip(MODELS, rms[0])),
        "rmse_by_scene_db": dict(zip(MODELS, by_scene[0])),
        "rmse_reduction_db": rms[0, 0] - rms[0, 1:],
        "rmse_reduction_bootstrap_95_db": np.percentile(
            random_fits[:, 0, None] - random_fits[:, 1:], [2.5, 97.5], axis=0
        ).T,
    }


def compare(result, reference):
    if isinstance(reference, dict):
        assert result.keys() == reference.keys()
        for key in reference:
            compare(result[key], reference[key])
    else:
        np.testing.assert_allclose(result, reference, rtol=0, atol=6e-8)


def published_table(folder, source_result):
    paper = run(
        ["pdftotext", "-raw", str(folder / "study.pdf"), "-"],
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    header = "S0N0 S0N90 LR_sym LR_asym Pub UG_station"
    labels = header.split()
    lines = paper.split(header + "\n", 1)[1].splitlines()
    order = [0, 1, 3, 2, 4, 5]
    corr = source_result["benefit_correlations"]
    checked = 0
    for i, label in enumerate(labels):
        name, *numbers = lines[i].split()
        assert name == label and len(numbers) == 6
        for j in range(i + 1, 6):
            assert f"{corr[order[i], order[j]]:.2f}" == numbers[j]
            checked += 1
    assert "mean benefit of 2.6 dB" in paper and "highest benefit (5.3 dB)" in paper
    assert [round(x, 1) for x in source_result["means_benefit_db"][:2]] == [2.6, 5.3]
    return checked


def native(value):
    if isinstance(value, dict):
        return {k: native(v) for k, v in value.items()}
    if isinstance(value, (np.ndarray, list, tuple)):
        return [native(v) for v in value]
    if isinstance(value, (float, np.floating)):
        return round(float(value), 8)
    if isinstance(value, np.integer):
        return int(value)
    return value


def verify(folder, primary_path):
    manifest = json.loads(Path(__file__).with_name("repro.json").read_text())
    for asset in manifest["datasets"]:
        assert sha256((folder / asset["name"]).read_bytes()).hexdigest() == asset["sha256"]
    primary = json.loads(primary_path.read_text())
    groups, workbook, sessions = sheets_and_sessions(folder)
    check_sql(folder, workbook, groups)
    people = sorted(i for i, group in groups.items() if group == 3)
    n = len(people)
    assert primary["conditions_in_order"] == CONDITIONS
    assert (len(groups), len(groups) - n) == (primary["available_people"], primary["only_unaided"])
    spreadsheet, original = (gains(source, people) for source in (workbook, sessions))
    rng = np.random.Generator(np.random.PCG64(10054))
    weights = np.array([np.bincount(rng.integers(n, size=n), minlength=n) for _ in range(9999)])
    sheet_result = recalculate(spreadsheet, weights)
    compare(sheet_result, primary["published_SQL"])
    raw_result = recalculate(original, weights)
    differences = {
        key: abs(value - sessions[key]) for key, value in workbook.items() if value != sessions[key]
    }
    paired = [d for (i, _, _), d in differences.items() if groups[i] == 3]
    sheet_cells, raw_cells = cell_positions(spreadsheet), cell_positions(original)
    return native(
        {
            "participants_by_hearing_status": dict(
                zip(
                    ("normal_hearing", "hearing_impaired_without_aids", "own_hearing_aid"),
                    [Counter(groups.values())[j] for j in (1, 2, 3)],
                )
            ),
            "matched_SQL_and_workbook_nontraining_thresholds": len(workbook),
            "matched_MAT_Data_and_Param_endpoints": len(sessions),
            "trials_per_session_at_50_percent_target": 20,
            "published_table2_benefit_correlations_matched": published_table(folder, sheet_result),
            "full_release_MAT_workbook_different_thresholds": len(differences),
            "full_release_max_threshold_difference_db": max(differences.values()) / 10,
            "own_aid_paired_input_thresholds": int(spreadsheet.size * 2),
            "own_aid_MAT_workbook_different_thresholds": len(paired),
            "own_aid_max_threshold_difference_db": max(paired) / 10,
            "own_aid_different_benefits_of_186": int(np.count_nonzero(original - spreadsheet)),
            "own_aid_different_covered_cells_of_124": int(
                ((sheet_cells == 0) != (raw_cells == 0)).sum()
            ),
            "own_aid_different_cells_within_2db_of_124": int(
                ((np.abs(sheet_cells) <= 20) != (np.abs(raw_cells) <= 20)).sum()
            ),
            "original_MAT_results": raw_result,
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("primary_json", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(verify(args.source_dir, args.primary_json), sort_keys=True, indent=2) + "\n"
    )
