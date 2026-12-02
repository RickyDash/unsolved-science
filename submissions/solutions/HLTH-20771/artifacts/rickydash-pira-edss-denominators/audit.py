"""Reconcile five diagnostic percentages per PIRA definition with the measured EDSS-6 reference."""
import argparse
import hashlib
import json
import re
import subprocess
from decimal import Decimal
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET

URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC12477792/fullTextXML"
SHA256 = "98d6241eab10e0f393164a26de4f951c586464b76e6fab11c4eae45d97685cbd"
METRICS = ("Sensitivity", "Specificity", "NPV", "PPV", "Accuracy")
# Cell order TP, FP, FN, TN. Each entry gives a metric's numerator and denominator.
RATIOS = (
    ((1, 0, 0, 0), (1, 0, 1, 0)),
    ((0, 0, 0, 1), (0, 1, 0, 1)),
    ((0, 0, 0, 1), (0, 0, 1, 1)),
    ((1, 0, 0, 0), (1, 1, 0, 0)),
    ((1, 0, 0, 1), (1, 1, 1, 1)),
)
SCALE = 2000  # Half of 0.1 percentage point equals 1/2000 in probability units.


def words(element):
    return " ".join("".join(element.itertext()).split())


def read_table(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Unexpected version of primary article XML")
    article = ET.parse(path)
    table = next(el for el in article.findall(".//table-wrap") if el.findtext("label") == "Table 1")
    caption = words(table.find("caption"))
    cohort = re.search(r"\(([\d,]+) \[15%\] of ([\d,]+) Patients", caption)
    if not cohort:
        raise ValueError("Reference cohort is missing from Table 1")
    cases, n = (int(x.replace(",", "")) for x in cohort.groups())
    rows = [[words(cell) for cell in row] for row in table.findall(".//tr")]
    assert rows[0] == ["Definition", *METRICS] and len(rows) == 19
    data = {}
    for label, *values in rows[1:]:
        points = [s.split()[0] for s in values]
        if not all(re.fullmatch(r"\d+\.\d", v) for v in points):
            raise ValueError("Published precision differs from one decimal place")
        if label in data:
            raise ValueError("Duplicate PIRA definition")
        data[label] = [int(Decimal(v) * 10) for v in points]
    return cases, n, data


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def inequalities(points):
    """Normals defining A x <= 0, with x the four nonnegative cell frequencies."""
    normals = [tuple(-int(i == j) for j in range(4)) for i in range(4)]
    for q, (num, den) in zip(points, RATIOS):
        lower, upper = 2*q - 1, 2*q + 1
        normals.append(tuple(lower*b - SCALE*a for a, b in zip(num, den)))
        normals.append(tuple(SCALE*a - upper*b for a, b in zip(num, den)))
    return normals


def det3(rows):
    (a, b, c), (d, e, f), (g, h, i) = rows
    return a*(e*i-f*h) - b*(d*i-f*g) + c*(d*h-e*g)


def feasible_prevalence(normals):
    """Exact extrema over the simplex. A vertex has three independent active planes."""
    prevalences = []
    for active in combinations(normals, 3):
        cofactors = [
            (-1)**i * det3([row[:i] + row[i+1:] for row in active])
            for i in range(4)
        ]
        total = sum(cofactors)
        if total == 0:
            continue
        if total < 0:
            cofactors = [-v for v in cofactors]
            total = -total
        if all(dot(row, cofactors) <= 0 for row in normals):
            assert all(dot(den, cofactors) > 0 for _, den in RATIOS)
            prevalences.append(Fraction(cofactors[0] + cofactors[2], total))
    return (min(prevalences), max(prevalences)) if prevalences else None


def count_candidates(point, size):
    lo, hi = 2*point - 1, 2*point + 1
    return range((lo*size + SCALE-1)//SCALE, hi*size//SCALE + 1)


def fixed_cohort(points, normals, cases, n):
    implied = {key: [] for key in METRICS[2:]}
    compatible = 0
    for tp in count_candidates(points[0], cases):
        for tn in count_candidates(points[1], n-cases):
            cells = (tp, n-cases-tn, cases-tp, tn)
            if all(dot(row, cells) <= 0 for row in normals):
                compatible += 1
            for name, (num, den) in zip(METRICS[2:], RATIOS[2:]):
                implied[name].append(Fraction(dot(num, cells), dot(den, cells)))
    return compatible, {k: [float(min(v)), float(max(v))] for k, v in implied.items()}


def intersection(intervals):
    intervals = list(intervals)
    if any(v is None for v in intervals):
        return None
    lower = max(v[0] for v in intervals)
    upper = min(v[1] for v in intervals)
    return (lower, upper) if lower <= upper else None


def display(interval):
    return list(map(float, interval)) if interval else None


def analyze(path):
    cases, n, data = read_table(path)
    rows, ranges, families = {}, {}, {}
    for label, points in data.items():
        normals = inequalities(points)
        interval = feasible_prevalence(normals)
        ranges[label] = interval
        count, implied = fixed_cohort(points, normals, cases, n)
        rows[label] = {
            "printed_percent": dict(zip(METRICS, (q/10 for q in points))),
            "compatible_integer_tables_at_caption_counts": count,
            "all_metric_prevalence_range": display(interval),
            "exact_prevalence_fractions": list(map(str, interval)) if interval else None,
            "implied_by_caption_counts_and_reported_sensitivity_specificity": implied,
        }
        families.setdefault(label.rsplit("-",1)[0], []).append(interval)
    feasible = [iv for iv in ranges.values() if iv]
    return {
        "source_sha256": SHA256,
        "caption": {"eligible": n, "reached_edss_6": cases, "prevalence": cases/n},
        "definitions": len(rows),
        "definitions_compatible_at_caption_counts": sum(
            r["compatible_integer_tables_at_caption_counts"] > 0 for r in rows.values()
        ),
        "definitions_internally_feasible_at_some_prevalence": len(feasible),
        "envelope_of_feasible_prevalences": display((min(x[0] for x in feasible),
                                                    max(x[1] for x in feasible))),
        "common_prevalence_for_all_rows": display(intersection(ranges.values())),
        "common_prevalence_by_baseline_and_confirmation": {
            k: display(intersection(v)) for k,v in families.items()
        },
        "rows": rows,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("xml", type=Path)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.fetch:
        subprocess.run(["curl", "-fLsS", "--retry", "2", "--max-time", "90",
                        URL, "-o", str(args.xml)], check=True)
    args.out.write_text(json.dumps(analyze(args.xml), indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
