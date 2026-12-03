"""Rebuild harvest cells in SQLite and sum admissible assignments by dynamic programming."""

import argparse
import csv
from fractions import Fraction
from functools import cache
import gzip
import json
import math
from pathlib import Path
import sqlite3

import numpy as np

FIELD = (("6.3", "6"), ("8.2", "8"), ("10", "10"),
         ("15.3", "15"), ("15.4", "15"), ("24.2", "24"))
SPECIES = ("Sapindus saponaria", "Cymbopetalum baillonii")
CONDITIONS = ("Covered Protected", "Covered Unprotected", "Exposed Protected", "Exposed Unprotected")


def grid(db, exclude_breaches):
    sql = """
        WITH tally AS (
          SELECT CASE WHEN plot IN ('10.2','10.3') THEN '10' ELSE plot END AS block,
                 above || ' ' || below AS treatment, species, COUNT(*) AS recovered
          FROM wet
          WHERE plot != 'Invernadero' AND
                (? = 0 OR tag NOT IN ('83','84','87','88','167'))
          GROUP BY block,treatment,species
        )
        SELECT b.name,t.name,s.name,COALESCE(tally.recovered,0)
        FROM blocks b CROSS JOIN treatments t CROSS JOIN species s
        LEFT JOIN tally ON tally.block=b.name AND tally.treatment=t.name AND tally.species=s.name
    """
    return {(b, t, s): n for b, t, s, n in db.execute(sql, (int(exclude_breaches),))}


def scores(cells, names, conditions):
    """Count matchings with a used-column mask, without listing permutations."""
    blocks = list(names)
    parents = dict(FIELD)
    n = len(blocks)
    m = n * len(conditions)

    def amounts(i, j):
        both_empty = 0
        missing_products = 0
        for t in conditions:
            x = cells[blocks[i], t, SPECIES[0]]
            y = cells[blocks[j], t, SPECIES[1]]
            both_empty += x == y == 0
            missing_products += (10 - x) * (10 - y)
        return both_empty, missing_products

    @cache
    def finish(i, used):
        if i == n:
            return (1, 0, 0, 0, 0)
        ways = empty = absent = 0
        lo = hi = None
        for j in range(n):
            if used & (1 << j) or parents[blocks[i]] == parents[blocks[j]]:
                continue
            count, e, a, low, high = finish(i + 1, used | (1 << j))
            if count == 0:
                continue
            pair_empty, pair_absent = amounts(i, j)
            ways += count
            empty += pair_empty * count + e
            absent += pair_absent * count + a
            lo = pair_empty + low if lo is None else min(lo, pair_empty + low)
            hi = pair_empty + high if hi is None else max(hi, pair_empty + high)
        return ways, empty, absent, lo, hi

    ways, combined_empty, combined_absent, low, high = finish(0, 0)
    actual_empty, actual_absent = map(sum, zip(*(amounts(i, i) for i in range(n))))
    pct_same = Fraction(100 * actual_empty, m)
    pct_other = Fraction(100 * combined_empty, ways * m)
    seed_same = Fraction(actual_absent, m)
    seed_other = Fraction(combined_absent, ways * m)
    metrics = dict(blocks=n, parents=len({parents[b] for b in blocks}), paired_lots=m,
                   seeds_by_design=m * 20, same_empty_pairs=actual_empty, valid_assignments=ways,
                   reference_min_percent=Fraction(100 * low, m), reference_max_percent=Fraction(100 * high, m),
                   same_empty_percent=pct_same, reference_empty_percent=pct_other, excess_empty_pp=pct_same-pct_other,
                   same_absent_seed_pair_percent=seed_same, reference_absent_seed_pair_percent=seed_other,
                   excess_absent_seed_pair_pp=seed_same-seed_other)
    for s in SPECIES:
        values = [cells[b, t, s] for b in blocks for t in conditions]
        metrics[s.split()[0].lower() + "_specimens"] = sum(values)
        metrics[s.split()[0].lower() + "_empty_lots"] = values.count(0)
    return metrics


