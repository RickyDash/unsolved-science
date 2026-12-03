"""Score both-species harvest absences in experimentally matched Los Tuxtlas seed lots."""

import argparse
from collections import Counter
import csv
from fractions import Fraction
import gzip
import io
from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path

SOURCES = {
    "InterFerDryMass.csv": "181004149647f5dbfa2a59e4ffd6f88b27ffb4bc13b402b635305f7a2170df1e",
    "InterFerWetMass.csv": "86c7f65afc81806d61a435d9e8f1fad059e3080cb9831b91a110032c8d774b56",
}
SPECIES = ("Sapindus saponaria", "Cymbopetalum baillonii")
PARENTS = {"6.3": "6", "8.2": "8", "10": "10", "15.3": "15", "15.4": "15", "24.2": "24"}
PHYSICAL = ("6.3", "8.2", "15.3", "15.4", "24.2")
TREATMENTS = tuple(product(("Covered", "Exposed"), ("Protected", "Unprotected")))
COMPROMISED = {"83", "84", "87", "88", "167"}


def ledger(path):
    data = path.read_bytes() if path.is_file() else gzip.decompress(path.with_suffix(".csv.gz").read_bytes())
    if sha256(data).hexdigest() != SOURCES[path.name]:
        raise ValueError(f"Source version mismatch in {path.name}")
    records = {}
    with io.StringIO(data.decode("utf-8-sig"), newline="") as file:
        for row in csv.DictReader(file):
            species, tag = row["Species"], row["ID"]
            key = (species, tag)
            if species not in SPECIES or not tag or key in records:
                raise ValueError(f"Invalid specimen identity {key}")
            plot, above, below = row["Plot"], row["Aboveground"], row["Belowground"]
            if plot == "Invernadero":
                if (above, below) != ("Invernadero", "Invernadero"):
                    raise ValueError("Shade-house treatment mismatch")
            else:
                if plot not in (*PHYSICAL, "10.2", "10.3") or (above, below) not in TREATMENTS:
                    raise ValueError(f"Unrecognized field allocation {(plot, above, below)}")
            records[key] = (plot, above, below)
    return records


def field_counts(records, omit_tags=()):
    counts = Counter()
    for (species, tag), (plot, above, below) in records.items():
        if plot == "Invernadero" or tag in omit_tags:
            continue
        block = "10" if plot in ("10.2", "10.3") else plot
        counts[(block, (above, below), species)] += 1
    if any(count > 10 for count in counts.values()):
        raise ValueError("More recovered specimens than seeds planted in a lot")
    return counts


def joint_score(counts, blocks, assignment, treatments):
    empty_pairs = 0
    absent_seed_pairs = 0
    for left, right in zip(blocks, assignment, strict=True):
        for treatment in treatments:
            a = counts[left, treatment, SPECIES[0]]
            b = counts[right, treatment, SPECIES[1]]
            empty_pairs += int(a == 0 and b == 0)
            absent_seed_pairs += (10 - a) * (10 - b)
    pairs = len(blocks) * len(treatments)
    return Fraction(empty_pairs, pairs), Fraction(absent_seed_pairs, 100 * pairs)


def compare(counts, blocks, treatments=TREATMENTS):
    references = [
        joint_score(counts, blocks, assignment, treatments)
        for assignment in permutations(blocks)
        if all(PARENTS[a] != PARENTS[b] for a, b in zip(blocks, assignment, strict=True))
    ]
    observed = joint_score(counts, blocks, blocks, treatments)
    mean = [sum(values) / len(values) for values in zip(*references, strict=True)]
    reference_empty = [values[0] for values in references]
    n = len(blocks) * len(treatments)
    result = {
        "blocks": len(blocks),
        "parents": len({PARENTS[b] for b in blocks}),
        "paired_lots": n,
        "seeds_by_design": n * 20,
        "same_empty_pairs": int(observed[0] * n),
        "valid_assignments": len(references),
        "reference_min_percent": float(100 * min(reference_empty)),
        "reference_max_percent": float(100 * max(reference_empty)),
        "same_empty_percent": float(100 * observed[0]),
        "reference_empty_percent": float(100 * mean[0]),
        "excess_empty_pp": float(100 * (observed[0] - mean[0])),
        "same_absent_seed_pair_percent": float(100 * observed[1]),
        "reference_absent_seed_pair_percent": float(100 * mean[1]),
        "excess_absent_seed_pair_pp": float(100 * (observed[1] - mean[1])),
    }
    for species in SPECIES:
        lots = [counts[b, treatment, species] for b in blocks for treatment in treatments]
        genus = species.split()[0].lower()
        result[f"{genus}_specimens"] = sum(lots)
        result[f"{genus}_empty_lots"] = lots.count(0)
    return result


def run(source, output):
    dry, wet = [ledger(source / name) for name in SOURCES]
    if dry != wet:
        raise ValueError("The two ledgers disagree on specimen identity or allocation")
    counts = field_counts(dry)
    result = {
        "source_rows_per_ledger": len(dry),
        "field_specimens": sum(counts.values()),
        "primary": compare(counts, PHYSICAL),
        "by_treatment": {
            " ".join(t): compare(counts, PHYSICAL, [t]) for t in TREATMENTS
        },
        "drop_parent": {
            parent: compare(counts, [b for b in PHYSICAL if PARENTS[b] != parent])
            for parent in sorted({PARENTS[b] for b in PHYSICAL})
        },
        "including_pooled_plot_10": compare(counts, tuple(PARENTS)),
        "excluding_compromised_tags": compare(field_counts(dry, COMPROMISED), PHYSICAL),
    }
    output.mkdir(parents=True, exist_ok=True)
    with (output / "lot_counts.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("parent", "block", "in_primary", "aboveground", "belowground",
                         "species", "seeds_by_design", "recorded_specimens"))
        for block, treatment, species in product(PARENTS, TREATMENTS, SPECIES):
            writer.writerow((PARENTS[block], block, int(block in PHYSICAL), *treatment,
                             species, 10, counts[block, treatment, species]))
    (output / "scores.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.input, args.output)["primary"], indent=2))
