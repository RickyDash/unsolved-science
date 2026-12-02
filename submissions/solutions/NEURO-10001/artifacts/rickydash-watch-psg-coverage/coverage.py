"""Measure loss of PSG-scored wake and sleep under the published Apple Watch inclusion rule."""
import argparse
import hashlib
import math
import xml.etree.ElementTree as ET
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

from sources import Nights, prepare

REASONS = ("kept", "outside_shared_extent", "first_cropped_psg_row", "no_heart_rate_despite_motion",
           "no_motion_despite_heart_rate", "neither_sensor", "first_valid_label_read_as_header")
STAGES = ("wake", "sleep")
SEED = 10001
DRAWS = 9999

def raw_array(body, separator):
    data = pd.read_csv(io.BytesIO(body), sep=separator, header=None).to_numpy(dtype=float)
    if not np.isfinite(data[:, 0]).all():
        raise ValueError("Nonfinite sensor timestamps")
    return data

def cropped_sensor(data, start, end):
    # The raw reader uses pandas' inferred header; np.unique removes duplicate full rows.
    # Only the first surviving timestamp's multiplicity matters for the subsequent header loss.
    raw = data[1:]
    times = raw[:, 0]
    crop = raw[(times >= start) & (times < end)]
    times, counts = np.unique(crop[:, 0], return_counts=True)
    if counts[0] == 1 or len(np.unique(crop[crop[:, 0] == times[0]], axis=0)) == 1:
        times = times[1:]
    # Cropped .out files are written with the authors' %f format (six decimals).
    return np.round(times, 6)

def observed(grid, timestamps):
    ordered = np.sort(timestamps)
    left = np.searchsorted(ordered, grid)
    right = np.searchsorted(ordered, grid + 30)
    return right > left

def sleep_metrics(labels):
    positions = np.flatnonzero(labels > 0)
    if not len(positions):
        raise ValueError("Reference night has no observed sleep")
    first = positions[0]
    return {"tst_minutes": len(positions)/2, "waso_minutes": np.count_nonzero(labels[first+1:] == 0)/2,
            "sol_minutes_counted": first/2}

def evaluate(files, subject):
    psg = np.loadtxt(io.BytesIO(files.read("labels", subject)))
    grid, labels = psg[:, 0], psg[:, 1].astype(int)
    assert np.all(np.diff(grid) == 30) and set(labels) <= {-1,0,1,2,3,4,5}
    motion = raw_array(files.read("motion", subject), " ")
    hr = raw_array(files.read("heart_rate", subject), ",")
    start = max(grid[0], hr[1:, 0].min(), motion[1:, 0].min())
    end = min(grid[-1], hr[1:, 0].max(), motion[1:, 0].max())
    common = (grid >= start) & (grid < end)
    first_common = np.flatnonzero(common)[0]
    m = observed(grid, cropped_sensor(motion, start, end))
    h = observed(grid, cropped_sensor(hr, start, end))
    reasons = np.full(len(grid), "kept", dtype="U40")
    reasons[~common] = "outside_shared_extent"
    reasons[common & m & ~h] = "no_heart_rate_despite_motion"
    reasons[common & ~m & h] = "no_motion_despite_heart_rate"
    reasons[common & ~m & ~h] = "neither_sensor"
    reasons[first_common] = "first_cropped_psg_row"
    scored = labels >= 0
    joint = scored & (reasons == "kept")
    reasons[np.flatnonzero(joint)[0]] = "first_valid_label_read_as_header"
    kept = scored & (reasons == "kept")
    raw_motion = observed(grid, motion[:, 0])
    raw_hr = observed(grid, hr[:, 0])
    start_all = max(grid[0], hr[:, 0].min(), motion[:, 0].min())
    end_all = min(grid[-1], hr[:, 0].max(), motion[:, 0].max())
    def overlap_presence(t):
        return observed(grid, t[(t >= start_all) & (t < end_all)])
    headerless = scored & (grid >= start_all) & (grid < end_all)
    headerless &= overlap_presence(motion[:, 0]) & overlap_presence(hr[:, 0])
    stage = {"wake": labels == 0, "sleep": labels > 0}
    counts = {name: [int(np.count_nonzero(mask & (reasons == reason))) for reason in REASONS]
              for name, mask in stage.items()}
    physical = {name: [int(np.count_nonzero(mask & condition)) for condition in
                       (raw_motion & raw_hr, raw_motion & ~raw_hr, ~raw_motion & raw_hr, ~raw_motion & ~raw_hr)]
                for name, mask in stage.items()}
    full, selected = sleep_metrics(labels[scored]), sleep_metrics(labels[kept])
    elapsed = (grid[np.flatnonzero(labels>0)[0]] - grid[0])/60
    return {"counts": counts, "physical": physical, "unscored": int(sum(~scored)),
            "full": full, "retained": selected, "elapsed_full_sol": float(elapsed),
            "headerless": [int(sum(headerless & stage[key])) for key in STAGES],
            "full_indices": np.flatnonzero(scored), "valid_indices": np.flatnonzero(kept)}

