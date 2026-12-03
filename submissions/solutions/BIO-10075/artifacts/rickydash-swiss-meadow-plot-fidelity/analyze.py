"""Re-detection of locally recorded plants after two randomized hay-transfer treatments."""

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import isfinite, lcm
from pathlib import Path
from statistics import mean

from openpyxl import load_workbook

SOURCE = "5d7e7fc014a57686694d96f0a2b81bf689f09c7353e23238edce182faa80f412"
HAY_H = "Hay Transfer Harrow"
HAY_P = "Hay Transfer Plough"
CONTROL = "Control"
ARMS = (HAY_H, HAY_P, CONTROL)
META = ("Meadow ID", "Plot", "Site", "Treatment", "Coordinate x", "Coordinate y", "Year", "Date")
# Panel name, follow-up year, minimum positive baseline cover, genus pooling, label linkage, shared taxa
PANELS = (
    ("four_year", 2023, 0, False, False, False),
    ("two_year", 2021, 0, False, False, False),
    ("baseline_at_least_one_percent", 2023, 1, False, False, False),
    ("genus", 2023, 0, True, False, False),
    ("numeric_plot_labels", 2023, 0, False, True, False),
    ("shared_baseline_taxa", 2023, 0, False, False, True),
)
FATES = ("origin_only", "neighbor_only", "both", "neither")


def read_book(path):
    if sha256(path.read_bytes()).hexdigest() != SOURCE:
        raise ValueError("Workbook differs from the pinned Mendeley v1 file")
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = iter(book["Sheet1"].values)
        header = next(rows)
        taxa = header[len(META):]
        if header[:len(META)] != META or len(taxa) != len(set(taxa)) or not all(taxa):
            raise ValueError("Unexpected survey columns")
        meadows = defaultdict(lambda: defaultdict(dict))
        identity = {}
        for row in rows:
            meadow, plot, site, arm, x, y, year, day = row[:len(META)]
            if arm not in ARMS:
                continue
            if plot not in (1, 2) or year not in (2018, 2021, 2023) or not day:
                raise ValueError(f"Invalid survey record in {meadow}")
            if not all(isinstance(v, (int, float)) and isfinite(v) and 0 <= v <= 100
                       for v in row[len(META):]):
                raise ValueError(f"Invalid or missing plant cover in {meadow}")
            if not all(isinstance(v, (int, float)) and isfinite(v) for v in (x, y)):
                raise ValueError(f"Invalid spatial position in {meadow}")
            if identity.setdefault((site, arm), meadow) != meadow:
                raise ValueError("Multiple meadows have the same site and treatment")
            by_plot = meadows[site, arm][year]
            if plot in by_plot:
                raise ValueError(f"Duplicate survey in {meadow}")
            by_plot[plot] = ((x, y), dict(zip(taxa, row[len(META):], strict=True)))
    finally:
        book.close()
    sites = sorted({site for site, _ in meadows})
    switches = []
    for key in product(sites, ARMS):
        if key not in meadows or set(meadows[key]) != {2018, 2021, 2023}:
            raise ValueError(f"Incomplete meadow chronology at {key}")
        baseline = meadows[key][2018]
        for year, surveys in meadows[key].items():
            if set(surveys) != {1, 2}:
                raise ValueError(f"Incomplete pair of plots at {key} in {year}")
            positions = {record[0] for record in surveys.values()}
            if len(positions) != 2 or positions != {record[0] for record in baseline.values()}:
                raise ValueError(f"Positions do not match at {key} in {year}")
            if any(baseline[q][0] != surveys[q][0] for q in surveys):
                switches.append({"meadow":identity[key], "year":year})
    return sites, meadows, identity, len(taxa), switches


def positive(record, genus):
    values = {}
    for taxon, cover in record.items():
        if cover > 0:
            name = taxon.split()[0] if genus else taxon
            values[name] = max(values.get(name, 0), cover)
    return values


