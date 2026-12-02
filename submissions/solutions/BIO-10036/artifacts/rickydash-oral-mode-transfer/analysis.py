"""Check transfer of a paired fast-to-monitor oral temperature correction."""

import argparse
import json
from pathlib import Path

import numpy as np

from sources import cohorts


SEED = 10036
DRAWS = 20_000
BATCH = 200


def arrays(rows):
    ordered = [rows[k] for k in sorted(rows)]
    days = np.array([r[0] for r in ordered])
    fast = np.array([r[1] for r in ordered], dtype=np.int64)
    monitor = np.array([r[2] for r in ordered], dtype=np.int64)
    return days, fast, monitor


def evaluate(cool, warm, weights_cool, weights_warm, affine=False):
    _, fc, mc = cool
    _, fw, mw = warm
    wc, ww = weights_cool, weights_warm
    n1, n2 = wc.sum(axis=1), ww.sum(axis=1)
    assert (n1 > 0).all() and (n2 > 0).all()
    d1, d2 = fc - mc, fw - mw
    total1 = wc @ d1
    bias1 = total1 / n1 / 100
    bias2 = (ww @ d2) / n2 / 100
    # Integer algebra retains exact thermometer resolution before division.
    corrected_error_num = n1[:, None] * d2 - total1[:, None]
    corrected_mae = (ww * abs(corrected_error_num)).sum(axis=1) / (n1*n2) / 100
    raw_mae = (ww @ abs(d2)) / n2 / 100
    metrics = {
        "cool_fast_mean": (wc @ fc) / n1 / 100, "cool_monitor_mean": (wc @ mc) / n1 / 100,
        "warm_fast_mean": (ww @ fw) / n2 / 100, "warm_monitor_mean": (ww @ mw) / n2 / 100,
        "cool_fast_minus_monitor": bias1, "warm_fast_minus_monitor": bias2,
        "warm_corrected_minus_monitor": bias2-bias1,
        "warm_raw_mae": raw_mae, "warm_corrected_mae": corrected_mae,
        "warm_mae_reduction": raw_mae-corrected_mae,
    }
    if affine:
        x, y = fc - 3700, mc - 3700
        sx, sy = wc @ x, wc @ y
        covariance = n1*(wc @ (x*y)) - sx*sy
        variance = n1*(wc @ (x*x)) - sx*sx
        assert (variance > 0).all()
        slope = covariance/variance
        predicted = (sy/n1)[:, None] + slope[:, None]*((fw-3700) - (sx/n1)[:, None])
        errors = predicted - (mw-3700)
        metrics.update({"affine_slope": slope,
                        "affine_bias": (ww*errors).sum(axis=1)/n2/100,
                        "affine_mae": (ww*abs(errors)).sum(axis=1)/n2/100})
    return metrics


def weights(rng, n, size):
    indices = rng.integers(0, n, size=(size, n))
    counts = np.zeros((size, n), dtype=np.int64)
    np.add.at(counts, (np.arange(size)[:, None], indices), 1)
    return counts


def intervals(cool, warm, unit, affine=False):
    dc, dw = cool[0], warm[0]
    all_days = np.unique(np.concatenate([dc, dw]))
    cool_days, cool_index = np.unique(dc, return_inverse=True)
    warm_days, warm_index = np.unique(dw, return_inverse=True)
    joint_c, joint_w = np.searchsorted(all_days, dc), np.searchsorted(all_days, dw)
    left_rng, right_rng = np.random.default_rng(SEED), np.random.default_rng(SEED+1)
    samples = {}
    omitted = 0
    for start in range(0, DRAWS, BATCH):
        size = min(BATCH, DRAWS-start)
        if unit == "joint_days":
            sampled = weights(left_rng, len(all_days), size)
            left, right = sampled[:, joint_c], sampled[:, joint_w]
        elif unit == "separate_days":
            left = weights(left_rng, len(cool_days), size)[:, cool_index]
            right = weights(right_rng, len(warm_days), size)[:, warm_index]
        elif unit == "people":
            left = weights(left_rng, len(dc), size)
            right = weights(right_rng, len(dw), size)
        else:
            raise ValueError(unit)
        valid = (left.sum(axis=1) > 0) & (right.sum(axis=1) > 0)
        omitted += int((~valid).sum())
        for key, values in evaluate(cool, warm, left[valid], right[valid], affine).items():
            samples.setdefault(key, []).append(values)
    limits = {key: np.quantile(np.concatenate(parts), [0.025, 0.975]).round(10).tolist()
              for key, parts in samples.items()}
    return limits, omitted


