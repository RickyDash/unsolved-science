"""Compare equal-transect and equal-encounter richness in paired UK allotments and parks."""
import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from fractions import Fraction
from math import comb
from pathlib import Path
from statistics import mean, median

from openpyxl import load_workbook


SITE_HASH = "f3d317ac005fe05c9f56b8921c140cef1b2f3073ce58da1ac0a76ed926a0c14c"
VISIT_HASH = "aa64747543b9a95a98cea6502c56b0aaba039ae850898aa3cb1935b96f3132d0"
CITIES = ("Bristol", "Edinburgh", "Leeds", "Reading")
USES = ("Allotment", "Park")
SEED = 20056
REPEATS = 10000


def workbook(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected input digest for {path.name}")
    return load_workbook(path, data_only=True, read_only=True)


def read_data(site_path, visit_path):
    sites = {}
    blocks = defaultdict(dict)
    book = workbook(site_path, SITE_HASH)
    rows = book["Data"].values
    header = next(rows)
    for row in rows:
        rec = dict(zip(header, row))
        use = rec["Land use"]
        if use not in USES:
            continue
        site, city, region = rec["Site"], rec["City"], rec["Region"]
        if site in sites or use in blocks[city, region]:
            raise ValueError("Duplicate site or land use in allocation block")
        sites[site] = rec
        blocks[city, region][use] = site
    book.close()
    if set(blocks) != {(c, r) for c in CITIES for r in range(1, 11)}:
        raise ValueError("Expected ten region codes per city")
    if any(set(group) != set(USES) for group in blocks.values()):
        raise ValueError("Incomplete region pair")
    counters = {s: {"visitor": Counter(), "visited_plant": Counter()} for s in sites}
    seen = set()
    book = workbook(visit_path, VISIT_HASH)
    for city in CITIES:
        rows = book[city].values
        if next(rows)[:4] != ("Site", "Plant ID", "Visitor ID", "Specimen code"):
            raise ValueError("Unexpected interaction columns")
        for row in rows:
            site, plant, visitor, specimen = row[:4]
            if site not in sites:
                continue
            if city != sites[site]["City"] or not all((visitor, specimen)) or specimen in seen:
                raise ValueError("Invalid interaction record")
            seen.add(specimen)
            counters[site]["visitor"][visitor.strip()] += 1
            if plant and plant.strip():
                counters[site]["visited_plant"][plant.strip()] += 1
    book.close()
    return sites, blocks, counters


def expected_richness(abundances, m):
    """Expected distinct labels among m uniformly sampled records, without replacement."""
    n = sum(abundances.values())
    if not 0 <= m <= n:
        raise ValueError("Sample size out of range")
    denominator = comb(n, m)
    return sum((1 - Fraction(comb(n - v, m), denominator) for v in abundances.values()), Fraction(0))


def rounded(x):
    return round(float(x), 6)


def direction_counts(values):
    return {"allotment_higher": sum(x > 0 for x in values), "equal": sum(x == 0 for x in values),
            "park_higher": sum(x < 0 for x in values)}


def describe(differences):
    """Equal city weighting; resample region pairs within each of the four fixed cities."""
    by_city = {}
    samples = []
    for city in CITIES:
        v = differences[city]
        if not v:
            raise ValueError(f"No eligible pairs in {city}")
        by_city[city] = {"pairs": len(v), "difference": rounded(mean(v)), **direction_counts(v)}
        samples.append([float(x) for x in v])
    rng = random.Random(SEED)
    bootstrap = []
    for _ in range(REPEATS):
        city_means = [sum(rng.choices(vals, k=len(vals))) / len(vals) for vals in samples]
        bootstrap.append(sum(city_means) / len(city_means))
    bootstrap.sort()
    all_values = [x for city in CITIES for x in differences[city]]
    # Nearest-rank 2.5th and 97.5th percentiles for 10,000 draws.
    return {"equal_city_difference": rounded(mean(mean(differences[c]) for c in CITIES)),
            "region_bootstrap_95pct": [rounded(bootstrap[249]), rounded(bootstrap[9749])],
            "pairs": len(all_values), **direction_counts(all_values), "by_city": by_city}


def analyze(sites, blocks, counters):
    delta = defaultdict(lambda: defaultdict(list))
    effort = defaultdict(list)
    record_counts = Counter()
    for (city, region), sample in sorted(blocks.items()):
        a, p = (sample[k] for k in USES)
        na, np = (counters[s]["visitor"].total() for s in (a, p))
        for use, n in zip(USES, (na, np)):
            record_counts[use] += n
        delta["published_visitor_richness"][city].append(sites[a]["All taxa richness"] - sites[p]["All taxa richness"])
        for taxon in ("visitor", "visited_plant"):
            ca, cp = counters[a][taxon], counters[p][taxon]
            delta[taxon + "_observed"][city].append(len(ca) - len(cp))
            pair_size = min(ca.total(), cp.total())
            effort[taxon].append(pair_size)
            if pair_size >= 2:
                delta[taxon + "_observed_eligible"][city].append(len(ca) - len(cp))
            for label, m in [("pair_minimum", pair_size), ("fixed_5", 5), ("fixed_10", 10)]:
                # With fewer than two encounters, diversity contrasts at equal catch are uninformative.
                if 2 <= m <= pair_size:
                    delta[taxon + "_" + label][city].append(expected_richness(ca, m) - expected_richness(cp, m))
    discrepancies = Counter()
    for site, record in sites.items():
        visitor = counters[site]["visitor"]
        if visitor.total() != record["All taxa abundance (outliers)"]:
            discrepancies["abundance_sites"] += 1
        if len(visitor) != record["All taxa richness"]:
            discrepancies["richness_sites"] += 1
    return {"site_count": len(sites), "pair_count": len(blocks), "network_records": dict(record_counts),
            "pair_minimum_distribution": {k: dict(sorted(Counter(v).items())) for k, v in effort.items()},
            "median_pair_minimum": {k: median(v) for k, v in effort.items()},
            "encounters_missing_plant": sum(s["visitor"].total() - s["visited_plant"].total() for s in counters.values()),
            "network_vs_site_summary": dict(discrepancies),
            "bootstrap_repeats": REPEATS, "bootstrap_seed": SEED,
            "contrasts_allotment_minus_park": {k: describe(v) for k, v in sorted(delta.items())}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sites", type=Path, help="Supplementary Data 1")
    parser.add_argument("visits", type=Path, help="Supplementary Data 5")
    args = parser.parse_args()
    print(json.dumps(analyze(*read_data(args.sites, args.visits)), indent=2, allow_nan=False))
