"""Apply fixed digit-triplet screening boundaries to paired Oldenburg audiograms."""

import argparse
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
import io
import json
import math
from pathlib import Path
from statistics import NormalDist, median
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
FREQUENCIES = (500, 1000, 2000, 4000)
GROUPS = ("neither", "one", "both")
STRATA = ("25_to_40", "40_to_55", "over_55")
REPLICATES = 20_000
SEED = 10054


def archive_tables(path):
    source = json.loads((HERE / "sources.json").read_text())
    if path is None:
        request = Request(source["archive_url"], headers={"User-Agent": "OHHR-reanalysis/1.0"})
        with urlopen(request, timeout=90) as stream:
            data = stream.read()
    else:
        data = path.read_bytes()
    if sha256(data).hexdigest() != source["archive_sha256"]:
        raise ValueError("Source archive checksum mismatch")
    tables = {}
    with ZipFile(io.BytesIO(data)) as archive:
        for name, digest in source["members_sha256"].items():
            blob = archive.read(name)
            if sha256(blob).hexdigest() != digest:
                raise ValueError(f"Archive member checksum mismatch for {name}")
            tables[Path(name).stem] = json.loads(blob.decode("utf-8-sig"))
    return tables


def unique_index(records, key):
    index = {row[key]: row for row in records}
    if len(index) != len(records):
        raise ValueError(f"Multiple records for {key}")
    return index


def pair_measurements(tables):
    audiograms = unique_index(tables["audiogram"], "clientid")
    sessions = unique_index(tables["digit_triplets_test"], "clientid")
    unique_index(tables["audiogram"], "audiogramid")
    eligible_lines = [
        line for line in tables["audiogram_line"]
        if line["transducertype"] == "ac" and line["type"] == "htl"
        and line["signaltype"] == "sine" and line["reference"] == "dB HL"
        and line["side"] in ("left", "right")
    ]
    lines = unique_index(eligible_lines, "audiogramlineid")
    ear_values = defaultdict(dict)
    for point in tables["audiogram_point"]:
        line = lines.get(point["audiogramlineid"])
        frequency = point["frequency"]
        if line is None or frequency not in FREQUENCIES or point["status"] != "Normal":
            continue
        value = point.get("level")
        if value is None or not math.isfinite(value):
            continue
        ear = ear_values[line["audiogramid"], line["side"]]
        if frequency in ear:
            raise ValueError("Ambiguous pure-tone threshold within an ear")
        ear[frequency] = value

    rows = []
    flow = Counter()
    flow["audiogram_listeners"] = len(audiograms)
    flow["screen_listeners"] = len(sessions)
    flow["audiogram_only"] = len(audiograms.keys() - sessions.keys())
    for listener, screen in sorted(sessions.items()):
        if listener not in audiograms:
            flow["screen_only"] += 1
            continue
        if (screen["transducertype"], screen["side"]) != ("ff", "binaural"):
            flow["other_presentation"] += 1
            continue
        srt = screen.get("SRT")
        if srt is None or not math.isfinite(srt):
            flow["missing_srt"] += 1
            continue
        audiogram = audiograms[listener]
        ears = [ear_values[audiogram["audiogramid"], side] for side in ("left", "right")]
        if any(len(ear) != len(FREQUENCIES) for ear in ears):
            flow["incomplete_bilateral_reference"] += 1
            continue
        better, worse = sorted(sum(ear.values()) / len(FREQUENCIES) for ear in ears)
        gap = abs((date.fromisoformat(audiogram["date"]) - date.fromisoformat(screen["date"])).days)
        rows.append((better, worse, srt, screen["noiselevel"], gap))
    flow["complete"] = len(rows)
    return rows, dict(flow)


def interval(success, total):
    if total == 0:
        return None
    p = success / total
    z = NormalDist().inv_cdf(0.975)
    scale = 1 + z**2 / total
    center = (p + z**2 / (2 * total)) / scale
    radius = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / scale
    return [max(0.0, center - radius), min(1.0, center + radius)]


def rate(success, total):
    return {"count": success, "total": total, "rate": success / total if total else None,
            "interval95": interval(success, total)}


