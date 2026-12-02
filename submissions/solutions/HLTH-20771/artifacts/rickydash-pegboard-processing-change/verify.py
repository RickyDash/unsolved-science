"""Cross-check the two public representations and recompute the estimates without analysis.py."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from statistics import correlation
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np

from journal import journal_visits
from sources import ROOT, source_bytes

NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
ARMS = ("Experimental Group", "Active Control Group")
VISITS = ("B1", "B2", "B3", "I1", "I2", "I3")
N = 20


def spreadsheet(data, headings, columns, starts, measure):
    """Independently decode XLSX XML cells and check the pinned table layout."""
    with ZipFile(BytesIO(data)) as book:
        shared = ["".join(node.itertext()) for node in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        table = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
    cells = {}
    for cell in table.findall(".//s:c", NS):
        raw = cell.findtext("s:v", None, NS)
        if raw is not None:
            cells[cell.get("r")] = shared[int(raw)] if cell.get("t") == "s" else float(raw)

    result = []
    for arm, start in zip(ARMS, starts):
        assert cells[f"A{start}"].strip() == arm
        assert [cells[f"{c}{start+1}"] for c in headings] == list(VISITS)
        assert [cells[f"{c}{start+2}"] for c in columns] == [measure] * 6
        for person in range(1, 11):
            row = start + 2 + person
            assert cells[f"A{row}"] == person
            result.append([cells[f"{col}{row}"] for col in columns])
    return np.asarray(result)


def from_workbooks(cache):
    peg = source_bytes(cache, "Pegboard.xlsx")
    oral = source_bytes(cache, "SDMT.xlsx")
    assembly = spreadsheet(peg, ["B","F","J","S","W","AA"], ["E","I","M","V","Z","AD"],
                           (1,18), "Assembly")
    score_cols = ["B","D","F","K","M","O"]
    scores = spreadsheet(oral, score_cols, score_cols, (1,21), "Score")
    mistakes = spreadsheet(oral, score_cols, ["C","E","G","L","N","P"], (1,21), "Mistakes")
    return assembly, scores, mistakes


def close(actual, wanted):
    np.testing.assert_allclose(actual, wanted, rtol=1e-9, atol=1e-10)


def designs(x):
    group = np.arange(N) >= 10
    arm = np.column_stack((~group, group)).astype(float)
    return arm, np.column_stack((arm, x))


def fit_each_fold(x, y, sample):
    """Literal least squares after removing every occurrence of each test person."""
    output = []
    for model in designs(x):
        errors = []
        for person in sample:
            train = sample[sample != person]
            coeff, _, rank, _ = np.linalg.lstsq(model[train], y[train], rcond=None)
            assert rank == model.shape[1]
            errors.append(y[person] - model[person] @ coeff)
        output.append((np.sqrt(np.mean(np.square(errors))), np.mean(np.abs(errors))))
    return np.array(output).T.ravel()


def deleted_rmse(sampled, y, x):
    """Block deletion from the normal equations on each literally resampled design.

    Each of m identical design rows has the same ordinary leverage h. Deleting
    every copy changes the residual from e to e/(1-m*h).
    """
    counts = np.stack([np.bincount(row, minlength=N) for row in sampled])
    scores = []
    valid = np.ones(len(sampled), dtype=bool)
    for design in designs(x):
        observed = design[sampled]
        gram = observed.transpose(0, 2, 1) @ observed
        solvable = np.linalg.matrix_rank(gram) == gram.shape[-1]
        valid &= solvable
        inverse = np.zeros_like(gram)
        inverse[solvable] = np.linalg.inv(gram[solvable])
        rhs = observed.transpose(0, 2, 1) @ y[sampled, None]
        fits = (design @ (inverse @ rhs)).squeeze(-1)
        leverage = np.sum((design @ inverse) * design[None, :, :], axis=2)
        denominator = 1.0 - counts * leverage
        usable = denominator > 1e-10
        valid &= np.all(usable | (counts == 0), axis=1)
        errors = np.divide(y - fits, denominator, out=np.zeros_like(fits), where=usable)
        scores.append(np.sqrt((np.square(errors) * counts).sum(axis=1) / N))
    return np.column_stack(scores), valid


def bootstrap_samples():
    rng = np.random.Generator(np.random.PCG64(20771))
    exercise = rng.integers(0, 10, size=(10_000, 10))
    control = rng.integers(0, 10, size=(10_000, 10)) + 10
    return np.column_stack((exercise, control))


def check_model(x, y, saved):
    people = np.arange(N)
    rmse0, rmse1, mae0, mae1 = fit_each_fold(x, y, people)
    for name, value in (("arm_only_rmse", rmse0), ("with_assembly_rmse", rmse1),
                        ("arm_only_mae", mae0), ("with_assembly_mae", mae1),
                        ("rmse_gain", rmse0-rmse1)):
        close(value, saved[name])
    delete_gains = []
    for person in people:
        rmse = fit_each_fold(x, y, people[people != person])[:2]
        delete_gains.append(rmse[0]-rmse[1])
    close([min(delete_gains), max(delete_gains)], saved["delete_one_gain_range"])
    samples = bootstrap_samples()
    rmses, valid = deleted_rmse(samples, y, x)
    for index in np.flatnonzero(valid)[::900]:
        close(fit_each_fold(x, y, samples[index])[:2], rmses[index])
    gains = rmses[valid, 0] - rmses[valid, 1]
    assert saved["draws"] == len(samples) and saved["valid_draws"] == len(gains)
    close(np.percentile(gains, [2.5,97.5]), saved["gain_percentile_95"])


def check_correlation(x, y, expected):
    assert len(x) == 10
    r = correlation(x, y)
    # For n=10 the null density of r is proportional to (1-r*r)**3.
    def integral(t):
        return t - t**3 + 3*t**5/5 - t**7/7
    close(r, expected["r"])
    close(1 - integral(abs(r))/integral(1), expected["two_sided_p"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--result", type=Path, default=ROOT / "result.json")
    args = parser.parse_args()
    saved = json.loads(args.result.read_text())
    from_pdf = journal_visits(source_bytes(args.cache, "journal-supp.zip"))
    for matrix, workbook in zip(from_pdf, from_workbooks(args.cache)):
        np.testing.assert_array_equal(matrix, workbook)
    peg, oral, errors = from_pdf
    assert peg.shape == (N,6) and saved["participants"] == N and saved["visits_per_participant"] == 6
    assert int(errors.sum()) == saved["separately_recorded_mistakes"]
    # Compute changes from raw integer sums, independently of workbook phase means.
    x = (peg[:,3:].sum(1) - peg[:,:3].sum(1)) / 3
    y = (oral[:,3:].sum(1) - oral[:,:3].sum(1)) / 3
    check_model(x, y, saved["phase_change_validation"])
    check_model((3*peg[:,4] - peg[:,:3].sum(1))/3, oral[:,5] - oral[:,4],
                saved["week12_change_validation"])
    for i, arm in enumerate(ARMS):
        rows = slice(i*10, (i+1)*10)
        group = saved["arms"][arm]
        assert group["n"] == 10
        for label, matrix in [("oral_means", oral[rows]), ("assembly_means", peg[rows])]:
            close([matrix[:,:3].sum()/30, matrix[:,3:].sum()/30], group[label])
        close(x[rows].mean(), group["mean_assembly_change"])
        close(y[rows].mean(), group["mean_oral_change"])
        check_correlation(peg[rows,3:].sum(1), oral[rows,3:].sum(1),
                          group["intervention_level_association"])
        check_correlation(x[rows], y[rows], group["phase_change_association"])
    print("Verified 360 PDF/workbook entries, all 20 held-out people, both 10,000-draw "
          "intervals, delete-one ranges and published correlation inputs.")


if __name__ == "__main__":
    main()
