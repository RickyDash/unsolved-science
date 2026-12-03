"""Score two frozen forecasts on a separately registered future set of field plots."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parent


def identifier(text):
    clean = text.strip()
    if not clean:
        raise ValueError("Blank site, block or plot identifier.")
    return clean


def richness(text):
    value = float(text)
    if not math.isfinite(value) or value < 0 or not value.is_integer():
        raise ValueError("A species census is missing or invalid.")
    return value


def light(text):
    value = float(text)
    if not 0 <= value <= 1:
        raise ValueError("An early light fraction is missing or invalid.")
    return value


def evaluate(roster, measures, frozen, archive_sites):
    try:
        return score(roster, measures, frozen, {s.casefold() for s in archive_sites})
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        return {"outcome": "inconclusive", "reason": str(exc)}


def score(roster, measures, frozen, archive_sites):
    expected = set()
    blocks = {}
    calendar = {}
    for reg in roster:
        site, block = identifier(reg["site"]), identifier(reg["block"])
        a, b = identifier(reg["open_plot"]), identifier(reg["fenced_plot"])
        year = int(reg["baseline_year"])
        if (site, block) in blocks or a == b or site.casefold() in archive_sites:
            raise ValueError("The registration requires new sites and unambiguous plot pairs.")
        if calendar.setdefault(site, year) != year:
            raise ValueError("Baseline years disagree within a registered site.")
        blocks[site, block] = (a, b, year)
        for plot, treatment in ((a, "NPK"), (b, "NPK+Fence")):
            for t in (0, 1, 5):
                expected.add((site, block, plot, treatment, year+t, t))
    counts = Counter(site for site, block in blocks)
    if len(counts) < 8 or min(counts.values()) < 3:
        raise ValueError("At least eight new sites with at least three registered blocks each are required.")
    records = {}
    for r in measures:
        key = (identifier(r["site"]), identifier(r["block"]), identifier(r["plot"]),
               r["trt"], int(r["year"]), int(r["year_trt"]))
        if key not in expected or key in records:
            raise ValueError("Unexpected or repeated field visit.")
        records[key] = (richness(r["rich"]), light(r["proportion_par"]) if key[-1] in (0, 1) else None)
    if set(records) != expected:
        raise ValueError("Registered plots or visits lack complete measurements.")
    errors = defaultdict(lambda: defaultdict(list))
    for (site, block), (a, b, year) in blocks.items():
        diffs, par = {}, {}
        for visit in (0, 1, 5):
            opened = records[site, block, a, "NPK", year+visit, visit]
            fenced = records[site, block, b, "NPK+Fence", year+visit, visit]
            diffs[visit] = fenced[0] - opened[0]
            if visit != 5:
                par[visit] = fenced[1] - opened[1]
        x = {"intercept": 1, "rich_gap_0": diffs[0], "rich_gap_1": diffs[1],
             "light_change_pp": 100*(par[1]-par[0])}
        for m in ("richness", "richness_light"):
            estimate = math.fsum(beta*x[key] for key,beta in frozen[m].items())
            errors[site][m].append(abs(diffs[5]-estimate))
    equiv = {m: fmean(fmean(errors[site][m]) for site in sorted(errors)) for m in ("richness", "richness_light")}
    gain = equiv["richness"]-equiv["richness_light"]
    return {"outcome": "supports" if gain >= .25 else "falsifies", "sites": len(counts), "blocks": len(blocks),
            "equal_site_mae": equiv, "gain_species": gain, "criterion_species": .25}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registration", type=Path)
    parser.add_argument("measurements", type=Path)
    args = parser.parse_args()
    def read(path):
        with path.open(newline="") as f:
            return list(csv.DictReader(f))
    coefficients = json.loads((ROOT / "results/scores.json").read_text())["frozen"]
    archive = json.loads((ROOT / "input/coverage.json").read_text())["archive_site_codes"]
    print(json.dumps(evaluate(read(args.registration), read(args.measurements), coefficients, archive), indent=2))
