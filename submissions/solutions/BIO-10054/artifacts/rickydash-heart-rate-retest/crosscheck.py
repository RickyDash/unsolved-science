"""Cross-check the published thresholds and agreement calculations using the archived Git blobs."""

import argparse
import base64
import csv
import hashlib
import json
import math
import sqlite3
import statistics
import subprocess
from pathlib import Path

import numpy as np
from scipy.special import betaincinv

BLOBS = {
    "Del1_psychophysics.txt": "4ed47e5269ab86a4db37bc6559e155316942a927",
    "Del2_psychophysics.txt": "553a79f1fb4ee836f0af1fc20263073fc8c89701",
    "summary.txt": "db4f036531668abe3c8fc6bba72b12c3cca9fd62",
    "5-Correlations.ipynb": "a4521a56e223ff63dd8c0449df538a0b0e1d284b",
}


def verify_blob(path, git_sha):
    data = path.read_bytes()
    git_header = f"blob {len(data)}\0".encode()
    if hashlib.sha1(git_header + data).hexdigest() != git_sha:
        raise ValueError(f"Unexpected Git blob for {path.name}")


def source_pairs(directory):
    db = sqlite3.connect(":memory:")
    db.execute("create table thresholds(visit int, person text, threshold real, primary key(visit,person))")
    for number in (1, 2):
        with (directory / f"Del{number}_psychophysics.txt").open() as f:
            for row in csv.DictReader(f):
                value = row["BayesianThreshold"]
                if row["Modality"] == "Intero" and value and math.isfinite(float(value)):
                    db.execute("insert into thresholds values(?,?,?)", (number, row["Subject"], float(value)))
    paired = db.execute("""
        select a.person, a.threshold, b.threshold from thresholds a join thresholds b using(person)
        where a.visit=1 and b.visit=2 order by a.person
    """).fetchall()
    all_first = [r[0] for r in db.execute("select threshold from thresholds where visit=1")]
    second_n, = db.execute("select count(*) from thresholds where visit=2").fetchone()
    db.close()
    ref = {}
    with (directory / "summary.txt").open() as f:
        for row in csv.DictReader(f):
            if row["Modality"] == "Intero" and row["BayesianThreshold"]:
                ref[row["Subject"], row["Session"]] = float(row["BayesianThreshold"])
    overlap = 0
    for person, x, y in paired:
        if (person, "Del1") in ref and (person, "Del2") in ref:
            assert abs(ref[person, "Del1"] - x) < 1e-9 and abs(ref[person, "Del2"] - y) < 1e-9
            overlap += 1
    assert overlap == 177
    return all_first, second_n, [(x, y) for _, x, y in paired]


def tails(data):
    cuts = statistics.quantiles(data, n=40, method="inclusive")
    return [cuts[0], cuts[-1]]


def close(actual, saved):
    np.testing.assert_allclose(actual, saved, rtol=0, atol=1e-8)


