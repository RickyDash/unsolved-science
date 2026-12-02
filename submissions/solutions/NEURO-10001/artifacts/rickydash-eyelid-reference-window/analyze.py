"""Score the 29 frozen, participant-held-out models under paired response clocks."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from inference import session_predictions
from reference import SCALES, calibration, normalized, targets
from sources import archive, fold_means, read_original


def counts(y, flag):
    drowsy, alert = (y == 2), (y == 0)
    return np.array([sum(alert & ~flag), sum(alert & flag), sum(drowsy & ~flag), sum(drowsy & flag)], dtype=int)


def scores(c):
    tn, fp, fn, tp = c
    tpr = tp / (tp + fn)
    tnr = tn / (tn + fp)
    return {"TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp),
            "sensitivity_pct": round(float(100 * tpr), 6), "specificity_pct": round(float(100 * tnr), 6),
            "accuracy_pct": round(float(100 * (tp + tn) / sum(c)), 6),
            "balanced_accuracy_pct": round(float(50 * (tpr + tnr)), 6)}


def tabulate(old, new, flags):
    return np.bincount(old.astype(int) * 6 + new * 2 + flags, minlength=18).reshape(3, 3, 2)


def bootstrap_difference(pre, post, flags, person, people):
    # Each sampled person retains all visits, stimuli, predictions and both clocks.
    per = np.array([[counts(y[person == p], flags[person == p]) for y in (pre, post)] for p in people])
    rng = np.random.Generator(np.random.PCG64(10001))
    draws = rng.integers(0, len(people), size=(10000, len(people)))
    b = per[draws].sum(axis=1)
    denom = b[:, :, 2:].sum(axis=-1)
    ok = (denom > 0).all(axis=1)
    delta = np.diff(b[ok, :, 3] / denom[ok], axis=1)[:, 0] * 100.
    observed = per.sum(axis=0)
    point = np.diff(observed[:, 3] / observed[:, 2:].sum(axis=1))[0] * 100
    support = per[:, :, 2:].sum(axis=-1) > 0
    return {"delta_sensitivity_pp": round(float(point), 6),
            "percentile_95_pp": np.round(np.quantile(delta, [.025, .975]), 6).tolist(),
            "valid_resamples": int(np.sum(ok)), "all_resamples": len(draws),
            "people_with_drowsy_code_paper_both": [int(n) for n in (support[:, 0].sum(), support[:, 1].sum(), support.all(axis=1).sum())]}


def analyze(cache, fetch=False):
    with archive(cache, "original", fetch) as z:
        people, validation, sessions, networks, released = read_original(z)
    models = dict(zip(people, networks))
    mean = fold_means(people, validation, sessions)
    morning, grand = calibration(sessions)
    definitions = {
        "code_3s": {"upper": 3}, "paper_5s": {"upper": 5},
        "recorded_end_3s": {"upper": 3, "lower": "recorded"},
        "recorded_end_5s": {"upper": 5, "lower": "recorded"},
        "onset_only_3s": {"upper": 3, "lower": "onset", "exact_anchor": True},
        "onset_only_5s": {"upper": 5, "lower": "onset", "exact_anchor": True},
        "unfloored_overlap_5s": {"upper": 5, "exact_anchor": True},
    }
    labels = {k: [] for k in definitions}
    people_rows, predictions = [], []
    total, nonpositive, ties = 0, 0, 0
    for s in sessions:
        adjusted = normalized(s, morning, grand)
        total += len(adjusted)
        nonpositive += int(np.sum(adjusted <= 0))
        for name, opts in definitions.items():
            labels[name].append(targets(s, adjusted, **opts))
        margins = session_predictions(s, models[s.person], mean[s.person])
        assert np.isfinite(margins).all()
        ties += int(np.sum(margins == 0))
        predictions.append(margins > 0)
        people_rows.extend([s.person] * len(s.use))
    ids = np.array(people_rows)
    flags = np.concatenate(predictions)
    labels = {k: np.concatenate(rows) for k, rows in labels.items()}
    report = {"released_people_sessions": list(released), "people": len(people), "sessions": len(sessions),
              "responses_in_included_sessions": total, "scored_anchors": len(ids),
              "nonpositive_adjusted_responses": nonpositive, "tied_logit_pairs": ties,
              "sorted_prediction_bytes_sha256": hashlib.sha256(flags.astype(np.uint8).tobytes()).hexdigest(),
              "timescales_seconds": list(SCALES), "reference": {}, "comparison": {}}
    for name, y in labels.items():
        report["reference"][name] = [dict(scores(counts(y[:, j], flags[:, j])),
                                          intermediate=int(np.sum(y[:, j] == 1))) for j in range(4)]
    for name, old, new in [
        ("paper_minus_code", "code_3s", "paper_5s"),
        ("recorded_end_difference", "recorded_end_3s", "recorded_end_5s"),
        ("onset_only_difference", "onset_only_3s", "onset_only_5s"),
        ("recorded_vs_adjusted_5s", "paper_5s", "recorded_end_5s"),
        ("unfloored_vs_frame_5s", "paper_5s", "unfloored_overlap_5s"),
        ("onset_vs_overlap_5s", "paper_5s", "onset_only_5s"),
    ]:
        rows = []
        for j in range(4):
            pre, post, f = labels[old][:, j], labels[new][:, j], flags[:, j]
            t = tabulate(pre, post, f)
            rows.append(dict(bootstrap_difference(pre, post, f, ids, people), changed_labels=int(np.sum(pre != post)),
                             old_by_new=t.sum(axis=2).tolist(), marked_drowsy_in_each_cell=t[:, :, 1].tolist()))
        report["comparison"][name] = rows
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--threads", default=4, type=int)
    args = parser.parse_args()
    torch.set_num_threads(args.threads)
    result = analyze(args.cache, args.fetch)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    i = -1
    print("60-s primary:", result["reference"]["code_3s"][i], result["reference"]["paper_5s"][i])
    print("Paired difference:", result["comparison"]["paper_minus_code"][i])