def observed_fates(surveys, year, cutoff, genus, by_label):
    start = surveys[2018]
    target = surveys[year]
    target_label = {coord: q for q, (coord, _) in target.items()}
    ends = {q: positive(row[1], genus) for q, row in target.items()}
    initial = {q: positive(row[1], genus) for q, row in start.items()}
    records = {}
    for q in (1, 2):
        other = 3 - q
        coord = start[q][0]
        final_q = q if by_label else target_label[coord]
        for taxon in sorted(initial[q].keys() - initial[other].keys()):
            cover = initial[q][taxon]
            if cover < cutoff:
                continue
            own, neighbor = taxon in ends[final_q], taxon in ends[3 - final_q]
            fate = {(True, False):"origin_only", (False, True):"neighbor_only",
                    (True, True):"both", (False, False):"neither"}[own, neighbor]
            records[taxon] = {"taxon":taxon, "origin_x":coord[0], "origin_y":coord[1],
                              "baseline_cover":cover, "origin_present":int(own),
                              "neighbor_present":int(neighbor), "fate":fate}
    return records


def score_fates(records):
    counts = Counter(r["fate"] for r in records.values())
    n = len(records)
    diff = None if not n else Fraction(100 * (counts["origin_only"] - counts["neighbor_only"]), n)
    return n, diff, {f:counts[f] for f in FATES}


def randomization(differences):
    scale = lcm(*(x.denominator for x in differences))
    values = [x.numerator * (scale // x.denominator) for x in differences]
    observed = abs(sum(values))
    extreme = sum(abs(sum(k * v for k, v in zip(signs, values, strict=True))) >= observed
                  for signs in product((-1, 1), repeat=len(values)))
    return extreme, 2**len(values)


def save_csv(path, rows):
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(workbook, output):
    sites, meadows, identity, nlabels, switches = read_book(workbook)
    all_fates, meadow_rows, site_rows = [], [], []
    results = {"source_taxon_labels":nlabels, "selected_sites":len(sites),
               "meadows":len(identity), "plot_label_reversals":switches, "panels":{}}
    for name, yr, cutoff, genus, by_label, shared in PANELS:
        arms = (HAY_H, HAY_P) if shared else ARMS
        paired = []
        arm_values = defaultdict(list)
        totals = {arm:Counter() for arm in arms}
        omitted = []
        for site in sites:
            outcomes = {arm:observed_fates(meadows[site, arm], yr, cutoff, genus, by_label)
                        for arm in arms}
            if shared:
                common = outcomes[HAY_H].keys() & outcomes[HAY_P].keys()
                outcomes = {arm:{k:r for k,r in rows.items() if k in common} for arm,rows in outcomes.items()}
            scores = {}
            for arm, records in outcomes.items():
                key = {"panel":name, "site":site, "meadow":identity[site, arm], "arm":arm}
                all_fates.extend(key | records[taxon] for taxon in sorted(records))
                n, score, cells = score_fates(records)
                meadow_rows.append(key | {"baseline_taxa":n, **cells,
                                           "own_minus_neighbor_pp":None if score is None else float(score)})
                scores[arm] = score
            if any(scores[a] is None for a in (HAY_H, HAY_P)):
                omitted.append(site)
                continue
            diff = scores[HAY_H] - scores[HAY_P]
            paired.append(diff)
            site_rows.append({"panel":name, "site":site, "harrow_minus_plough_pp":float(diff)})
            for arm in arms:
                if scores[arm] is not None:
                    arm_values[arm].append(scores[arm])
                    totals[arm].update(r["fate"] for r in outcomes[arm].values())
        if len(paired) < 2:
            raise ValueError(f"Too few eligible paired sites for {name}")
        extreme, count = randomization(paired)
        leave_one = [(sum(paired) - x) / (len(paired)-1) for x in paired]
        results["panels"][name] = {
            "sites":len(paired), "sites_omitted":omitted,
            "equal_site_arm_score_pp":{arm:float(mean(arm_values[arm])) for arm in arms if arm_values[arm]},
            "taxon_fates":{arm:{f:totals[arm][f] for f in FATES} for arm in arms},
            "harrow_minus_plough_pp":float(mean(paired)),
            "positive_sites":sum(x>0 for x in paired), "negative_sites":sum(x<0 for x in paired),
            "tied_sites":sum(x==0 for x in paired),
            "leave_one_min_pp":float(min(leave_one)), "leave_one_max_pp":float(max(leave_one)),
            "exact_extreme_assignments":extreme, "assignments":count, "two_sided_p":extreme/count}
    output.mkdir(parents=True, exist_ok=True)
    save_csv(output/"taxon_fates.csv", all_fates)
    save_csv(output/"meadows.csv", meadow_rows)
    save_csv(output/"site_differences.csv", site_rows)
    (output/"scores.json").write_text(json.dumps(results, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = analyze(args.workbook, args.output)
    print(json.dumps(result["panels"]["four_year"], indent=2))
