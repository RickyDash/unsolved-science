"""Score the separately registered field trial from its assignment roster and later observations."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from analyze import Flower, score_flowers, aggregate, decimal

CULTIVARS = {"Blue Rose", "Powder Blue", "Snowchaser"}
MARGIN = Fraction(1, 100)
IDENTITY = ("cultivar", "farm", "block", "plant", "flower")


def read_keyed(path, extra):
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not set(IDENTITY + extra) <= set(reader.fieldnames):
            raise ValueError(f"{path.name} lacks required columns")
        for row in reader:
            key = tuple(row[k].strip() for k in IDENTITY)
            if not all(key) or key in result:
                raise ValueError(f"{path.name} contains a missing or duplicate flower identity")
            result[key] = {k:row[k].strip() for k in extra}
    return result


def trial(roster_path, outcomes_path):
    roster = read_keyed(roster_path, ("assigned_visits",))
    observations = read_keyed(outcomes_path, ("observed_visits", "visitor_sequence", "fruit_set"))
    if not roster or set(roster) != set(observations):
        raise ValueError("The registered assignment roster and scored flower IDs differ")
    if {k[0] for k in roster} != CULTIVARS:
        raise ValueError("The registration must include the three named cultivars")
    flowers_by_block = defaultdict(list)
    allocations = defaultdict(Counter)
    farms = defaultdict(set)
    for key,row in roster.items():
        cultivar,farm,block,bush,_ = key
        obs = observations[key]
        target = row["assigned_visits"]
        if target not in {"0","1","2"} or obs["observed_visits"] != target:
            raise ValueError("Incomplete or changed visit assignment")
        n = int(target)
        if obs["visitor_sequence"] != "H"*n or obs["fruit_set"] not in {"0","1"}:
            raise ValueError("Unresolved species, visits or fruit set")
        farms[cultivar].add(farm)
        allocations[key[:-1]][n] += 1
        flowers_by_block[cultivar,farm,block].append(Flower((cultivar,farm,block),bush,n,
                                                           "HB" if n else "UP",int(obs["fruit_set"])))
    if any(len(sites)<2 for sites in farms.values()):
        raise ValueError("Fewer than two distinct farms for a cultivar")
    if any(min(counts[n] for n in range(3)) < 2 for counts in allocations.values()):
        raise ValueError("Fewer than two flowers per target on a registered bush")
    table = {}
    for block,flowers in flowers_by_block.items():
        if len({f.plant for f in flowers}) < 12:
            raise ValueError("Fewer than twelve distinct bushes in a registered block")
        table[block] = score_flowers(flowers, False)
    output = aggregate(table)
    gain = output["balanced"]["gain"]
    return {"status":"meets_prediction" if gain >= MARGIN else "falsified",
            "threshold":MARGIN, "balanced_gain":gain, "registered_flowers":len(roster),
            "cultivars":output["cultivars"], "balanced_scores":output["balanced"],
            "blocks":{" / ".join(key):v for key,v in sorted(table.items())}}


def score(roster_path, outcomes_path):
    try:
        return trial(roster_path, outcomes_path)
    except ValueError as exc:
        return {"status":"inconclusive","reason":str(exc)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registered_roster", type=Path)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    print(json.dumps(score(args.registered_roster, args.observations), default=decimal, indent=2))