def verify(infile, result_dir):
    db = sqlite3.connect(":memory:")
    db.executescript("""
      CREATE TABLE wet(tag TEXT,plot TEXT,species TEXT,above TEXT,below TEXT,
                       PRIMARY KEY(tag,species));
      CREATE TABLE blocks(name TEXT PRIMARY KEY,parent TEXT);
      CREATE TABLE treatments(name TEXT PRIMARY KEY);
      CREATE TABLE species(name TEXT PRIMARY KEY);
    """)
    opener = gzip.open if infile.suffix == ".gz" else open
    with opener(infile, "rt", encoding="utf-8-sig", newline="") as file:
        header = next(csv.reader(file))
    columns = [header.index(k) for k in ("ID", "Plot", "Species", "Aboveground", "Belowground")]
    records = np.loadtxt(infile, dtype=str, delimiter=",", usecols=columns, skiprows=1,
                         ndmin=2, comments=None, quotechar='"', encoding="utf-8-sig")
    db.executemany("INSERT INTO wet VALUES (?,?,?,?,?)", records.tolist())
    db.executemany("INSERT INTO blocks VALUES (?,?)", FIELD)
    db.executemany("INSERT INTO treatments VALUES (?)", ((t,) for t in CONDITIONS))
    db.executemany("INSERT INTO species VALUES (?)", ((s,) for s in SPECIES))
    full, filtered = grid(db, False), grid(db, True)
    archived = json.loads((result_dir / "scores.json").read_text())
    assert archived["source_rows_per_ledger"] == db.execute("SELECT COUNT(*) FROM wet").fetchone()[0]
    assert archived["field_specimens"] == sum(full.values()) == db.execute(
        "SELECT COUNT(*) FROM wet WHERE plot != 'Invernadero'").fetchone()[0]
    with (result_dir / "lot_counts.csv").open(newline="") as f:
        listed = list(csv.DictReader(f))
    assert len(listed) == len(full) == 48
    grid_seen = set()
    for row in listed:
        b = row["block"]
        t = " ".join((row["aboveground"], row["belowground"]))
        k = b, t, row["species"]
        assert k not in grid_seen and int(row["recorded_specimens"]) == full[k]
        grid_seen.add(k)
        assert row["parent"] == dict(FIELD)[b] and int(row["in_primary"]) == (b != "10")
        assert int(row["seeds_by_design"]) == 10 and 0 <= full[k] <= 10
    assert grid_seen == set(full)

    physical = [b for b, _ in FIELD if b != "10"]
    checks = [(archived["primary"], scores(full, physical, CONDITIONS)),
              (archived["including_pooled_plot_10"], scores(full, dict(FIELD), CONDITIONS)),
              (archived["excluding_compromised_tags"], scores(filtered, physical, CONDITIONS))]
    for condition in CONDITIONS:
        checks.append((archived["by_treatment"][condition], scores(full, physical, [condition])))
    for parent in {p for _, p in FIELD if p != "10"}:
        remaining = [b for b in physical if dict(FIELD)[b] != parent]
        checks.append((archived["drop_parent"][parent], scores(full, remaining, CONDITIONS)))
    nmetrics = 0
    for reported, independent in checks:
        assert set(reported) == set(independent)
        for key, value in independent.items():
            if not math.isclose(reported[key], float(value), rel_tol=0, abs_tol=1e-12):
                raise ValueError(f"Disagreement for {key}: {reported[key]} versus {value}")
            nmetrics += 1
    db.close()
    summary = {"source_lots_checked":len(full), "comparisons_checked":len(checks),
               "numeric_comparison_fields_checked":nmetrics, "source_totals_checked":2,
               "primary_excess_pp_numerator":checks[0][1]["excess_empty_pp"].numerator,
               "primary_excess_pp_denominator":checks[0][1]["excess_empty_pp"].denominator}
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wet_csv", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    report = verify(args.wet_csv, args.results)
    output = json.dumps(report, indent=2) + "\n"
    (args.results / "independent.json").write_text(output)
    print(output, end="")
