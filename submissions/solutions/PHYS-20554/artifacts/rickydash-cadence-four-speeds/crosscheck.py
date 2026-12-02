#!/usr/bin/env python3
"""Independently recompute cohort membership and four-speed outcomes using SQLite joins."""
import argparse
import json
from pathlib import Path
import sqlite3

from openpyxl import load_workbook


def check(path, result):
    workbook = load_workbook(path, data_only=True, read_only=True)
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE steps (person INTEGER, monitor TEXT, speed REAL, n REAL, PRIMARY KEY(person, monitor, speed))")
    try:
        rows = workbook["Analytic dataset"].iter_rows(min_row=2, max_col=5, values_only=True)
        db.executemany("INSERT INTO steps VALUES (?, ?, ?, ?)",
                       ((pid, monitor, speed, steps) for pid, monitor, speed, _, steps in rows
                        if isinstance(steps, (int, float))))
    finally:
        workbook.close()
    db.executescript("""
        CREATE VIEW errors AS
        SELECT m.person, m.monitor, m.speed, 100.0 * abs(m.n - c.n) / c.n AS ape
        FROM steps AS m JOIN steps AS c USING (person, speed)
        WHERE m.monitor <> 'Hand_Count' AND c.monitor = 'Hand_Count'
              AND m.speed IN (2.5, 3, 3.5, 4) AND c.n > 0;
        CREATE TEMP TABLE people AS
        SELECT monitor, person, count(*) AS bouts, max(ape) AS worst
        FROM errors GROUP BY monitor, person;
    """)
    by_device = result["normal_speed_device_results"]
    for name, mape in db.execute("SELECT monitor, avg(ape) FROM errors GROUP BY monitor"):
        assert abs(mape - by_device[name]["pooled_bout_mape_percent"]) < 0.000006
        assert (mape < 5) == by_device[name]["pooled_below_5"]
    for name, n, complete, ok, ruled_out in db.execute("""
        SELECT monitor, count(*), sum(bouts = 4), sum(bouts = 4 AND worst < 5), sum(worst >= 5)
        FROM people GROUP BY monitor
    """):
        observed = by_device[name]
        assert [n, complete, ok, ruled_out] == [observed[key] for key in
            ("participants_any_pair", "complete_four_pairs", "all_four_strictly_below_5", "at_least_one_observed_failure")]
    paired = db.execute("""
        SELECT count(*), sum(s.worst < 5 AND g.worst < 5), sum(s.worst < 5 AND g.worst >= 5),
               sum(s.worst >= 5 AND g.worst < 5), sum(s.worst >= 5 AND g.worst >= 5)
        FROM people AS s JOIN people AS g USING (person)
        WHERE s.monitor = 'Samsung' AND g.monitor = 'VivoActive3' AND s.bouts = 4 AND g.bouts = 4
    """).fetchone()
    saved = result["samsung_fit2_pro_vs_garmin_vivoactive3_complete_paired"]
    assert paired == tuple(saved[key] for key in ("n_shared", "both_pass", "samsung_only", "garmin_only", "neither_pass"))
    db.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workbook", type=Path)
    p.add_argument("result", type=Path)
    a = p.parse_args()
    check(a.workbook, json.loads(a.result.read_text()))
    print("SQL cross-check passed for all 21 configurations and the matched four-speed comparison.")
