"""Score future 44.7- and 49.7-year Fairbanks packet censuses with missing-count bounds."""

from argparse import ArgumentParser
from collections import Counter
import csv
import json
from pathlib import Path

MARGIN = 0.25


def read_packets(path, species):
    readings = {}
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        required = {"species", "depth_cm", "block", "count_44_7", "count_49_7"}
        if not required <= set(reader.fieldnames or []):
            raise ValueError("Packet CSV needs columns " + ", ".join(sorted(required)))
        for row in reader:
            key = (row["species"], int(row["depth_cm"]), int(row["block"]))
            if (
                key in readings
                or key[0] not in species
                or key[1] not in (2, 15)
                or key[2] not in range(1, 5)
            ):
                raise ValueError(f"Duplicate or unknown packet position: {key}")
            pair = []
            for column in ("count_44_7", "count_49_7"):
                raw = row[column].strip()
                n = None if raw == "" else int(raw)
                if n is not None and not 0 <= n <= 100:
                    raise ValueError(f"Invalid seed count for {column}: {n}")
                pair.append(n)
            readings[key] = pair
    return readings


def count_interval(values):
    total = sum(x for x in values if x is not None)
    return total / len(values), (total + 100 * values.count(None)) / len(values)


def advantage_bounds(direct, anchored, outcome):
    # As outcome varies, its distances to a point and to the two interval ends
    # are piecewise linear. Their extrema occur at endpoints or distance breakpoints.
    lo, hi = outcome
    candidates = {lo, hi}
    for z in (direct, *anchored, sum(anchored) / 2):
        if lo <= z <= hi:
            candidates.add(z)
    lower = min(abs(direct - y) - max(abs(a - y) for a in anchored) for y in candidates)
    upper = max(abs(direct - y) - max(0, anchored[0] - y, y - anchored[1]) for y in candidates)
    return lower, upper


def score(table, packet_path):
    with table.open(newline="") as f:
        groups = list(csv.DictReader(f))
    species = Counter(g["species"] for g in groups)
    if len(species) != 17 or len(groups) != 21:
        raise ValueError("Expected all 21 calibration rows across the 17 source species")
    readings = read_packets(packet_path, species)
    weighted_low = weighted_high = 0.0
    cells = []
    for g in groups:
        s = g["species"]
        depths = (2, 15) if g["depth_cm"] == "pooled" else (int(g["depth_cm"]),)
        positions = [
            readings.get((s, depth, block), (None, None)) for depth in depths for block in range(1, 5)
        ]
        before, after = zip(*positions, strict=True)
        early = count_interval(before)
        late = count_interval(after)
        r = float(g["R"])
        direct = float(g["B"]) * r**49.7
        anchored = tuple(v * r**5 for v in early)
        low, high = advantage_bounds(direct, anchored, late)
        weight = 1 / (len(species) * species[s])
        weighted_low += weight * low
        weighted_high += weight * high
        cells.append(
            {
                "species": s,
                "depth_cm": g["depth_cm"],
                "missing_44_7": before.count(None),
                "missing_49_7": after.count(None),
                "curve_minus_updated": [low, high],
            }
        )
    decision = (
        "supported" if weighted_low >= MARGIN else "refuted" if weighted_high < MARGIN else "unresolved"
    )
    return {
        "margin": MARGIN,
        "curve_minus_updated_bounds": [weighted_low, weighted_high],
        "decision": decision,
        "groups": cells,
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--packets", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(score(args.table, args.packets), indent=2, allow_nan=False))
