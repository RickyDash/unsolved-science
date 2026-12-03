"""Score the Seattle heat budgets using NPS stage dates and station USW00013743."""
import argparse
import csv
import gzip
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from statistics import mean, median

TRAIN = tuple(range(2004, 2017))
STAGES = ("green", "visible", "extension", "peduncle", "puffy")
METHODS = ("calendar", "seattle_weather", "local_weather", "seattle_analog", "local_analog",
           "seattle_include_start", "local_include_start")
DAY = timedelta(days=1)


class TableReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.table = None
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None


def nps(path):
    parser = TableReader()
    parser.feed(gzip.decompress(path.read_bytes()).decode("utf-8-sig"))
    header = ["Year", "Green Buds", "Florets Visible", "Extension of Florets", "Peduncle Elongation",
              "Puffy White", "Peak Bloom"]
    table, = [t for t in parser.tables if t and t[0] == header]
    out = {}
    for row in table[1:]:
        year = int(row[0])
        dates = [datetime.strptime(f"{year} {s.strip('*').replace('.', '')}", "%Y %b %d").date()
                 for s in row[1:]]
        assert len(dates) == 6 and year not in out and dates == sorted(dates)
        out[year] = dict(zip((*STAGES, "peak"), dates))
    return out


def weather(path):
    per_day = defaultdict(dict)
    with gzip.open(path, "rt", newline="") as f:
        for row in csv.DictReader(f):
            assert row["ID"] == "USW00013743" and row["ELEMENT"] in ("TMIN", "TMAX")
            if row["Q_FLAG"]:
                continue
            d = datetime.strptime(row["DATE"], "%Y%m%d").date()
            obs = per_day[d]
            assert row["ELEMENT"] not in obs
            obs[row["ELEMENT"]] = int(row["DATA_VALUE"])
    raw_mean = {}
    for d, obs in per_day.items():
        if len(obs) == 2:
            assert -900 < obs["TMIN"] <= obs["TMAX"] < 900
            raw_mean[d] = obs["TMIN"] + obs["TMAX"]  # Mean degrees C multiplied by 20.
    return raw_mean


def budget20(value):
    return int(Decimal(value) * 20)


def heat_sum(start, stop, heat, include_start=False):
    d = start if include_start else start + DAY
    return sum(heat[d + i * DAY] for i in range((stop - d).days + 1))


def waiting_time(start, target, heat, include_start=False):
    total = 0
    d = start if include_start else start + DAY
    while d.month <= 5 and d.year == start.year:
        total += heat[d]
        if total >= target:
            return (d - start).days
        d += DAY
    raise ValueError(f"Threshold unreached in supplied forcing period for {start}")


def same_date(d, year):
    if (d.month, d.day) == (2, 29):
        return date(year, 3, 1) - DAY
    return d.replace(year=year)


def training(censuses, thresholds, heat):
    rules = {}
    for stage, target in zip(STAGES, thresholds):
        days, sums, inclusive = [], [], []
        for yr in TRAIN:
            start, stop = censuses[yr][stage], censuses[yr]["peak"]
            days.append((stop - start).days)
            sums.append(heat_sum(start, stop, heat))
            inclusive.append(heat_sum(start, stop, heat, True))
        rules[stage] = {"n_years": len(days), "seattle_threshold": target / 20,
                        "local_days": median(days), "local_threshold": median(sums) / 20,
                        "local_threshold_include_start": median(inclusive) / 20}
    return rules


def save_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows):
    if not rows:
        return {"years": 0}
    s = {"years": len(rows), "mean_observed_lead_days": mean(r["observed_lead"] for r in rows)}
    for m in METHODS:
        err = [r[m] - r["observed_lead"] for r in rows]
        s[m] = {"mae": mean(abs(e) for e in err), "bias": mean(err)}
    return s


