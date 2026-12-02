"""Independently reconstruct plot and site counts from Excel XML, using only the standard library."""

import argparse
import csv
import hashlib
import json
import math
import posixpath
import re
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from itertools import combinations_with_replacement
from pathlib import Path
from statistics import mean


SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
XLSX_SHA = "c9757f4c74369f4df34eac51f4dd32814413e5f8c44651cdd799b0d1b6c7768d"


def raw_rows(book, name):
    shared = ["".join(s.itertext()) for s in ET.fromstring(book.read("xl/sharedStrings.xml"))]
    sheets = ET.fromstring(book.read("xl/workbook.xml")).find(SHEET + "sheets")
    rels = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
    rid = next(s.attrib[RID] for s in sheets if s.get("name") == name)
    target = next(rel.get("Target") for rel in rels if rel.get("Id") == rid)
    path = target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
    with book.open(path) as stream:
        header = None
        for _, row in ET.iterparse(stream, events=["end"]):
            if row.tag != SHEET + "row":
                continue
            fields = {}
            for cell in row.findall(SHEET + "c"):
                col = re.match(r"[A-Z]+", cell.attrib["r"])[0]
                v = cell.findtext(SHEET + "v")
                if v is not None:
                    fields[col] = shared[int(v)] if cell.get("t") == "s" else v
            if header is None:
                header = fields
            else:
                yield {title: fields.get(col) for col, title in header.items()}
            row.clear()


def ordinal(s):
    return 60 if s == "TFINAL" else int(s.removeprefix("T"))


def label(i):
    return "TFINAL" if i == 60 else f"T{i}"


def day(serial):
    return (date(1899, 12, 30) + timedelta(days=int(float(serial)))).isoformat()


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def eq(observed, expected):
    assert math.isclose(float(observed), float(expected), rel_tol=1e-9, abs_tol=1e-8), (
        observed,
        expected,
    )


def metrics(rows):
    n = len(rows)

    def avg(seq):
        return sum(seq, Fraction(0)) / n

    changes = [r["y_h"] - r["y_l"] for r in rows]
    proportions = [Fraction(r["y_h"], r["n_h"]) - Fraction(r["y_l"], r["n_l"]) for r in rows]
    keys = {
        "sites": n,
        "low_start_mean": avg(r["n_l"] for r in rows),
        "high_start_mean": avg(r["n_h"] for r in rows),
        "low_living_mean": avg(r["y_l"] for r in rows),
        "high_living_mean": avg(r["y_h"] for r in rows),
        "count_difference": avg(changes),
        "survival_difference_pp": 100 * avg(proportions),
        "survivors_per_extra_transplant": avg(
            Fraction(d, r["n_h"] - r["n_l"]) for d, r in zip(changes, rows)
        ),
        "more_living": sum(d > 0 for d in changes),
        "ties": changes.count(0),
        "fewer_living": sum(d < 0 for d in changes),
        "lower_survival_fraction": sum(p < 0 for p in proportions),
    }
    for suffix, sign in (("more_living", 1), ("equal_living", 0), ("fewer_living", -1)):
        keys["lower_fraction_" + suffix] = sum(
            p < 0 and (int(d > 0) - int(d < 0)) == sign for p, d in zip(proportions, changes)
        )
    return keys


def compare_metrics(published, calculated):
    for key, value in calculated.items():
        eq(published[key], value)


def interval(rows):
    # Enumerate each multiset of sites and weight it by its multinomial multiplicity.
    histograms = []
    for hood in ("A", "H"):
        v = [r["y_h"] - r["y_l"] for r in rows if r["hood"] == hood]
        histogram = Counter()
        for sample in combinations_with_replacement(range(len(v)), len(v)):
            ways = math.factorial(len(v)) // math.prod(
                math.factorial(k) for k in Counter(sample).values()
            )
            histogram[sum(v[j] for j in sample)] += ways
        assert sum(histogram.values()) == len(v) ** len(v)
        histograms.append(histogram)
    totals = Counter()
    for a, wa in histograms[0].items():
        for b, wb in histograms[1].items():
            totals[a + b] += wa * wb
    n = sum(totals.values())
    cut = [math.ceil(Fraction(n, 40)), math.ceil(Fraction(39 * n, 40))]
    out = []
    for target in cut:
        so_far = 0
        for score, ways in sorted(totals.items()):
            so_far += ways
            if so_far >= target:
                out.append(score / len(rows))
                break
    return out


