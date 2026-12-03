"""Recover repeated, matched fertilized plot pairs from Niu et al.'s public CSV."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from urllib.request import urlopen

URL = "https://ndownloader.figshare.com/files/69387693"
SHA256 = "bd8e4f57374e6b06cb26f39d84d87b216288ee63e8faf41d477378de59216601"


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def matched(cells, site, block, horizon):
    groups = [cells.get((site, block, arm, visit), [])
              for arm in ("NPK", "NPK+Fence") for visit in (0, 1, horizon)]
    if any(len(g) == 0 for g in groups):
        return None, "missing treatment or visit"
    if any(len(g) != 1 for g in groups):
        return None, "multiple candidate plots in one treatment/visit"
    rows = [g[0] for g in groups]
    plots = [r["plot"] for r in rows]
    if len(set(plots[:3])) != 1 or len(set(plots[3:])) != 1 or plots[0] == plots[3]:
        return None, "inconsistent physical plot identifiers"
    years = [int(r["year"]) for r in rows]
    if years[:3] != years[3:] or years[:3] != [years[0], years[0] + 1, years[0] + horizon]:
        return None, "calendar mismatch"
    rich = [number(r["rich"]) for r in rows]
    if any(x is None or x < 0 or not x.is_integer() for x in rich):
        return None, "incomplete or invalid richness"
    par = [number(rows[i]["proportion_par"]) for i in (0, 1, 3, 4)]
    if any(x is None or not 0 <= x <= 1 for x in par):
        return None, "incomplete or out-of-range early light"
    out = {"horizon": horizon, "site": site, "block": block, "open_plot": plots[0],
           "fenced_plot": plots[3], "baseline_year": years[0], "target_year": years[2]}
    for arm, start in (("open", 0), ("fenced", 3)):
        for j, visit in enumerate(("0", "1", "target")):
            out[f"{arm}_rich_{visit}"] = int(rich[start + j])
        for j in (0, 1):
            out[f"{arm}_par_{j}"] = rows[start + j]["proportion_par"]
    return out, "included"


def extract(raw, output):
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Source bytes differ from Figshare v1.")
    records = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    cells = defaultdict(list)
    for row in records:
        if row["trt"] in ("NPK", "NPK+Fence"):
            cells[row["site_code"], row["block"], row["trt"], int(row["year_trt"])].append(row)
    blocks = sorted({key[:2] for key in cells})
    cohort, coverage = [], {}
    for h in (3, 5, 7):
        counts = Counter()
        for site, block in blocks:
            pair, reason = matched(cells, site, block, h)
            counts[reason] += 1
            if pair is not None:
                cohort.append(pair)
        coverage[str(h)] = dict(sorted(counts.items()))
    output.mkdir(parents=True, exist_ok=True)
    with (output / "pairs.csv").open("w", newline="") as stream:
        wr = csv.DictWriter(stream, fieldnames=cohort[0].keys(), lineterminator="\n")
        wr.writeheader()
        wr.writerows(cohort)
    (output / "coverage.json").write_text(json.dumps({"source_records": len(records),
        "archive_site_codes": sorted({r["site_code"] for r in records}), "candidate_blocks": len(blocks),
        "first_applicable_reason_by_horizon": coverage}, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    if args.source:
        raw = args.source.read_bytes()
    else:
        with urlopen(URL, timeout=60) as handle:
            raw = handle.read()
    extract(raw, args.output)
