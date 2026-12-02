"""Independent replay from the companion CSVs using NumPy convolutions and direct event selection."""
import argparse
from datetime import datetime
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re

import numpy as np
from scipy.special import expit
from threadpoolctl import threadpool_limits

from sources import archive, torch7


def read_companion(z):
    data = {}
    for name in z.namelist():
        if not name.endswith(".csv"):
            continue
        p, visit = map(int, Path(name).stem.split("-"))
        lines = z.read(name.replace("/eld-seq/", "/rt/").replace(".csv", ".txt")).decode().splitlines()
        dt = lambda x: datetime.strptime(x, "%Y-%m-%d_%H.%M.%S.%f")
        zero = dt(lines[0])
        pairs = [[round((dt(v) - zero).total_seconds() * 1000) for v in line.split(";")] for line in lines[1:]]
        on, end = np.array(pairs).T
        eye = np.loadtxt(BytesIO(z.read(name)), delimiter=",").astype("float32")
        assert eye.shape == (18000, 2)
        data[p, visit] = (on, end - on, eye)
    return data


def convolutions(x, blocks):
    """Cross-correlate via window matrices; combine the four parallel kernels in one multiplication."""
    width = blocks[0][0].kW
    padded = np.pad(x, ((0, 0), (width // 2, width // 2), (0, 0)))
    patches = np.lib.stride_tricks.sliding_window_view(padded, width, axis=1)
    weights = np.concatenate([b[0].weight[:, :, 0, :] for b in blocks])
    bias = np.concatenate([b[0].bias for b in blocks])
    r = patches.reshape(-1, x.shape[-1] * width) @ weights.reshape(len(weights), -1).T + bias
    r = np.maximum(0, r).reshape(x.shape[0], x.shape[1], -1)
    norm = [b[2] for b in blocks]
    center = np.concatenate([n.running_mean for n in norm])
    scale = np.concatenate([n.weight / np.sqrt(n.running_var + np.float32(n.eps)) for n in norm])
    offset = np.concatenate([n.bias for n in norm])
    return (r - center) * scale + offset


def dense(x, layer):
    return x @ layer.weight.T + layer.bias


def forward_numpy(x, model):
    feat, dropout, branches, mix, heads = model.modules
    skip_one, _, skip_two = feat.modules
    x = np.concatenate([x, convolutions(x, [skip_one.modules[1].modules])], axis=-1)
    x = x.reshape(len(x), 600, 3, -1).max(axis=2)
    x = np.concatenate([x, convolutions(x, [skip_two.modules[1].modules])], axis=-1)
    x *= np.float32(1 - dropout.p)
    branches = [b.modules for b in branches.modules]
    hidden = np.split(convolutions(x, branches), 4, axis=-1)
    pooled = []
    for j in range(4):
        if j < 3:
            cfg = branches[j][3]
            grid = np.arange(1, 601, dtype=np.float64)
            w = expit(cfg.s * (grid - (600 - cfg.t0)))
            pooled.append((hidden[j] * (w / w.sum()).astype("float32")[None, :, None]).sum(axis=1))
        else:
            pooled.append(hidden[j].mean(axis=1))
    shared = np.maximum(0, dense(np.concatenate(pooled, axis=-1), mix.modules[0].modules[1]))
    decisions = []
    for j, h in enumerate(heads.modules):
        solo = np.maximum(0, dense(pooled[j], mix.modules[j + 1].modules[0]))
        two = dense(np.concatenate([solo, shared], axis=-1), h.modules[1])
        decisions.append(two.argmax(axis=1))
    return np.stack(decisions, axis=1).astype(np.uint8)


def classify(rt):
    return 0 if rt <= 400 else (2 if rt >= 500 else 1)


def reference(on, raw, personal, overall, index, frame):
    # The classifier code uses reciprocal FloatTensor times at the published pure-class boundaries.
    single = np.float32(1.) / (np.float32(1.) / raw.astype("float32") - np.float32(personal) + np.float32(overall))
    continuous = 1. / (1. / raw - personal + overall)
    marks = []
    for forward in (3, 5):
        row = [classify(single[index])]
        last = (frame / 1800 + forward / 60) * 60000
        for window in (15, 30, 60):
            first = (frame / 1800 - window / 60) * 60000
            idx0 = next(i for i in range(len(on)) if on[i] >= first or on[i] + float(single[i]) >= first)
            ids = [i for i in range(idx0, len(on)) if on[i] <= last]
            rate_sum = sum(float(np.float32(1.) / single[i]) for i in ids)
            row.append(classify(np.float32(len(ids) / rate_sum)))
        marks.append(row)
    # MATLAB comparator reference only: exact stimulus, onset inside a half-open interval,
    # double-precision normalization and strict <400.37 or >500 ms for inclusion.
    right = (1, 5, 5, 5)
    target = []
    for back, ahead in zip((1, 15, 30, 60), right):
        chosen = (on >= on[index] - 1000 * back) & (on < on[index] + 1000 * ahead)
        value = 1 / (1 / continuous[chosen]).mean()
        target.append(0 if value < 400.37 else (2 if value > 500 else 1))
    return marks + [target]


def verify(cache, primary, fetch):
    with archive(cache, "proxy", fetch) as z:
        data = read_companion(z)
    with archive(cache, "original", fetch) as z:
        name = next(n for n in z.namelist() if n.endswith("eld2multid_0.35916242.net"))
        models = torch7(z, name)
        source = z.read(z.namelist()[0] + "datasets/eld2multid/dataset-build.lua").decode()
    splits = {}
    for raw_ids, test in re.findall(r"\{([\d, ]+)\},?\s*--(\d+)", source):
        splits[int(test)] = set(map(int, raw_ids.split(",")))
    people = sorted(p for p, v in data if v == 2)
    assert set(splits) == set(people) and len(people) == len(models)
    keep = sorted((p, v) for p, v in data if p in splits)
    morning = {p: np.mean(1. / data[p, 2][1]) for p in people}
    overall = np.mean(list(morning.values()))
    # Sum each one-minute training example directly, including samples with intermediate reference.
    numer, denom = {p: 0.0 for p in people}, {p: 0 for p in people}
    valid = {}
    for p, v in keep:
        on, _, eye = data[p, v]
        valid[p, v] = [(k, int(float(t) / 600000 * 18000)) for k, t in enumerate(on) if t >= 60000]
        for _, f in valid[p, v]:
            numer[p] += eye[f - 1800:f].sum(dtype="float64")
            denom[p] += 3600
    predicted = []
    labels = []
    persons = []
    for p, model in zip(people, models):
        train = sorted(set(people) - {p} - splits[p])
        center = np.float32(sum(numer[i] for i in train) / sum(denom[i] for i in train))
        for _, v in [key for key in keep if key[0] == p]:
            on, raw, eye = data[p, v]
            anchors = valid[p, v]
            for start in range(0, len(anchors), 4):
                batch = anchors[start:start + 4]
                x = np.stack([eye[f - 1800:f] for _, f in batch]) - center
                predicted.extend(forward_numpy(x, model))
            for k, f in anchors:
                labels.append(reference(on, raw, morning[p], overall, k, f))
                persons.append(p)
    flags = np.array(predicted, dtype=np.uint8)
    ys = np.array(labels)
    digest = hashlib.sha256(flags.tobytes()).hexdigest()
    assert digest == primary["sorted_prediction_bytes_sha256"], "Decision streams differ"
    comparator = []
    code_to_companion = []
    for i in range(4):
        f = flags[:, i]
        for m, key in enumerate(["code_3s", "paper_5s", "companion"]):
            y = ys[:, m, i]
            c = [int(np.sum((y == label) & (f == flag))) for label in [0, 2] for flag in [0, 1]]
            if key == "companion":
                comparator.append({"TN_FP_FN_TP": c, "intermediate": int(np.sum(y == 1))})
            else:
                reported = primary["reference"][key][i]
                assert c == [reported[k] for k in ["TN", "FP", "FN", "TP"]]
                assert int(np.sum(y == 1)) == reported["intermediate"]
        transition = np.zeros((3, 3), dtype=int)
        np.add.at(transition, (ys[:, 0, i], ys[:, 1, i]), 1)
        assert transition.tolist() == primary["comparison"]["paper_minus_code"][i]["old_by_new"]
        change = np.zeros((3, 3), dtype=int)
        np.add.at(change, (ys[:, 0, i], ys[:, 2, i]), 1)
        code_to_companion.append({"changed": int(change.sum() - np.trace(change)), "old_by_new": change.tolist()})
    # Independent table of held-out positive/correct counts; bootstrap participants with replacement.
    pp = np.asarray(persons)
    positive = ys[:, :2, -1] == 2
    count = np.array([positive[pp == p].sum(axis=0) for p in people])
    found = np.array([(positive[pp == p] * flags[pp == p, -1, None]).sum(axis=0) for p in people])
    rng = np.random.default_rng(10001)
    deltas = []
    for _ in range(10000):
        ids = rng.choice(len(people), size=len(people))
        n = count[ids].sum(axis=0)
        if np.min(n) > 0:
            left, right = found[ids].sum(axis=0) / n
            deltas.append(100 * (right - left))
    ci = np.round(np.percentile(deltas, [2.5, 97.5]), 6).tolist()
    assert ci == primary["comparison"]["paper_minus_code"][3]["percentile_95_pp"]
    return {"decisions_matched": int(flags.size), "decision_sha256": digest, "people": len(people),
            "sessions": len(keep), "anchors": len(pp), "pure_class_confusions_reproduced": 8,
            "three_category_transitions_reproduced": 4, "paired_resamples": len(deltas), "primary_95_pp": ci,
            "companion_reference_with_frozen_neural_predictions": comparator,
            "neural_code_vs_companion_reference_at_same_anchors": code_to_companion}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--primary", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    with threadpool_limits(limits=args.threads):
        report = verify(args.cache, json.loads(args.primary.read_text()), args.fetch)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