def points(cool, warm, affine=False):
    left = np.ones((1, len(cool[0])), dtype=np.int64)
    right = np.ones((1, len(warm[0])), dtype=np.int64)
    return {k: round(float(v[0]), 10) for k, v in evaluate(cool, warm, left, right, affine).items()}


def crossovers(cool, warm):
    _, fc, mc = cool
    _, fw, mw = warm
    threshold = 3800
    n = len(fc)
    reference = mw >= threshold
    predictions = {"raw": fw >= threshold,
                   "corrected": (fw-threshold)*n >= (fc-mc).sum()}
    return {k: {"both_high": int((x & reference).sum()),
                "fast_high_monitor_low": int((x & ~reference).sum()),
                "fast_low_monitor_high": int((~x & reference).sum()),
                "both_low": int((~x & ~reference).sum())}
            for k, x in predictions.items()}


def date_checks(cool, warm):
    dc, fc, mc = cool
    dw, fw, mw = warm
    shared = np.intersect1d(dc, dw)
    all_dates = np.union1d(dc, dw)
    omit_c = ~np.isin(dc, shared)
    omit_w = ~np.isin(dw, shared)
    unique_c = tuple(v[omit_c] for v in cool)
    unique_w = tuple(v[omit_w] for v in warm)
    disjoint = points(unique_c, unique_w)["warm_corrected_minus_monitor"]
    ci, skipped = intervals(unique_c, unique_w, "separate_days")
    differences = np.asarray([((fw-mw)[dw==d].mean()-(fc-mc)[dc==d].mean())/100 for d in shared])
    rng = np.random.default_rng(SEED)
    paired = differences[rng.integers(len(shared), size=(DRAWS, len(shared)))].mean(axis=1)
    deletion = [((fw-mw)[dw!=d].mean()-(fc-mc)[dc!=d].mean())/100 for d in all_dates]
    return {
        "total_days": len(all_dates), "cool_days": len(np.unique(dc)), "warm_days": len(np.unique(dw)),
        "shared_days": len(shared), "shared_people": [int((~omit_c).sum()), int((~omit_w).sum())],
        "exclusive_days": [len(np.unique(unique_c[0])), len(np.unique(unique_w[0]))],
        "exclusive_people": [len(unique_c[0]), len(unique_w[0])],
        "exclusive_residual": disjoint, "exclusive_interval95": ci["warm_corrected_minus_monitor"],
        "exclusive_ineligible_draws": skipped,
        "shared_equal_day_residual": round(float(differences.mean()), 10),
        "shared_equal_day_interval95": np.quantile(paired, [0.025, 0.975]).round(10).tolist(),
        "primary_delete_day_range": [round(float(min(deletion)), 10), round(float(max(deletion)), 10)],
    }


def analyze(cache):
    frames, overlap, matched = cohorts(cache)
    out = {"seed": SEED, "draws": DRAWS, "degree_unit": "Celsius",
           "overlap_by_group": overlap, "uci_oral_pairs_matched": matched, "frames": {}}
    for label, groups in frames.items():
        cool, warm = map(arrays, groups)
        estimates = points(cool, warm, affine=label == "FLIR")
        ci, skipped = intervals(cool, warm, "joint_days", affine=label == "FLIR")
        ambient = [np.asarray([s[3] for s in grp.values()])/100 for grp in groups]
        record = {"participants": [len(cool[0]), len(warm[0])], "estimates": estimates,
                  "ambient_range": [[float(t.min()), float(t.max())] for t in ambient],
                  "day_interval95": ci["warm_corrected_minus_monitor"], "ineligible_day_draws": skipped}
        if label == "FLIR":
            record["exploratory_affine"] = {
                k: {"estimate": estimates.pop(k), "day_interval95": ci.pop(k)}
                for k in ("affine_slope", "affine_bias", "affine_mae")
            }
            person_ci, omitted_people = intervals(cool, warm, "people")
            record.update({"all_day_intervals": ci, "person_intervals": person_ci,
                           "ineligible_person_draws": omitted_people,
                           "warm_threshold_38": crossovers(cool, warm), "dates": date_checks(cool, warm)})
        out["frames"][label] = record
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("cache"))
    parser.add_argument("--output", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    args.output.write_text(json.dumps(analyze(args.cache), indent=2) + "\n")