def verify(inputs, results):
    raw = inputs / "seedlings.xlsx"
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == XLSX_SHA
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE field (id INTEGER, site TEXT, plot TEXT, dose INTEGER, effective REAL, hood TEXT,
                 arm TEXT, k INTEGER, day TEXT, alive INTEGER CHECK(alive IN (0,1)), PRIMARY KEY(id,k))""")
    growth = set()
    with zipfile.ZipFile(raw) as book:

        def fields():
            for r in raw_rows(book, "Segnitz_2021_EcoEvo_survival"):
                yield (
                    int(r["id"]),
                    r["site"],
                    r["plot"],
                    int(r["density_number"]),
                    float(r["density_full_m2"]),
                    r["h.a"],
                    r["f.c"],
                    ordinal(r["census"]),
                    day(r["date"]),
                    int(r["living"]),
                )

        conn.executemany("INSERT INTO field VALUES(?,?,?,?,?,?,?,?,?,?)", fields())
        for r in raw_rows(book, "Segnitz_2021_EcoEvo_growth"):
            if not r["date"] or not day(r["date"]).startswith("2018-07"):
                continue
            try:
                value = float(r["log_biomass_estimated"])
            except (ValueError, TypeError):
                continue
            if math.isfinite(value):
                growth.add(int(r["id"]))

    conn.execute("""CREATE VIEW cells AS SELECT k, site, plot, dose, effective, hood, arm,
      min(day) AS first, max(day) AS last, count(*) AS known, sum(alive) AS live
      FROM field GROUP BY k, site, plot, dose, effective, hood, arm""")
    cells = {(r["k"], r["plot"]): r for r in conn.execute("SELECT * FROM cells")}
    raw_plots = read_csv(results / "plots.csv")
    assert len(raw_plots) == len(cells)
    used = set()
    for row in raw_plots:
        key = (ordinal(row["census"]), row["plot"])
        assert key not in used
        used.add(key)
        r = cells[key]
        assert (row["site"], row["neighborhood"], row["arm"], row["date_first"], row["date_last"]) == (
            r["site"],
            r["hood"],
            r["arm"],
            r["first"],
            r["last"],
        )
        for x, y in (
            ("alive", "live"),
            ("known", "known"),
            ("planted", "dose"),
            ("effective_density", "effective"),
        ):
            eq(row[x], r[y])
        eq(row["unresolved"], r["dose"] - r["known"])
    sql = """SELECT l.k, l.site, l.hood, l.arm, l.plot AS p_l, h.plot AS p_h, l.dose AS n_l, h.dose AS n_h,
      l.live AS y_l, h.live AS y_h FROM cells l JOIN cells h
      ON h.k=l.k AND h.site=l.site AND h.hood=l.hood AND h.arm=l.arm AND h.dose>l.dose"""
    pairs = {(r["k"], r["site"], r["arm"]): r for r in conn.execute(sql)}
    pair_file = read_csv(results / "pairs.csv")
    assert len(pair_file) == len(pairs)
    used.clear()
    visits = defaultdict(list)
    history = defaultdict(list)
    for v in pair_file:
        key = (ordinal(v["census"]), v["site"], v["arm"])
        assert key not in used
        used.add(key)
        r = pairs[key]
        assert (v["plot_low"], v["plot_high"], v["neighborhood"]) == (r["p_l"], r["p_h"], r["hood"])
        for x, y in (
            ("planted_low", "n_l"),
            ("planted_high", "n_h"),
            ("alive_low", "y_l"),
            ("alive_high", "y_h"),
        ):
            eq(v[x], r[y])
        for column in ("count_difference", "count_difference_lower", "count_difference_upper"):
            eq(v[column], r["y_h"] - r["y_l"])
        eq(v["survival_cross_product"], r["y_h"] * r["n_l"] - r["y_l"] * r["n_h"])
        single = metrics([r])
        eq(v["survival_difference_pp"], single["survival_difference_pp"])
        eq(v["survivors_per_extra_transplant"], single["survivors_per_extra_transplant"])
        visits[(r["k"], r["arm"])].append(r)
        if r["arm"] == "C" and r["k"] < 60 and r["y_h"] < r["y_l"]:
            history[r["site"]].append(r["k"])
    visit_file = read_csv(results / "visits.csv")
    assert {(ordinal(v["census"]), v["arm"]) for v in visit_file} == set(visits) and len(
        visit_file
    ) == len(visits)
    for v in visit_file:
        compare_metrics(v, metrics(visits[(ordinal(v["census"]), v["arm"])]))
    d = json.loads((results / "results.json").read_text())
    main = visits[(59, "C")]
    compare_metrics(d["primary"], metrics(main))
    assert d["primary"]["count_interval_95"] == interval(main)
    assert d["primary"]["count_bounds"] == [float(metrics(main)["count_difference"])] * 2
    for hood in ("H", "A"):
        compare_metrics(d["neighborhood"][hood], metrics([r for r in main if r["hood"] == hood]))
    for k in (57, 58, 59, 60):
        for arm in ("C", "F"):
            compare_metrics(d["later_visits"][arm + "_" + label(k)], metrics(visits[(k, arm)]))
    dropped = read_csv(results / "omissions.csv")
    assert {v["site_omitted"] for v in dropped} == {r["site"] for r in main} and len(dropped) == len(
        main
    )
    for v in dropped:
        m = metrics([r for r in main if r["site"] != v["site_omitted"]])
        for key in d["omission_range"]:
            eq(v[key], m[key])
    for key, values in d["omission_range"].items():
        eq(min(float(v[key]) for v in dropped), values[0])
        eq(max(float(v[key]) for v in dropped), values[1])
    for v in read_csv(results / "control_histories.csv"):
        times = sorted(history[v["site"]])
        eq(v["negative_visits"], len(times))
        assert [v["first_negative_visit"], v["last_negative_visit"]] == (
            [label(times[0]), label(times[-1])] if times else ["", ""]
        )
    eq(d["sites_ever_negative_by_t59"], sum(bool(times) for times in history.values()))
    status = {r["id"]: r for r in conn.execute("SELECT * FROM field WHERE k=59")}
    alive = {i for i, v in status.items() if v["alive"]}
    reversed_ids = {
        r[0]
        for r in conn.execute("""SELECT DISTINCT live.id FROM field live WHERE live.alive=1 AND EXISTS
      (SELECT 1 FROM field earlier WHERE earlier.id=live.id AND earlier.k<live.k AND earlier.alive=0)""")
    }
    assert d["audit"]["ids_with_live_after_dead"] == sorted(reversed_ids)
    assert d["audit"]["july_growth_measured_but_not_t59_live"] == sorted(growth - alive)
    assert d["audit"]["t59_live_without_july_growth_measure"] == sorted(alive - growth)
    for key, expected in (
        ("rows", conn.execute("SELECT count(*) FROM field").fetchone()[0]),
        ("tags", len(status)),
        ("july_growth_measured_ids", len(growth)),
        ("t59_living", len(alive)),
        ("baseline_living", sum(r["live"] for r in cells.values() if r["k"] == 0)),
        ("tfinal_living", sum(r["live"] for r in cells.values() if r["k"] == 60)),
        (
            "t59_tfinal_disagreements",
            conn.execute(
                "SELECT count(*) FROM field a JOIN field b ON a.id=b.id WHERE a.k=59 AND b.k=60 AND a.alive<>b.alive"
            ).fetchone()[0],
        ),
    ):
        eq(d["audit"][key], expected)
    date_reversals = conn.execute("""SELECT a.k, count(*) AS n, min(a.day), max(a.day), min(b.day), max(b.day)
         FROM field a JOIN field b ON a.id=b.id AND a.k+1=b.k WHERE a.day>b.day GROUP BY a.k ORDER BY a.k""").fetchall()
    assert d["audit"]["reversed_date_steps"] == [
        {
            "from": label(k),
            "to": label(k + 1),
            "ids": n,
            "earlier_label_date_range": [a, b],
            "later_label_date_range": [c, e],
        }
        for k, n, a, b, c, e in date_reversals
    ]
    suspects = reversed_ids | (growth ^ alive)
    flagged = read_csv(results / "flag_bounds.csv")
    agg_lo = []
    agg_hi = []
    for v in flagged:
        r = pairs[(59, v["site"], v["arm"])]

        def possible(plot):
            group = [z for z in status.values() if z["plot"] == plot]
            fixed = sum(z["alive"] for z in group if z["id"] not in suspects)
            return fixed, fixed + sum(z["id"] in suspects for z in group)

        least_h, most_h = possible(r["p_h"])
        least_l, most_l = possible(r["p_l"])
        lower, upper = least_h - most_l, most_h - least_l
        eq(v["lower_count_difference"], lower)
        eq(v["upper_count_difference"], upper)
        if v["arm"] == "C":
            agg_lo.append(lower)
            agg_hi.append(upper)
    sens = d["flagged_status_sensitivity"]
    eq(sens["flagged_tags_all"], len(suspects))
    eq(sens["flagged_control_tags"], sum(status[i]["arm"] == "C" for i in suspects))
    assert sens["control_mean_bounds"] == [mean(agg_lo), mean(agg_hi)]
    assert sens["control_reversal_count_bounds"] == [
        sum(x < 0 for x in agg_hi),
        sum(x < 0 for x in agg_lo),
    ]
    print(
        f"Verified {len(status)} original tags, {len(cells)} plot censuses, {len(pairs)} paired counts, {len(visits)} visit summaries, the exact stratified bootstrap, site deletions and status bounds."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    verify(args.inputs, args.results)
