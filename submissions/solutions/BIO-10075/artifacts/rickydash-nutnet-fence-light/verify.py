"""Check the cohort with independent SQL joins and refit all forecasts in decimal arithmetic."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal as D, InvalidOperation, getcontext
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from statistics import mean, quantiles

getcontext().prec = 45
MODELS = ("zero", "year_one", "richness", "richness_light")


def validated(text, count=False):
    try:
        x = D(text)
    except InvalidOperation:
        return None
    if not x.is_finite() or x < 0:
        return None
    if count and x != x.to_integral_value() or not count and x > 1:
        return None
    return text


def independent_pairs(source):
    if sha256(source.read_bytes()).hexdigest() != "bd8e4f57374e6b06cb26f39d84d87b216288ee63e8faf41d477378de59216601":
        raise ValueError("Input differs from the pinned source.")
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE field (s TEXT,b TEXT,p TEXT,yr INTEGER,t INTEGER,arm TEXT,r TEXT,l TEXT)")
    with source.open(encoding="utf-8-sig", newline="") as f:
        db.executemany("INSERT INTO field VALUES (?,?,?,?,?,?,?,?)", (
            (v["site_code"], v["block"], v["plot"], v["year"], v["year_trt"], v["trt"],
             validated(v["rich"], True), validated(v["proportion_par"])) for v in csv.DictReader(f)))
    db.executescript("""
        CREATE TABLE arm AS SELECT * FROM field
          WHERE arm IN ('NPK','NPK+Fence') GROUP BY s,b,t,arm HAVING COUNT(*)=1;
        CREATE UNIQUE INDEX ix ON arm(s,b,t,arm);
        CREATE VIEW gaps AS
          SELECT a.s,a.b,a.yr,a.t,a.p AS op,z.p AS fp,a.r AS orich,z.r AS frich,
                 a.l AS opar,z.l AS fpar FROM arm a JOIN arm z
            ON a.s=z.s AND a.b=z.b AND a.t=z.t AND a.yr=z.yr
          WHERE a.arm='NPK' AND z.arm='NPK+Fence' AND a.p!=z.p AND a.r IS NOT NULL AND z.r IS NOT NULL;
    """)
    pairs = {}
    for h in (3, 5, 7):
        for row in db.execute("""
            SELECT a.s,a.b,a.yr,c.yr,a.op,a.fp,a.orich,i.orich,c.orich,a.frich,i.frich,c.frich,
                   a.opar,i.opar,a.fpar,i.fpar FROM gaps a JOIN gaps i USING(s,b,op,fp)
                   JOIN gaps c USING(s,b,op,fp)
              WHERE a.t=0 AND i.t=1 AND c.t=? AND i.yr=a.yr+1 AND c.yr=a.yr+?
                AND a.opar IS NOT NULL AND a.fpar IS NOT NULL AND i.opar IS NOT NULL AND i.fpar IS NOT NULL
        """, (h, h)):
            site, block = row[:2]
            pairs[h, site, block] = (*row[2:6], *map(D, row[6:]))
    db.close()
    return pairs


def solve(matrix, rhs):
    aug = [list(row) + [v] for row, v in zip(matrix, rhs)]
    n = len(rhs)
    for i in range(n):
        j = max(range(i, n), key=lambda k: abs(aug[k][i]))
        aug[i], aug[j] = aug[j], aug[i]
        divisor = aug[i][i]
        if not divisor:
            raise ValueError("Singular normal equations.")
        aug[i] = [item / divisor for item in aug[i]]
        for k in range(n):
            if k != i:
                factor = aug[k][i]
                aug[k] = [a - factor * b for a, b in zip(aug[k], aug[i])]
    return [row[-1] for row in aug]


def fit(items, k):
    counts = Counter(site for site, _, _, _ in items)
    matrix = [[D(0) for _ in range(k)] for _ in range(k)]
    rhs = [D(0)] * k
    for site, _, x, y in items:
        for i in range(k):
            weight = x[i] / counts[site]
            rhs[i] += weight * y
            for j in range(k):
                matrix[i][j] += weight * x[j]
    return solve(matrix, rhs)


def check(source, packet):
    data = independent_pairs(source)
    with (packet / "input/pairs.csv").open() as f:
        included = {}
        for r in csv.DictReader(f):
            k = int(r["horizon"]), r["site"], r["block"]
            measures = [D(r[f"{arm}_rich_{v}"]) for arm in ("open", "fenced") for v in ("0", "1", "target")]
            light = [D(r[f"{arm}_par_{v}"]) for arm in ("open", "fenced") for v in ("0", "1")]
            included[k] = (int(r["baseline_year"]), int(r["target_year"]), r["open_plot"], r["fenced_plot"], *measures, *light)
    if data != included:
        raise ValueError("SQL field rows or measurements disagree.")
    def table(name, fields):
        with (packet / "results" / name).open() as f:
            return {tuple(r[j] for j in fields): r for r in csv.DictReader(f)}
    published = json.loads((packet / "results/scores.json").read_text())
    predicted = table("forecasts.csv", ["scenario", "site", "block"])
    site_errors = table("site_errors.csv", ["scenario", "site"])
    checked_p, checked_s = set(), set()
    difference = D(0)
    def compare(a, b):
        nonlocal difference
        difference = max(difference, abs(D(str(a)) - D(str(b))))
    for name, h in (("year3", 3), ("year5", 5), ("year7", 7), ("later_starts_year5", 5)):
        items, years = [], defaultdict(list)
        for (horizon, site, block), vals in data.items():
            if horizon != h:
                continue
            y0, _, _, _, ro0, ro1, rot, rf0, rf1, rft, po0, po1, pf0, pf1 = vals
            x = (D(1), rf0-ro0, rf1-ro1, D(100) * (pf1-po1-pf0+po0))
            items.append((site, block, x, rft-rot))
            years[site].append(y0)
        targets = [s for s in sorted(years) if name != "later_starts_year5" or min(years[s]) + 1 >= 2015]
        losses = {m: [] for m in MODELS}
        macro = {m: [] for m in MODELS}
        for site in targets:
            held = [r for r in items if r[0] == site]
            train = [r for r in items if r[0] != site and (name != "later_starts_year5" or
                     max(years[r[0]]) + h < min(years[site]) + 1)]
            widths = {"richness": 3, "richness_light": 4}
            params = {m: fit(train, k) for m,k in widths.items()}
            by_model = defaultdict(list)
            ksite = (name, site)
            checked_s.add(ksite)
            if int(site_errors[ksite]["training_sites"]) != len({r[0] for r in train}):
                raise ValueError("Training site sets differ in size.")
            for _, block, x, y in held:
                ident = (name, site, block)
                checked_p.add(ident)
                compare(y, predicted[ident]["observed_gap"])
                estimates = {"zero": D(0), "year_one": x[2]}
                estimates.update({m: sum(a*b for a,b in zip(beta, x)) for m,beta in params.items()})
                for m, value in estimates.items():
                    compare(value, predicted[ident][m])
                    error = abs(value-y)
                    losses[m].append(error)
                    by_model[m].append(error)
            for m in MODELS:
                local = mean(by_model[m])
                compare(local, site_errors[ksite][m])
                macro[m].append(local)
        report = published[name]
        compare(mean(mean(y for s, _, _, y in items if s == held) for held in targets), report["equal_site_observed_gap"])
        for m in MODELS:
            compare(mean(losses[m]), report["equal_block_mae"][m])
            compare(mean(macro[m]), report["equal_site_mae"][m])
        gains = [a-b for a,b in zip(macro["richness"], macro["richness_light"])]
        compare(mean(gains), report["richness_minus_richness_light_mae"])
        for x,y in zip(quantiles(gains,n=4,method="inclusive"), report["site_gain_quartiles"]):
            compare(x,y)
        if sum(g > 0 for g in gains) != report["sites_favoring_light"]:
            raise ValueError("Site direction count differs.")
        if name == "year5":
            for m, k in (("richness",3), ("richness_light",4)):
                for term, beta in zip(("intercept","rich_gap_0","rich_gap_1","light_change_pp"), fit(items,k)):
                    compare(beta, published["frozen"][m][term])
    if checked_p != set(predicted) or checked_s != set(site_errors) or difference > D("1e-8"):
        raise ValueError(f"Independent verification disagreed, maximum error {difference}.")
    return {"matched_block_horizon_rows": len(data), "block_scenario_rows": len(checked_p),
            "block_model_predictions": 4*len(checked_p), "site_scenario_rows": len(checked_s),
            "site_model_errors": 4*len(checked_s), "frozen_coefficients": 7,
            "maximum_absolute_numeric_difference": float(f"{difference:.4g}")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--packet", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = json.dumps(check(args.source, args.packet), indent=2) + "\n"
    if args.out:
        args.out.write_text(report)
    print(report, end="")