def verify(directory, saved):
    for name, sha in BLOBS.items():
        verify_blob(directory / name, sha)
    first, n_second, pair = source_pairs(directory)
    n = len(pair)
    assert [len(first), n_second, n] == [saved[k] for k in ("first_visit_finite", "second_visit_finite", "paired_finite")]
    assert saved["participant_bootstrap_replicates"] == 9999 and saved["seed"] == 108239
    agreement, sign = saved["agreement"], saved["direction"]
    x, y = zip(*pair, strict=True)
    rho = statistics.correlation(x, y)
    close(rho, agreement["pearson_r"])
    # Verify n and r against the numeric output preserved by the original authors.
    nb = json.loads((directory / "5-Correlations.ipynb").read_text())
    outputs = ["".join(o.get("data", {}).get("text/plain", []))
               for cell in nb["cells"] for o in cell.get("outputs", [])]
    assert any(f"pearson  {n}  {rho:.5f}" in row for row in outputs)
    change = np.asarray(y) - x
    bias, sd = statistics.mean(change), statistics.stdev(change)
    close(bias, agreement["mean_difference_visit2_minus_visit1_bpm"])
    close(sd, agreement["sd_difference_bpm"])
    close([bias - 1.96*sd, bias + 1.96*sd], agreement["limits_of_agreement_bpm"])
    close(tails(change), agreement["empirical_central_95_differences_bpm"])
    close(statistics.median(map(abs, change)), agreement["median_absolute_difference_bpm"])

    rng = np.random.default_rng(108239)
    lo, hi = [], []
    for draw in rng.integers(n, size=(9999, n)):
        weights = np.bincount(draw, minlength=n)
        total = weights @ change
        variance = (weights @ (change**2) - total**2/n) / (n-1)
        half = 1.96 * math.sqrt(variance)
        lo.append(total/n - half)
        hi.append(total/n + half)
    close(tails(lo), agreement["lower_limit_bootstrap_95"])
    close(tails(hi), agreement["upper_limit_bootstrap_95"])

    under, over = sum(z < 0 for z in first), sum(z > 0 for z in first)
    assert under == sign["first_visit_under_for_majority"] and under + over == sign["first_visit_nonzero_for_majority"]
    matrix = np.zeros((2, 2), dtype=int)
    gains = []
    default_success = 0
    negative_defaults = 0
    for old, new in pair:
        if old == 0 or new == 0:
            continue
        old_under, new_under = old < 0, new < 0
        matrix[int(not old_under), int(not new_under)] += 1
        votes_under, votes_over = under - old_under, over - (not old_under)
        assert votes_under != votes_over
        default = votes_under > votes_over
        negative_defaults += default
        default_success += default == new_under
        gains.append(int(old_under == new_under) - int(default == new_under))
    assert matrix.ravel().tolist() == [sign[k] for k in ("first_under_second_under", "first_under_second_over",
                                                         "first_over_second_under", "first_over_second_over")]
    m = len(gains)
    switches = m - int(np.trace(matrix))
    assert (sign["paired_nonzero"], sign["pairs_with_exact_zero"], sign["sign_changes"]) == (m, n-m, switches)
    assert sign["personal_sign_correct"] == np.trace(matrix)
    assert sign["majority_sign_correct"] == default_success and sign["majority_rule_under_predictions"] == negative_defaults
    close(switches/m, sign["sign_change_proportion"])
    close([betaincinv(switches, m-switches+1, 0.025), betaincinv(switches+1, m-switches, 0.975)],
          sign["sign_change_exact_95"])
    win, loss = gains.count(1), gains.count(-1)
    assert (win, loss) == (sign["personal_only_correct"], sign["majority_only_correct"])
    close(sum(gains)/m, sign["accuracy_gain_personal_minus_majority"])
    p = min(1.0, 2 * sum(math.comb(win+loss, j) for j in range(min(win, loss)+1)) / 2**(win+loss))
    close(p, sign["paired_mcnemar_exact_two_sided_p"])
    sampled = [np.bincount(draw, minlength=m) @ gains / m for draw in rng.integers(m, size=(9999, m))]
    close(tails(sampled), sign["accuracy_gain_paired_bootstrap_95"])
    print("PASS: 179 paired thresholds, notebook Pearson result, 177 pairs in a second table, "
          "agreement limits, classification counts, exact tests and bootstrap intervals.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", type=Path)
    cli.add_argument("result", type=Path)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    if args.fetch:
        args.sources.mkdir(parents=True, exist_ok=True)
        for filename, sha in BLOBS.items():
            url = f"https://api.github.com/repos/embodied-computation-group/CardioceptionPaper/git/blobs/{sha}"
            response = subprocess.check_output(["curl", "-fLsS", "--retry", "2", "--max-time", "45", url])
            blob = json.loads(response)
            assert blob["sha"] == sha and blob["encoding"] == "base64"
            (args.sources / filename).write_bytes(base64.b64decode(blob["content"]))
    verify(args.sources, json.loads(args.result.read_text()))
