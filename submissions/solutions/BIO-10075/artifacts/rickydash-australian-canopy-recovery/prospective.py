"""Score a registered future drought census against the two frozen Australian canopy models."""
import argparse
from collections import defaultdict
import csv
from decimal import Decimal as D
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MARGIN = D("2")


def percentage(value):
    n = D(value)
    if not n.is_finite() or not 0 <= n <= 100:
        raise ValueError("Percentages must be finite values in [0, 100]")
    return n


def bounded(value):
    return max(D(0), min(D(100), value))


def score(path):
    models = json.loads((ROOT / "results/scores.json").read_text(), parse_float=D)["full_sample_coefficients"]
    with (ROOT / "input/field-table.csv").open(newline="", encoding="utf-8") as f:
        known = {r["site"].strip().casefold() for r in csv.DictReader(f)}
    intervals = defaultdict(list)
    keys = set()
    missing = 0
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        needed = {"site", "species", "initial", "plc", "later"}
        if not needed.issubset(reader.fieldnames or []):
            raise ValueError("Expected site,species,initial,plc,later")
        for r in reader:
            site, species = r["site"].strip().casefold(), r["species"].strip().casefold()
            if not site or not species or (site, species) in keys or site in known:
                raise ValueError("Require unique species/site records from new sites")
            keys.add((site, species))
            initial, plc = percentage(r["initial"]), percentage(r["plc"])
            b, h = models["canopy"], models["canopy_plc"]
            crown = bounded(b[0] + b[1] * initial)
            both = bounded(h[0] + h[1] * initial + h[2] * plc)
            if r["later"].strip():
                later = percentage(r["later"])
                gain = abs(crown - later) - abs(both - later)
                intervals[site].append((gain, gain))
            else:
                span = abs(crown - both)
                intervals[site].append((-span, span))
                missing += 1
    if len(intervals) < 10:
        raise ValueError("The field rule requires at least ten independently enrolled new sites")
    bounds = [sum(sum(row[i] for row in site) / len(site) for site in intervals.values()) / len(intervals)
              for i in range(2)]
    decision = "unresolved"
    if bounds[0] > MARGIN:
        decision = "falsified"
    elif bounds[1] <= MARGIN:
        decision = "supported_in_this_census"
    return {"sites": len(intervals), "registered_rows": len(keys), "missing_outcomes": missing,
            "canopy_minus_augmented_mae_interval_pp": list(map(float, bounds)),
            "margin_pp": float(MARGIN), "decision": decision}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registered_csv", type=Path)
    print(json.dumps(score(parser.parse_args().registered_csv), indent=2, allow_nan=False))