def summarize(nights, cache):
    counts = {stage: np.array([n["counts"][stage] for n in nights]) for stage in STAGES}
    totals = {stage: x.sum(axis=1) for stage, x in counts.items()}
    losses = {stage: totals[stage] - x[:, 0] for stage, x in counts.items()}
    if min(t.min() for t in totals.values()) <= 0:
        raise ValueError("A night has no scored wake or no scored sleep")
    diff = losses["wake"]/totals["wake"] - losses["sleep"]/totals["sleep"]
    n = len(nights)
    draw = np.random.default_rng(SEED).integers(n, size=(DRAWS, n))
    pooled = {s: losses[s][draw].sum(axis=1)/totals[s][draw].sum(axis=1) for s in STAGES}
    def pct(x):
        return np.quantile(x, [.025, .975]).tolist()
    summary = {}
    for s in STAGES:
        block = counts[s]
        physical = np.array([night["physical"][s] for night in nights]).sum(axis=0)
        summary[s] = {"full": int(totals[s].sum()), "kept": int(block[:, 0].sum()),
                      "lost": int(losses[s].sum()), "pooled_fraction_lost": losses[s].sum()/totals[s].sum(),
                      "equal_night_fraction_lost": np.mean(losses[s] / totals[s]),
                      "reason_counts": dict(zip(REASONS, block.sum(axis=0).tolist())),
                      "raw_both_motion_only_hr_only_neither": physical.tolist()}
    metrics = {}
    for key in nights[0]["full"]:
        full = np.array([night["full"][key] for night in nights])
        kept = np.array([night["retained"][key] for night in nights])
        drop = full - kept
        metrics[key] = {"full_mean": full.mean(), "retained_mean": kept.mean(), "mean_loss": drop.mean(),
                        "median_loss": np.median(drop), "loss_range": [drop.min(), drop.max()],
                        "nights_losing_at_least_5_min": int(sum(drop>=5)),
                        "bootstrap_mean_loss_interval": pct(drop[draw].mean(axis=1))}
    elapsed = np.array([n["elapsed_full_sol"]-n["full"]["sol_minutes_counted"] for n in nights])
    mask_hash = hashlib.sha256()
    for night in nights:
        indices = night["valid_indices"].astype("<u4")
        mask_hash.update(len(indices).to_bytes(4, "little"))
        mask_hash.update(indices.tobytes())
    xml = ET.parse(cache / "study.xml")
    table = xml.find(".//table-wrap[@id='T1']")
    row = next(tr for tr in table.findall(".//tr") if "".join(tr[0].itertext()).strip() == "TST (minutes)")
    mean = float("".join(row[1].itertext()).strip().split()[0])
    uncertain = sum(item["unscored"] for item in nights)
    maximum = (int(totals["sleep"].sum()) + uncertain)/2/n
    # Published mean rounded to 0.01 min. Assuming a 30-s grid, only integer epoch totals are possible.
    integer_totals = [v for v in range(math.ceil((mean-.005)*2*n), math.floor((mean+.005)*2*n)+1)]
    return {"nights": n, "retained_indices_sha256": mask_hash.hexdigest(),
            "headerless_epoch_counts_wake_sleep": np.sum([v["headerless"] for v in nights],axis=0).tolist(),
            "published_reference": {"table1_mean_tst": mean, "max_released_mean_tst_including_unscored": maximum,
                "min_mean_gap_allowing_rounding": mean-.005-maximum,
                "compatible_original_sleep_epoch_totals": integer_totals,
                "min_group_minutes_beyond_released_possible_sleep": min(integer_totals)/2-maximum*n},
            "unscored_epochs": sum(n["unscored"] for n in nights), "stage": summary,
            "pooled_wake_minus_sleep_fraction_lost": summary["wake"]["pooled_fraction_lost"]-summary["sleep"]["pooled_fraction_lost"],
            "pooled_difference_interval": pct(pooled["wake"]-pooled["sleep"]),
            "equal_night_wake_minus_sleep_fraction_lost": diff.mean(),
            "equal_night_difference_interval": pct(diff[draw].mean(axis=1)),
            "nights_with_greater_wake_loss_fraction": int(sum(diff>0)),
            "nightly_fraction_difference_range": [min(diff), max(diff)], "reference_metrics": metrics,
            "full_elapsed_minus_counted_sol_range": [min(elapsed), max(elapsed)], "seed": SEED, "draws": DRAWS}

def serialize(result):
    def convert(value):
        if isinstance(value, list):
            return [convert(v) for v in value]
        if isinstance(value, dict):
            return {k:convert(v) for k,v in value.items()}
        return round(float(value), 8) if isinstance(value, (float, np.floating)) else value
    return json.dumps(convert(result),indent=2,allow_nan=False)+"\n"

if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--out", type=Path)
    args=cli.parse_args()
    prepare(args.cache,args.fetch)
    with Nights(args.cache) as data:
        output=serialize(summarize([evaluate(data,key) for key in data.subjects], args.cache))
    if args.out:
        args.out.write_text(output)
    else:
        print(output,end="")
