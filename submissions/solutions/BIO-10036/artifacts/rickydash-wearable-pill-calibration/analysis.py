"""Validate one-point wearable temperature corrections against a later capsule reading."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import random
from urllib.request import Request, urlopen

import numpy as np
from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
VISITS = (0, 20, 40, 60, 80, 100, 120)
DRAWS = 20_000
SEED = 10036
BAND = 0.25


def get_workbook(source, path):
    if path is None:
        request = Request(source["url"], headers={"User-Agent": "TemperatureValidation/1.0"})
        with urlopen(request, timeout=45) as response:
            data = response.read(source["size_bytes"] + 1)
    else:
        data = path.read_bytes()
    if len(data) != source["size_bytes"] or hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("Workbook does not match the versioned source")
    return data


def paired_differences(data, sheet):
    book = load_workbook(BytesIO(data), read_only=True, data_only=True)
    try:
        rows = list(book[sheet].values)
    finally:
        book.close()
    if rows[0][1] != "Sitting Period" or rows[2][0] != "Time (min)":
        raise ValueError("Expected the labelled sitting-period table")
    devices = {}
    for label in ("GI pill", "CORE"):
        start = rows[1].index(label)
        if rows[2][start] != "Participants":
            raise ValueError("Missing participant header")
        columns = {}
        for col in range(start, len(rows[3])):
            participant = rows[3][col]
            if participant is None:
                break
            if not isinstance(participant, int) or participant in columns:
                raise ValueError("Invalid or repeated source participant code")
            columns[participant] = col
        devices[label] = columns
    if set(devices["CORE"]) != set(devices["GI pill"]):
        raise ValueError("The two devices must refer to the same people")
    people = sorted(devices["CORE"])
    differences = np.full((len(people), len(VISITS)), np.nan)
    for index, minute in enumerate(VISITS):
        row = rows[4 + index]
        if row[0] != minute:
            raise ValueError("Unexpected seated visit time")
        for person_index, person in enumerate(people):
            pair = [row[devices[label][person]] for label in ("CORE", "GI pill")]
            if any(v is None for v in pair):
                continue
            if not all(isinstance(v, (int, float)) and np.isfinite(v) for v in pair):
                raise ValueError("Unrecognized measurement in the sitting table")
            differences[person_index, index] = pair[0] - pair[1]
    return differences


def other_offsets(baseline, counts):
    available = np.isfinite(baseline)
    values = np.nan_to_num(baseline)
    total = (counts @ values)[:, None]
    denominator = (counts @ available.astype(int))[:, None] - counts * available
    numerator = total - counts * values
    offsets = np.divide(numerator, denominator, out=np.zeros_like(numerator), where=denominator > 0)
    return offsets, denominator


def summaries(errors):
    return {
        "people": len(errors),
        "mean_signed_error_c": float(errors.mean()),
        "mae_c": float(np.abs(errors).mean()),
        "rmse_c": float(np.sqrt(np.square(errors).mean())),
        "within_0_25_c": int(np.count_nonzero(np.abs(errors) <= BAND + 1e-9)),
    }


def refitted_contrasts(d, counts, external):
    baseline, end = d[:, 0], d[:, -1]
    paired = np.isfinite(baseline) & np.isfinite(end)
    weights = counts * paired
    denominators = weights.sum(axis=1)
    peer, peer_counts = other_offsets(baseline, counts)
    has_data = denominators > 0
    has_peer = has_data & np.all((weights == 0) | (peer_counts > 0), axis=1)
    target = np.nan_to_num(end)
    own_error = np.abs(target - np.nan_to_num(baseline))
    primary = (weights * (np.abs(target - peer) - own_error)).sum(axis=1)
    transfer = weights @ (np.abs(target) - np.abs(target - external))
    return {
        "peer_mae_minus_personal_mae_c": primary[has_peer] / denominators[has_peer],
        "raw_mae_minus_external_mae_c": transfer[has_data] / denominators[has_data],
    }


def evaluate(d, external):
    n = len(d)
    counts = np.ones((1, n), dtype=int)
    peers, other_n = other_offsets(d[:, 0], counts)
    offsets = {
        "raw": np.zeros(n),
        "own_pre_drink": d[:, 0],
        "other_people_pre_drink": peers[0],
        "external_active_period": np.full(n, external),
    }
    baseline = np.isfinite(d[:, 0]) & (other_n[0] > 0)
    paired = baseline & np.isfinite(d[:, -1])
    if not np.any(paired):
        raise ValueError("No complete baseline and endpoint pairs")
    endpoint = {}
    post_maes = {}
    usable = np.isfinite(d[:, 1:]) & baseline[:, None]
    observed_count = usable.sum(axis=1)
    has_visits = observed_count > 0
    for name, offset in offsets.items():
        endpoint[name] = summaries((d[:, -1] - offset)[paired])
        errors = np.where(usable, np.abs(d[:, 1:] - offset[:, None]), 0)
        post_maes[name] = float((errors.sum(axis=1)[has_visits] / observed_count[has_visits]).mean())

    rng = random.Random(SEED)
    samples = np.array([[rng.randrange(n) for _ in range(n)] for _ in range(DRAWS)])
    boot_counts = np.stack([np.count_nonzero(samples == i, axis=1) for i in range(n)], axis=1)
    estimates = refitted_contrasts(d, counts, external)
    simulated = refitted_contrasts(d, boot_counts, external)
    leave_one = refitted_contrasts(d, np.ones((n, n), dtype=int) - np.eye(n, dtype=int), external)
    contrasts = {}
    for key, point in estimates.items():
        draws = simulated[key]
        contrasts[key] = {
            "estimate": float(point[0]),
            "refitted_percentile_95": np.quantile(draws, [0.025, 0.975]).tolist(),
            "draws_used": len(draws),
            "draws_undefined": DRAWS - len(draws),
            "participant_deletion_range": [float(leave_one[key].min()), float(leave_one[key].max())],
        }
    end = d[paired, -1]
    rounding = {}
    for shift in (external - 0.005, external + 0.005):
        rounding[f"{shift:.3f}"] = float((np.abs(end) - np.abs(end - shift)).mean())
    return {
        "participants_in_workbook": n,
        "paired_people_by_seated_minute": {
            str(minute): int(np.isfinite(d[:, i]).sum()) for i, minute in enumerate(VISITS)
        },
        "pre_drink_mean_wearable_minus_pill_c": float(np.nanmean(d[:, 0])),
        "pre_drink_individual_offset_range_c": [float(np.nanmin(d[:, 0])), float(np.nanmax(d[:, 0]))],
        "held_out_seated_minute": VISITS[-1],
        "external_offset_c": external,
        "endpoint": endpoint,
        "mae_contrasts": contrasts,
        "transfer_gain_at_rounding_endpoints_c": rounding,
        "post_baseline": {
            "people": int(has_visits.sum()), "paired_visits": int(usable.sum()),
            "participant_balanced_mae_c": post_maes,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, help="Optional exact copy of the versioned workbook")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads((HERE / "sources.json").read_text())
    data = get_workbook(source["workbook"], args.workbook)
    d = paired_differences(data, source["workbook"]["sheet"])
    result = evaluate(d, source["external"]["reported_mean_c"])
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
