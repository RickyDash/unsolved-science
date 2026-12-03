"""Score two fruit-set forecasts using only zero and one visit for calibration."""
import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from statistics import mean

SOURCE_SHA = "d54646e67a7bdd986f27195954b77abf07631cb0d0863ba7edadcf99e32a1f2e"
EMPTY = {"", "NA"}
METRICS = ("brier_persistence", "brier_repeat", "gain",
           "abs_error_persistence", "abs_error_repeat")


@dataclass(frozen=True)
class Flower:
    stratum: tuple
    plant: str
    visits: int
    composition: str
    fruit: int


def read_flowers(path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    if sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("Unexpected public source checksum")
    rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
    flowers = []
    reasons = Counter()
    identities = set()
    for row in rows:
        n = int(row["sumvisits"])
        visits = [row[f"Visitor{i}"] for i in range(1, 16)]
        if n > 2:
            reasons["three_or_more"] += 1
            continue
        if visits[:n] != ["H"] * n or any(v not in EMPTY for v in visits[n:]):
            reasons["other_species_or_sequence"] += 1
            continue
        stratum = (row["Species"], row["Block"], row["Year"])
        plant = row["RP"]
        identity = (*stratum, plant, row["Date"], row["Tag"])
        if any(field in EMPTY for field in identity):
            reasons["missing_identity"] += 1
            continue
        if identity in identities or row["FS"] not in {"0", "1"}:
            raise ValueError(f"Duplicate flower or incomplete outcome at {identity}")
        identities.add(identity)
        flowers.append(Flower(stratum, plant, n, row["SPEC.COM"], int(row["FS"])))
    return flowers, {"source_rows": len(rows), "sequence_and_identity_eligible": len(flowers),
                     **dict(sorted(reasons.items()))}


def groups(flowers, rule):
    selected = defaultdict(list)
    for flower in flowers:
        if flower.visits == 0:
            allowed = {"UP", "NA"} if rule == "include_unlabelled_zero" else {"UP"}
            if flower.composition not in allowed:
                continue
        elif rule != "sequence_only" and flower.composition != "HB":
            continue
        selected[flower.stratum].append(flower)
    return selected


def rates(counts, successes, smooth):
    if smooth:
        return [F(s + F(1, 2), n + 1) for s, n in zip(successes[:2], counts[:2])]
    return [F(s, n) for s, n in zip(successes[:2], counts[:2])]


def score_flowers(flowers, smooth):
    counts = [0, 0, 0]
    successes = [0, 0, 0]
    for flower in flowers:
        counts[flower.visits] += 1
        successes[flower.visits] += flower.fruit
    if min(counts) == 0:
        return None
    p0, p1 = rates(counts, successes, smooth)
    q = max(F(0), (p1 - p0) / (1 - p0)) if p0 < 1 else F(0)
    repeat = p1 + (1 - p1) * q
    observed = F(successes[2], counts[2])

    def brier(pred):
        return observed * (1 - pred)**2 + (1 - observed) * pred**2

    first, second = brier(p1), brier(repeat)
    return {"n0": counts[0], "n1": counts[1], "n2": counts[2],
            "set0": successes[0], "set1": successes[1], "set2": successes[2],
            "p0": p0, "p1": p1, "observed_p2": observed, "rescue_fraction": q,
            "predicted_repeat": repeat, "bias_persistence": p1 - observed,
            "bias_repeat": repeat - observed, "brier_persistence": first,
            "brier_repeat": second, "gain": first - second,
            "abs_error_persistence": abs(p1 - observed), "abs_error_repeat": abs(repeat - observed)}


def aggregate(table):
    by_cultivar = defaultdict(list)
    for (cultivar, _, _), record in table.items():
        by_cultivar[cultivar].append(record)
    cultivars = {}
    for cultivar, records in sorted(by_cultivar.items()):
        cultivars[cultivar] = {k: mean(row[k] for row in records) for k in METRICS}
        cultivars[cultivar].update(strata=len(records), n2=sum(row["n2"] for row in records))
    balanced = {k: mean(v[k] for v in cultivars.values()) for k in METRICS}
    n2 = sum(row["n2"] for row in table.values())
    flower_weighted = {k: sum(row[k] * row["n2"] for row in table.values()) / n2 for k in METRICS}
    counts = {k: sum(row[k] for row in table.values()) for k in ("n0", "n1", "n2", "set0", "set1", "set2")}
    return {"strata": len(table), "cultivars": cultivars, "balanced": balanced,
            "flower_weighted": flower_weighted, **counts}


def stratum_id(key):
    return " / ".join(key)


def decimal(value):
    if isinstance(value, F):
        return float(value)
    raise TypeError(type(value))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, default=decimal, allow_nan=False) + "\n")


def analyze(source, out):
    flowers, audit = read_flowers(source)
    out.mkdir(parents=True, exist_ok=True)
    panels = {}
    for name in ("primary", "jeffreys", "sequence_only", "include_unlabelled_zero"):
        selected = groups(flowers, name)
        table = {}
        excluded = {}
        for key, items in sorted(selected.items()):
            score = score_flowers(items, name == "jeffreys")
            if score is None:
                excluded[stratum_id(key)] = [sum(f.visits == k for f in items) for k in range(3)]
            else:
                table[key] = score
        panels[name] = {**aggregate(table), "excluded_group_counts": excluded,
                        "block_years": {stratum_id(k): r for k, r in table.items()}}
        if name == "primary":
            primary = {k: selected[k] for k in table}

    plants = sorted({(key[0], key[1], f.plant) for key, items in primary.items() for f in items})
    deletions = []
    for cultivar, block, plant in plants:
        table = {}
        lost = []
        for key, items in primary.items():
            keep = [f for f in items if not (key[:2] == (cultivar, block) and f.plant == plant)]
            score = score_flowers(keep, False)
            if score is None:
                lost.append(stratum_id(key))
            else:
                table[key] = score
        gain = None if lost else aggregate(table)["balanced"]["gain"]
        deletions.append({"cultivar": cultivar, "block": block, "plant": plant,
                          "lost_block_years": lost, "gain": gain})
    supported = [r["gain"] for r in deletions if r["gain"] is not None]
    jackknife = {"plant_labels": len(plants), "supported": len(supported),
                 "lost_support": len(plants) - len(supported),
                 "min_gain": min(supported), "max_gain": max(supported)}
    primary_scores = {key: score_flowers(items, False) for key, items in primary.items()}
    cultivars = {key[0] for key in primary}
    omit_year = {}
    for omitted in primary_scores:
        kept = {key: row for key, row in primary_scores.items() if key != omitted}
        complete = {key[0] for key in kept} == cultivars
        omit_year[stratum_id(omitted)] = aggregate(kept)["balanced"]["gain"] if complete else None
    write_json(out / "scores.json", {"audit": audit, "panels": panels, "plant_deletion": jackknife,
                                     "exploratory_omit_block_year_gain": omit_year})
    write_json(out / "plant-deletions.json", deletions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    analyze(args.source, args.out)