def contrast(both, one):
    if not both["total"] or not one["total"]:
        return None
    a, b = both["rate"], one["rate"]
    al, ah = both["interval95"]
    bl, bh = one["interval95"]
    gap = a - b
    return {"difference": gap, "interval95": [gap - math.hypot(a - al, bh - b),
                                              gap + math.hypot(ah - a, b - bl)]}


def classify(rows, threshold=25, cutoff=-7.1, strict=False):
    counts = {g: [0, 0] for g in GROUPS}
    ties = 0
    for better, worse, srt, _, _ in rows:
        group = GROUPS[int(worse > threshold) + int(better > threshold)]
        positive = srt > cutoff if strict else srt >= cutoff
        counts[group][0] += int(positive)
        counts[group][1] += 1
        ties += int(srt == cutoff)
    (fp, neg), (u, nu), (b, nb) = (counts[g] for g in GROUPS)
    one, both = rate(u, nu), rate(b, nb)
    return {"n": len(rows), "score_ties": ties, "specificity_neither": rate(neg - fp, neg),
            "sensitivity_one": one, "sensitivity_both": both,
            "sensitivity_either": rate(u + b, nu + nb),
            "specificity_better_ear_definition": rate(neg - fp + nu - u, neg + nu),
            "both_minus_one": contrast(both, one)}


def severity_comparison(rows):
    buckets = {label: [] for label in STRATA}
    for row in rows:
        worse = row[1]
        if worse > 25:
            stratum = STRATA[int(worse > 40) + int(worse > 55)]
            buckets[stratum].append(row)
    cells = {}
    for label, bucket in buckets.items():
        result = classify(bucket)
        cells[label] = {g: result["sensitivity_" + g] for g in ("one", "both")}
    overlap = [s for s in STRATA if all(cells[s][g]["total"] for g in ("one", "both"))]
    retained = {g: sum(cells[s][g]["total"] for s in overlap) for g in ("one", "both")}
    if not overlap:
        return {"cells": cells, "common_strata": [], "retained": retained}
    weights = {s: cells[s]["one"]["total"] / retained["one"] for s in overlap}
    rng = np.random.default_rng(SEED)
    rates = {"both": 0.0, "one": 0.0}
    draws = {g: np.zeros(REPLICATES) for g in ("both", "one")}
    for label in overlap:
        for group in ("both", "one"):
            cell = cells[label][group]
            n, p = cell["total"], cell["rate"]
            rates[group] += weights[label] * p
            draws[group] += weights[label] * rng.binomial(n, p, REPLICATES) / n
    gap_draws = draws["both"] - draws["one"]
    return {"cells": cells, "common_strata": overlap, "retained": retained,
            "one_ear_weights": weights, "standardized_sensitivity": rates,
            "both_minus_one": rates["both"] - rates["one"],
            "conditional_bootstrap95": np.quantile(gap_draws, [0.025, 0.975]).tolist(),
            "replicates": REPLICATES, "seed": SEED}


def analyze(tables):
    rows, flow = pair_measurements(tables)
    primary = [r for r in rows if r[3] == 65]
    gaps = [r[4] for r in primary]
    return {
        "units": {"SRT": "dB SNR", "PTA": "dB HL", "noise": "dB SPL", "rates": "proportions"},
        "flow": flow,
        "complete_by_noise_db_spl": dict(sorted(Counter(r[3] for r in rows).items())),
        "primary_date_gap_days": {"same_day": gaps.count(0), "median": median(gaps),
                                  "maximum": max(gaps), "within_30_days": sum(g <= 30 for g in gaps)},
        "primary": classify(primary), "worse_ear_severity": severity_comparison(primary),
        "sensitivity_checks": {
            "pta_above_20": classify(primary, threshold=20),
            "boundary_minus_5_1": classify(primary, cutoff=-5.1),
            "strictly_above_minus_7_1": classify(primary, strict=True),
            "include_80_db_spl": classify(rows),
            "same_recorded_day": classify([r for r in primary if r[4] == 0]),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Optional local copy of the versioned data.zip")
    parser.add_argument("--output", type=Path, help="Write aggregate JSON here (default: stdout)")
    args = parser.parse_args()
    rendered = json.dumps(analyze(archive_tables(args.archive)), indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(rendered, end="")
    else:
        args.output.write_text(rendered)
