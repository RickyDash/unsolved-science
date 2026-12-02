"""Bound video–peg overlap from categorical, rounded Figure 6 cell percentages."""
import argparse
import csv
import hashlib
import json
import urllib.request
import xml.etree.ElementTree as ET
from functools import cache
from itertools import product
from pathlib import Path

from scipy.stats import beta, fisher_exact


S3_ROOT = "https://pmc-oa-opendata.s3.amazonaws.com/PMC10723247.1/"
FILES = {
    "ACN3-10-2394-g006.jpg": "c87d7098a9f5a93c5408542d8b8ea349737caf8c4fcd21c0d632f231b1df802c",
    "PMC10723247.1.xml": "e0ea7ecbd2c03a0f571091d5c7bda73c19d8fa2b6d85c6de27cea0795d06d92d",
    "PMC10723247.1.pdf": "bdc623b265377fe42890cb4ed048f5e849bff7d44129836c8136c1d5d1ba8e6d",
}
COUNT = 37
COLUMNS = ("video_only", "peg_only", "both", "neither")


def verify_sources(directory, fetch):
    if fetch:
        directory.mkdir(parents=True, exist_ok=True)
    for name, checksum in FILES.items():
        path = directory / name
        if path.exists():
            data = path.read_bytes()
        elif fetch:
            request = urllib.request.Request(S3_ROOT + name, headers={"User-Agent": "buttoning-agreement/1.0"})
            with urllib.request.urlopen(request, timeout=40) as response:
                data = response.read()
        else:
            raise FileNotFoundError(f"Supply {path} or use --fetch")
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError(f"Unexpected source digest for {name}")
        if not path.exists():
            path.write_bytes(data)
    root = ET.parse(directory / "PMC10723247.1.xml")
    figure = root.find('.//fig[@id="acn351928-fig-0006"]/graphic')
    assert figure is not None
    assert figure.get("{http://www.w3.org/1999/xlink}href") == "ACN3-10-2394-g006.jpg"


def tables(labels, totals, tolerance):
    """Return all integer compositions consistent with each independently rounded cell."""
    candidates = []
    for n in totals:
        choices = [[k for k in range(n + 1) if abs(100 * k - n * label) <= n * tolerance]
                   for label in labels]
        candidates.extend(cells for cells in product(*choices) if sum(cells) == n)
    return candidates


def extent(values):
    return [round(min(values), 8), round(max(values), 8)]


def reference_overlap(table):
    video_only, _, both, _ = table
    return both / (both + video_only)


@cache
def binomial_95(successes, trials):
    lower = 0.0 if successes == 0 else beta.ppf(0.025, successes, trials - successes + 1)
    upper = 1.0 if successes == trials else beta.ppf(0.975, successes + 1, trials - successes)
    return float(lower), float(upper)


def primary_stats(feasible):
    overlap, enrichment, sensitivity, p_values, interval_points = [], [], [], [], []
    for video_only, peg_only, both, neither in feasible:
        rate = both / (both + video_only)
        overlap.append(rate)
        enrichment.append(rate - peg_only / (peg_only + neither))
        sensitivity.append(both / (both + peg_only))
        p_values.append(float(fisher_exact([[both, video_only], [peg_only, neither]],
                                           alternative="greater").pvalue))
        interval_points.extend(binomial_95(both, both + video_only))
    return {
        "table_count": len(feasible),
        "both_people": extent([t[2] for t in feasible]),
        "video_positive_people": extent([t[0] + t[2] for t in feasible]),
        "peg_positive_people": extent([t[1] + t[2] for t in feasible]),
        "overlap_fraction": extent(overlap), "exact_95_union": extent(interval_points),
        "peg_risk_difference": extent(enrichment), "video_among_peg_positive": extent(sensitivity),
        "positive_association_fisher_p": extent(p_values),
    }


def overlap_stats(feasible):
    if not feasible:
        return {"table_count": 0, "overlap_fraction": None, "possible_n": []}
    return {
        "table_count": len(feasible),
        "overlap_fraction": extent([reference_overlap(t) for t in feasible]),
        "possible_n": sorted({sum(t) for t in feasible}),
    }


def solve():
    with Path(__file__).with_name("labels.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    bars = []
    hand_margins = {"dominant": [], "nondominant": []}
    for row in rows:
        labels = tuple(int(row[key]) for key in COLUMNS)
        assert sum(labels) == 100
        fixed = tables(labels, [COUNT], 2.5)
        if not fixed:
            raise ValueError(f"No primary table for {row['hand']} {row['metric']}")
        variable_n = tables(labels, range(1, COUNT + 1), 2.5)
        hand_margins[row["hand"]].append({(sum(t), t[1] + t[2]) for t in variable_n})
        clinical = 6 if row["hand"] == "dominant" else 4
        # To maximize overlap, move 2.5 points from video-only to both.
        # To minimize, reverse that transfer. The other two cells stay at their labels.
        video_only, _, both, _ = labels
        continuous = [(both - 2.5) / (both + video_only), (both + 2.5) / (both + video_only)]
        bars.append({
            "hand": row["hand"], "metric": row["metric"], "labels_percent": list(labels),
            "n37": primary_stats(fixed),
            "n37_reported_peg_count": overlap_stats([t for t in fixed if t[1] + t[2] == clinical]),
            "any_n_up_to_37": overlap_stats(variable_n),
            "any_n_wider_5pp": overlap_stats(tables(labels, range(1, COUNT + 1), 5)),
            "continuous_2_5pp_overlap": extent(continuous),
        })
    common = {hand: sorted(set.intersection(*sets)) for hand, sets in hand_margins.items()}
    both_counts = sorted({n for n, k in common["dominant"] if k == 6}
                         & {n for n, k in common["nondominant"] if k == 4})
    return {"completers": COUNT, "rounding_half_width_pp": 2.5, "categorical_bars": bars,
            "common_n_and_peg_positives_by_hand": common,
            "common_n_with_6_dominant_and_4_nondominant": both_counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    verify_sources(args.directory, args.fetch)
    args.out.write_text(json.dumps(solve(), indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
