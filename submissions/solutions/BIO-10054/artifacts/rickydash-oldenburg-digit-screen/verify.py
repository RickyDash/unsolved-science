"""Independently verify the published counts, intervals and reweighted sensitivity gap."""

import argparse
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import sqlite3
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
from scipy.stats import binom, binomtest

HERE = Path(__file__).resolve().parent
LABELS = ("25_to_40", "40_to_55", "over_55")


def require_close(actual, expected, tolerance=1e-12):
    if not np.allclose(actual, expected, rtol=0, atol=tolerance):
        raise AssertionError(f"Verification mismatch: {actual} versus {expected}")


def relational_copy(path):
    metadata = json.loads((HERE / "sources.json").read_text())
    if path is None:
        with urlopen(metadata["archive_url"], timeout=90) as response:
            blob = response.read()
    else:
        blob = path.read_bytes()
    if sha256(blob).hexdigest() != metadata["archive_sha256"]:
        raise ValueError("Archive checksum mismatch")
    con = sqlite3.connect(":memory:")
    with ZipFile(io.BytesIO(blob)) as archive:
        for name in ("audiogram", "audiogram_line", "audiogram_point", "digit_triplets_test"):
            raw = archive.read("data/data/" + name + ".json").decode("utf-8-sig")
            con.execute(f"CREATE TABLE {name} AS SELECT value AS j FROM json_each(?)", (raw,))
    con.executescript("""
        CREATE INDEX line_by_audiogram ON audiogram_line ((j->>'audiogramid'));
        CREATE INDEX points_by_line ON audiogram_point ((j->>'audiogramlineid'));
        CREATE TABLE ears AS
        SELECT a.j->>'clientid' AS person, a.j->>'date' AS adate, l.j->>'side' AS side,
               count(*) AS readings, count(DISTINCT p.j->>'frequency') AS frequencies,
               avg(p.j->>'level') AS pta
        FROM audiogram a
        JOIN audiogram_line l ON l.j->>'audiogramid' = a.j->>'audiogramid'
        JOIN audiogram_point p ON p.j->>'audiogramlineid' = l.j->>'audiogramlineid'
        WHERE l.j->>'reference' = 'dB HL' AND l.j->>'transducertype' = 'ac'
              AND l.j->>'signaltype' = 'sine' AND l.j->>'type' = 'htl'
              AND l.j->>'side' IN ('left','right') AND p.j->>'status' = 'Normal'
              AND json_type(p.j,'$.level') IN ('integer','real')
              AND p.j->>'frequency' IN (500, 1000, 2000, 4000)
        GROUP BY person, adate, side;
        CREATE INDEX ear_by_person ON ears (person, side);

        CREATE TABLE matched AS
        SELECT d.j->>'clientid' AS person, d.j->>'SRT' AS srt, d.j->>'noiselevel' AS noise,
               abs(julianday(d.j->>'date') - julianday(e1.adate)) AS gap,
               e1.pta AS left_pta, e2.pta AS right_pta
        FROM digit_triplets_test d
        JOIN ears e1 ON e1.person = d.j->>'clientid' AND e1.side = 'left'
        JOIN ears e2 ON e2.person = d.j->>'clientid' AND e2.side = 'right' AND e1.adate = e2.adate
        WHERE min(e1.readings, e2.readings) = 4 AND max(e1.readings, e2.readings) = 4
              AND min(e1.frequencies, e2.frequencies) = 4
              AND d.j->>'transducertype' = 'ff' AND d.j->>'side' = 'binaural'
              AND json_type(d.j,'$.SRT') IN ('integer','real');
    """)
    n, unique = con.execute("SELECT count(*), count(DISTINCT person) FROM matched").fetchone()
    if n != unique:
        raise ValueError("Reference join duplicated listeners")
    return con


def independent_rate(count, total, recorded):
    if (recorded["count"], recorded["total"]) != (count, total):
        raise AssertionError("Aggregate numerator or denominator mismatch")
    if total:
        ci = binomtest(count, total).proportion_ci(confidence_level=0.95, method="wilson")
        require_close([count / total, ci.low, ci.high], [recorded["rate"], *recorded["interval95"]])
        return ci


def check_table(con, stored, where="noise=65", pta=25, cutoff=-7.1, strict=False):
    comparison = ">" if strict else ">="
    rowset = con.execute(f"""
        SELECT (left_pta > :pta) + (right_pta > :pta), SUM(srt {comparison} :cutoff),
               count(*), SUM(srt = :cutoff)
        FROM matched WHERE {where} GROUP BY 1 ORDER BY 1
    """, {"pta": pta, "cutoff": cutoff}).fetchall()
    if sum(r[2] for r in rowset) != stored["n"] or sum(r[3] for r in rowset) != stored["score_ties"]:
        raise AssertionError("Incorrect cohort size or boundary ties")
    if [r[0] for r in rowset] != [0, 1, 2]:
        raise AssertionError("Expected all three hearing categories in this fixed release")
    (_, f, n, _), (_, u, m, _), (_, b, k, _) = rowset
    independent_rate(n - f, n, stored["specificity_neither"])
    uci = independent_rate(u, m, stored["sensitivity_one"])
    bci = independent_rate(b, k, stored["sensitivity_both"])
    independent_rate(b + u, m + k, stored["sensitivity_either"])
    independent_rate(n - f + m - u, n + m, stored["specificity_better_ear_definition"])
    gap = b / k - u / m
    endpoints = [gap - math.dist([b / k, u / m], [bci.low, uci.high]),
                 gap + math.dist([b / k, u / m], [bci.high, uci.low])]
    require_close([gap, *endpoints], [stored["both_minus_one"]["difference"],
                                      *stored["both_minus_one"]["interval95"]])


