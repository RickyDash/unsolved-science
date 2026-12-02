"""Compare concurrent wrist and AHA changes in two linked measurement waves."""
import argparse
import hashlib
import json
import subprocess
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from scipy.stats import binomtest, rankdata, spearmanr

SOURCE = "https://ndownloader.figshare.com/files/71212756"
SHA256 = "d6f96bf7d1e9374b017645c54ea7ae9be01a96c94d197f2e39a9636d885ef86d"
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
SEED = 20772
DRAWS = 9999


def cell_text(el):
    return "".join(node.text or "" for node in el.findall(".//w:t", NS)).strip()


def read_outcome(tables, prefix, column, units):
    for table in tables:
        rows = table.findall("w:tr", NS)
        if not cell_text(rows[0]).startswith(prefix):
            continue
        header = [cell_text(c) for c in rows[1].findall("w:tc", NS)]
        index = header.index(column)
        values = {}
        child = None
        for row in rows[2:]:
            items = [cell_text(c) for c in row.findall("w:tc", NS)]
            if len(items) == 1 and items[0].startswith("AHA,"):
                continue
            identifier, wave = items[:2]
            if identifier:
                if not identifier.startswith("Child "):
                    raise ValueError("Unexpected participant label")
                child = int(identifier.split()[1])
            if child is None or wave not in {"Baseline", "Follow-up"}:
                raise ValueError("Incomplete two-visit table")
            key = (child, wave)
            raw = Decimal(items[index]) * units
            if key in values or raw != raw.to_integral_value():
                raise ValueError("Duplicate visit or unexpected precision")
            values[key] = int(raw)
        return values
    raise ValueError(f"Missing table: {prefix}")


def ranks_interval(x, y):
    rng = np.random.default_rng(SEED)
    sample = rng.integers(0, len(y), (DRAWS, len(y)))
    a, b = (rankdata(v[sample], axis=1) for v in (x, y))
    a -= a.mean(axis=1, keepdims=True)
    b -= b.mean(axis=1, keepdims=True)
    denom = np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)
    valid = denom > 0
    draws = np.sum(a[valid] * b[valid], axis=1) / denom[valid]
    return {"interval": np.quantile(draws, [0.025, 0.975]).tolist(),
            "valid_draws": int(valid.sum()), "requested_draws": DRAWS, "seed": SEED}


def held_out(x, y):
    errors = {"no_change": [], "training_mean": [], "with_wrist": []}
    mask = np.arange(len(y))
    for held in mask:
        others = mask != held
        design = np.column_stack((np.ones(others.sum()), x[others]))
        fit, _, rank, _ = np.linalg.lstsq(design, y[others], rcond=None)
        if rank != 2:
            raise ValueError("Cannot fit a slope in this training fold")
        errors["no_change"].append(-y[held])
        errors["training_mean"].append(y[others].mean() - y[held])
        errors["with_wrist"].append(fit[0] + fit[1] * x[held] - y[held])
    rmse = {k: float(np.sqrt(np.mean(np.square(v)))) for k, v in errors.items()}
    return {
        "rmse": rmse,
        "mae": {k: float(np.mean(np.abs(v))) for k, v in errors.items()},
        "rmse_gain_over_training_mean": rmse["training_mean"] - rmse["with_wrist"],
        "rmse_gain_over_no_change": rmse["no_change"] - rmse["with_wrist"],
    }


def analyze(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Unexpected source digest")
    with ZipFile(path) as z:
        tables = ET.fromstring(z.read("word/document.xml")).findall(".//w:tbl", NS)
    wrist = read_outcome(tables, "Additional file 3.", "Magnitude ratio", 1000)
    aha = read_outcome(tables, "Additional file 4.", "AHA", 1)
    subjects = sorted({key[0] for key in wrist})
    required = {(child, wave) for child in subjects for wave in ("Baseline", "Follow-up")}
    if len(subjects) != 13 or wrist.keys() != required or aha.keys() != required:
        raise ValueError("Published paired cohort could not be reconstructed")
    series = [np.array([outcome[child, wave] for child in subjects])
              for outcome in (wrist, aha) for wave in ("Baseline", "Follow-up")]
    wrist0, wrist1, aha0, aha1 = series
    # Differences in integer thousandths preserve ties in the printed wrist values.
    x = wrist1 - wrist0
    y = aha1 - aha0
    detectable = np.abs(y) >= 5
    same = int(np.sum((np.sign(x) == np.sign(y)) & detectable))
    x_ties = int(np.sum((x == 0) & detectable))
    total = int(detectable.sum())
    interval = binomtest(same, total).proportion_ci()
    rho = lambda a, b: float(spearmanr(a, b).statistic)
    cv = held_out(x, y)
    masks = [np.arange(len(y)) != i for i in range(len(y))]
    rhos = [rho(x[m], y[m]) for m in masks]
    gains = [held_out(x[m], y[m])["rmse_gain_over_training_mean"] for m in masks]
    return {
        "source_sha256": SHA256,
        "n_children": len(subjects),
        "means": {"baseline_wrist_log_ratio": float(wrist0.mean() / 1000),
                  "followup_wrist_log_ratio": float(wrist1.mean() / 1000),
                  "baseline_aha_units": float(aha0.mean()), "followup_aha_units": float(aha1.mean())},
        "spearman": {"baseline": rho(wrist0, aha0), "followup": rho(wrist1, aha1),
                     "changes": rho(x, y), "bootstrap": ranks_interval(x, y),
                     "delete_one_range": [min(rhos), max(rhos)]},
        "aha_change": {"reached_5_units": total,
                       "increased_by_at_least_5": int(sum(y >= 5)),
                       "decreased_by_at_least_5": int(sum(y <= -5)),
                       "opposite_wrist_direction": total - same - x_ties,
                       "same_wrist_direction": same, "zero_wrist_change": x_ties,
                       "same_direction_exact_95": [float(interval.low), float(interval.high)]},
        "held_out": {**cv, "gain_over_training_mean_delete_one_range": [min(gains), max(gains)]},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path, help="Figshare v1 Additional File DOCX")
    ap.add_argument("--fetch", action="store_true", help="download the pinned public file first")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    if args.fetch:
        subprocess.run(["curl", "-fLsS", "--retry", "2", "--max-time", "90",
                        SOURCE, "-o", str(args.source)], check=True)
    args.out.write_text(json.dumps(analyze(args.source), indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