def run(inputs, out):
    before = nps(inputs / "nps-legacy.html.gz")
    current = nps(inputs / "nps-current.html.gz")
    assert set(before) == set(TRAIN) and set(current) == set(range(2004, 2027))
    nps_changes = [{"year": y, "stage": s, "legacy": before[y][s].isoformat(),
                    "current": current[y][s].isoformat()} for y in TRAIN for s in (*STAGES, "peak")
                   if before[y][s] != current[y][s]]
    with (inputs / "seattle-table2.csv").open() as f:
        source = list(csv.DictReader(f))
    assert [r["from_stage"] for r in source] == ["red", *STAGES]
    increments = [budget20(r["mean_degree_days"]) for r in source[1:]]
    thresholds = [sum(increments[i:]) for i in range(len(STAGES))]
    temperatures = weather(inputs / "ghcn-daily.csv.gz")
    heat = {d: max(0, t - 56) for d, t in temperatures.items()}
    # The archived fixed extract covers every day needed by every registered comparison.
    all_days = [date(y, 2, 1) + i * DAY for y in range(2004, 2027)
                for i in range((date(y, 6, 1) - date(y, 2, 1)).days)]
    assert set(all_days) == set(temperatures)
    rules = training(before, thresholds, heat)
    rows = []
    for yr in range(2017, 2027):
        green = current[yr]["green"]
        def week(d):
            return mean(temperatures[d + i * DAY] / 20 for i in range(1, 8))
        observed, reference = week(green), median(week(same_date(green, y)) for y in TRAIN)
        for stage, target in zip(STAGES, thresholds):
            start, peak = current[yr][stage], current[yr]["peak"]
            rule = rules[stage]
            local = round(rule["local_threshold"] * 20)
            local_inc = round(rule["local_threshold_include_start"] * 20)
            donors = [same_date(start, y) for y in TRAIN]
            rows.append({"year": yr, "stage": stage, "start": start.isoformat(), "peak": peak.isoformat(),
                         "observed_lead": (peak - start).days, "field_heat_sum": heat_sum(start, peak, heat) / 20,
                         "green_week_c": observed, "green_week_reference_c": reference,
                         "cool_week": observed < reference, "calendar": rule["local_days"],
                         "seattle_weather": waiting_time(start, target, heat),
                         "local_weather": waiting_time(start, local, heat),
                         "seattle_analog": median(waiting_time(d, target, heat) for d in donors),
                         "local_analog": median(waiting_time(d, local, heat) for d in donors),
                         "seattle_include_start": waiting_time(start, target, heat, True),
                         "local_include_start": waiting_time(start, local_inc, heat, True)})
    primary = [r for r in rows if r["year"] >= 2018]
    groups = {"2018_2026": primary, "2017_freeze": [r for r in rows if r["year"] == 2017],
              "including_2017": rows, "2026_postpublication": [r for r in rows if r["year"] == 2026]}
    groups["cool_after_green"] = [r for r in primary if r["cool_week"]]
    groups["other_after_green"] = [r for r in primary if not r["cool_week"]]
    group_scores = {key: {stage: summarize([r for r in selection if r["stage"] == stage])
                          for stage in STAGES} for key, selection in groups.items()}
    greens = [r for r in primary if r["stage"] == "green"]
    def gain(row):
        return abs(row["calendar"] - row["observed_lead"]) - abs(row["seattle_weather"] - row["observed_lead"])
    gains = [gain(r) for r in greens]
    deletes = [mean(gain(r) for r in greens if r["year"] != omit["year"]) for omit in greens]
    summary = {"station_days": len(temperatures), "nps_training_cells_compared": len(TRAIN) * 6,
               "nps_training_changes": nps_changes, "training": rules, "groups": group_scores,
               "green_paired_calendar_mae_minus_seattle": mean(gains), "green_annual_gain_range": [min(gains),max(gains)],
               "green_delete_one_gain_range": [min(deletes),max(deletes)],
               "green_annual_gain": {str(r["year"]):gain(r) for r in greens}}
    out.mkdir(parents=True, exist_ok=True)
    save_csv(out / "field-hindcasts.csv", rows)
    (out / "scores.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    run(args.inputs, args.output)