def exact_conditional_interval(cells):
    """Enumerate the bootstrap distribution, independently of the simulated draws.

    The unilateral stratum weights are n_i / N, so the unilateral total is a
    convolution of binomial counts divided by N. Bilateral rates retain their
    three distinct denominators. Dropped tail probability is checked below.
    """
    unilateral_n = sum(n for _, n, _, _ in cells)
    unilateral = np.array([1.0])
    values = np.array([0.0])
    mass = np.array([1.0])
    for u, m, b, n in cells:
        unilateral = np.convolve(unilateral, binom.pmf(np.arange(m + 1), m, u / m))
        k = np.arange(n + 1)
        pmf = binom.pmf(k, n, b / n)
        keep = pmf > 1e-15
        values = (values[:, None] + m * k[keep] / (unilateral_n * n)).ravel()
        mass = (mass[:, None] * pmf[keep]).ravel()
    differences = (values[:, None] - np.arange(unilateral_n + 1) / unilateral_n).ravel()
    probabilities = (mass[:, None] * unilateral).ravel()
    if abs(probabilities.sum() - 1) > 1e-12:
        raise AssertionError("Lost probability mass in the discrete calculation")
    order = np.argsort(differences)
    cdf = probabilities[order].cumsum()
    return differences[order][np.searchsorted(cdf, [0.025, 0.975])]


def check_standardization(con, stored):
    result = con.execute("""
        SELECT CASE WHEN max(left_pta,right_pta)<=40 THEN 0
                    WHEN max(left_pta,right_pta)<=55 THEN 1 ELSE 2 END AS band,
               sum((min(left_pta,right_pta)<=25) AND srt>=-7.1), sum(min(left_pta,right_pta)<=25),
               sum((min(left_pta,right_pta)>25) AND srt>=-7.1), sum(min(left_pta,right_pta)>25)
        FROM matched WHERE noise=65 AND max(left_pta,right_pta)>25 GROUP BY band ORDER BY band
    """).fetchall()
    if [LABELS[band] for band, *_ in result] != stored["common_strata"]:
        raise AssertionError("Common severity bands differ")
    cells = [r[1:] for r in result]
    totals = {"one": sum(m for _, m, _, _ in cells), "both": sum(n for _, _, _, n in cells)}
    if totals != stored["retained"]:
        raise AssertionError("Common-support counts differ")
    weighted_bilateral = 0.0
    for label, (u, m, b, n) in zip(LABELS, cells):
        independent_rate(u, m, stored["cells"][label]["one"])
        independent_rate(b, n, stored["cells"][label]["both"])
        weight = m / totals["one"]
        require_close(weight, stored["one_ear_weights"][label])
        weighted_bilateral += weight * b / n
    unilateral = sum(u for u, _, _, _ in cells) / totals["one"]
    require_close([weighted_bilateral, unilateral, weighted_bilateral - unilateral],
                  [stored["standardized_sensitivity"]["both"], stored["standardized_sensitivity"]["one"],
                   stored["both_minus_one"]])
    exact = exact_conditional_interval(cells)
    require_close(exact, stored["conditional_bootstrap95"], tolerance=0.005)
    return exact


def verify(con, result):
    flow = result["flow"]
    for table, field in [("audiogram", "audiogram_listeners"), ("digit_triplets_test", "screen_listeners")]:
        n, unique = con.execute(f"SELECT count(*),count(DISTINCT j->>'clientid') FROM {table}").fetchone()
        if n != unique or n != flow[field]:
            raise AssertionError("Source cohort size mismatch")
    missing = con.execute("""SELECT count(*) FROM digit_triplets_test d
        LEFT JOIN audiogram a ON d.j->>'clientid'=a.j->>'clientid' WHERE a.j IS NULL""").fetchone()[0]
    if missing != 0 or flow["audiogram_only"] != 0:
        raise AssertionError("Source tables contain different listeners")
    counts = dict(con.execute("SELECT cast(noise AS text),count(*) FROM matched GROUP BY noise"))
    if counts != result["complete_by_noise_db_spl"] or sum(counts.values()) != flow["complete"]:
        raise AssertionError("Incomplete or differently grouped source data")
    if flow["incomplete_bilateral_reference"] != flow["screen_listeners"] - flow["complete"]:
        raise AssertionError("Incorrect number of missing bilateral references")
    days = [r[0] for r in con.execute("SELECT gap FROM matched WHERE noise=65")]
    stored_days = result["primary_date_gap_days"]
    require_close([sum(d == 0 for d in days), np.median(days), max(days), sum(d <= 30 for d in days)],
                  [stored_days[k] for k in ("same_day", "median", "maximum", "within_30_days")])
    check_table(con, result["primary"])
    checks = result["sensitivity_checks"]
    check_table(con, checks["pta_above_20"], pta=20)
    check_table(con, checks["boundary_minus_5_1"], cutoff=-5.1)
    check_table(con, checks["strictly_above_minus_7_1"], strict=True)
    check_table(con, checks["include_80_db_spl"], where="1=1")
    check_table(con, checks["same_recorded_day"], where="noise=65 AND gap=0")
    exact = check_standardization(con, result["worse_ear_severity"])
    print(f"Verified {sum(counts.values())} pairs, six screening tables, all rate and difference intervals, "
          f"and three severity strata. Exact conditional 95% endpoints: {exact[0]:.6f}, {exact[1]:.6f}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Optional local copy of the versioned data.zip")
    parser.add_argument("--result", type=Path, default=HERE / "result.json")
    args = parser.parse_args()
    with relational_copy(args.archive) as database:
        verify(database, json.loads(args.result.read_text()))
