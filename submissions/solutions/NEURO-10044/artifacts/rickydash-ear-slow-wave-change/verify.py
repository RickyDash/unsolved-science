"""Rebuild scores, recording alignment, explicit FFT band powers and participant resamples."""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from io import RawIOBase, StringIO
import json
import math
from pathlib import Path
import struct

import numpy as np
from scipy.io import loadmat

from waveio import HERE, MatHeader, Recording, Store


class HeaderFile(RawIOBase):
    """File interface for SciPy's MAT reader that seeks over the large arrays."""

    def __init__(self, store, source):
        self.reader = MatHeader(store, source)
        self.length = source["bytes"]
        self.position = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        self.position = (0, self.position, self.length)[whence] + offset
        if self.position < 0:
            raise ValueError("Negative recording position")
        return self.position

    def read(self, size=-1):
        if not 0 <= size <= 1_000_000:
            raise ValueError("Only small header variables should be read by this check")
        count = max(0, min(size, self.length - self.position))
        data = self.reader.read(self.position, count)
        self.position += count
        return data


def check_reference_headers(store):
    # The first participant's first session represents each on-disk layout.
    for study, kind in (("EESM19", "PSG"), ("EESM23", "PSG"), ("EESM23", "earEEG")):
        file = store.catalog[study]["files"][f"sub-001/ses-001/{kind}_eeg.set"]
        header = MatHeader(store, file).fields()
        names = ["nbchan", "srate", "pnts", "chanlocs"]
        if study == "EESM19":
            names.append("data")
        parsed = loadmat(
            HeaderFile(store, file),
            squeeze_me=True,
            struct_as_record=False,
            variable_names=names,
        )
        assert all(float(parsed[k]) == header[k] for k in ("nbchan", "srate", "pnts"))
        assert [str(c.labels) for c in np.atleast_1d(parsed["chanlocs"])] == header[
            "chanlocs"
        ]
        if study == "EESM19":
            assert str(parsed["data"]) == header["external_name"]


def table(store, study, key):
    raw = store.metadata(study, key).decode("utf-8-sig")
    return list(csv.DictReader(StringIO(raw), delimiter="\t"))


def power_direct(x, fs):
    if np.any(~np.isfinite(x)):
        return np.nan

    def residual(v):
        t = np.arange(v.shape[-1], dtype=float)
        t -= t.mean()
        return v - v.mean(axis=-1, keepdims=True) - (v @ t)[..., None] * t / (t @ t)

    if not 0.2 <= np.ptp(residual(x)) <= 250:
        return np.nan
    width = fs * 4
    blocks = np.stack(
        [x[start : start + width] for start in range(0, len(x) - width + 1, fs * 2)]
    )
    assert blocks.shape == (5, width)
    hann = (1 - np.cos(2 * np.pi * np.arange(width) / width)) / 2
    spectrum = np.fft.rfft(residual(blocks) * hann, axis=-1)
    # 4-second transforms have 0.25-Hz spacing. Positive bins 2..16 are doubled.
    return float(
        (np.abs(spectrum[:, 2:17]) ** 2).sum(axis=1).mean()
        * 2
        / (width * (hann @ hann))
    )


def choose_windows(store, study, prefix):
    first_study = study == "EESM19"
    score_path = "scoring1_events.tsv" if first_study else "scoring_events.tsv"
    manual = table(store, study, prefix + score_path)
    t0 = float(manual[0]["onset"])
    key = "Scoring1" if first_study else "scoring_idx"
    epochs = [(float(row["onset"]), int(float(row[key]))) for row in manual]
    sleep = [time for time, label in epochs if label in (2, 3, 4, 5)]
    n2 = [time for time, label in epochs if label == 4]
    if first_study:
        review = table(store, study, prefix + "scoring2_events.tsv")
        agreed = sorted(
            float(row["onset"]) for row in review if float(row["Scoring2"]) == 4
        )

        def confirmed(t):
            j = bisect_right(agreed, t + 9 + 1e-6) - 1
            return j >= 0 and agreed[j] + 30 + 1e-6 >= t + 21

        n2 = list(filter(confirmed, n2))
    if not sleep:
        return t0, (0, 0), []
    lo, hi = min(sleep), max(sleep) + 30
    span = hi - lo
    bins = [
        [t + 9 for t in n2 if 3 * (t + 21 - lo) <= span + 3e-6],
        [t + 9 for t in n2 if 3 * (hi - (t + 9)) <= span + 3e-6],
    ]
    counts = tuple(len(b) for b in bins)
    times = []
    if min(counts) >= 8:
        for b in bins:
            times.extend(b[math.floor((i + 0.5) * len(b) / 8)] for i in range(8))
    return t0, counts, times


def match_clocks(store, study, prefix, origin, times):
    if study == "EESM19":
        return times, []

    def events(name):
        return table(store, study, prefix + name + "_events.tsv")

    p = [float(r["onset"]) / 250 for r in events("PSGtrigger")]
    e = [float(r["onset"]) / 250 for r in events("earEEGtrigger")]
    if min(len(e), len(p)) < 3 or len(e) != len(p):
        return None, []
    if any(b <= a for marks in (e, p) for a, b in zip(marks, marks[1:])):
        return None, []
    anchor = min(range(len(p)), key=lambda j: abs(p[j] - origin))
    if any(abs(marks[anchor] - origin) > 1 for marks in (e, p)):
        return None, []
    offset = e[anchor] - p[anchor]
    if any(abs((b - a) - offset) > 5 for a, b in zip(p, e)):
        return None, []
    if any(t < p[0] or t + 12 > p[-1] for t in times):
        return None, []
    mapped = []
    for t in times:
        center = t + 6
        j = bisect_right(p, center) - 1
        slope = (e[j + 1] - e[j]) / (p[j + 1] - p[j])
        mapped.append(e[j] + slope * (center - p[j]) - 6)
    bad = [
        (float(r["onset"]), float(r["onset"]) + float(r["duration"]))
        for r in events("earEEGRecordingFailures")
    ]
    return mapped, bad


def short_embedded(store, file, selected):
    reader = MatHeader(store, file)
    pos = 128
    while pos + 8 <= file["bytes"]:
        kind, _, _, end = reader.tag(pos)
        assert kind == 14
        _, _, _, dimensions = reader.tag(pos + 8)
        _, size, address, name_tag = reader.tag(dimensions)
        _, length, name, data_tag = reader.tag(name_tag)
        if reader.read(name, length) == b"data":
            width, samples = struct.unpack("<ii", reader.read(address, size))
            dtype, length, data, _ = reader.tag(data_tag)
            stride = width * {7: 4, 9: 8}[dtype]
            assert stride * samples == length
            if data + length <= file["bytes"]:
                return False
            assert all(
                data + math.floor(t * 250 + 0.5) * stride >= file["bytes"]
                for t in selected[8:]
            )
            return True
        pos = end
    raise ValueError("Missing embedded data matrix")


def check_night(store, job):
    study, subject, session = job
    prefix = f"{subject}/{session}/"
    t0, available, times = choose_windows(store, study, prefix)
    ear_times, drops = match_clocks(store, study, prefix, t0, times)
    report = {"available": available}
    if ear_times is None or not times:
        report["status"] = "alignment" if ear_times is None else "too_few_scored_N2"
        return report
    report["scheduled_windows"] = len(times)
    report["scheduled_drop_windows"] = sum(
        any(u < end and u + 12 > start for start, end in drops) for u in ear_times
    )

    def source(kind, channel_file):
        labels = [r["name"] for r in table(store, study, channel_file)]
        return Recording(store, study, prefix, kind, labels)

    if study == "EESM19":
        files = store.catalog[study]["files"]
        info = MatHeader(store, files[prefix + "PSG_eeg.set"]).fields()
        binary = files[prefix + "PSG_eeg.fdt"]
        expected_bytes = (
            int(info["pnts"]) * int(info["nbchan"]) * np.dtype("<f4").itemsize
        )
        if binary["bytes"] < expected_bytes:
            assert info["external_name"] == Path(binary["path"]).name
            store.block(binary, 0, 128)
            frame_bytes = int(info["nbchan"]) * 4
            assert all(
                math.floor(t * info["srate"] + 0.5) * frame_bytes >= binary["bytes"]
                for t in times[8:]
            )
            report["status"] = "incomplete_waveform"
            return report
        a = b = source("PSG", "acq-PSG_channels.tsv")
        ear_names = [["ELB", "ELT"], ["ERB", "ERT"]]
    else:
        files = store.catalog[study]["files"]
        if short_embedded(store, files[prefix + "PSG_eeg.set"], times):
            report["status"] = "incomplete_waveform"
            return report
        a = source("PSG", prefix + "PSG_channels.tsv")
        if short_embedded(store, files[prefix + "earEEG_eeg.set"], ear_times):
            report["status"] = "incomplete_waveform"
            return report
        b = source("earEEG", prefix + "earEEG_channels.tsv")
        ear_names = [["LB", "LT"], ["RB", "RT"]]
    starts = [
        (math.floor(t * a.fs + 0.5), math.floor(u * b.fs + 0.5))
        for t, u in zip(times, ear_times)
    ]
    signals = []
    for (i, j), u in zip(starts, ear_times):
        if any(u + 12 > begin and u < end for begin, end in drops):
            signals.append(None)
            continue
        scalp = a.segment(i)
        ear = scalp if a is b else b.segment(j)
        # Name-indexed traces keep reference and ear montages explicit.
        signals.append(
            (
                {
                    name: scalp[:, a.channels.index(name)]
                    for name in ("F3", "M2", "F4", "M1")
                },
                {
                    name: ear[:, b.channels.index(name)]
                    for side in ear_names
                    for name in side
                },
            )
        )

    def good(k, name):
        if signals[k] is None:
            return False
        x = signals[k][1][name]
        return bool(np.isfinite(x).all() and x.max() > x.min())

    chosen = [
        [
            n
            for n in side
            if all(sum(good(k, n) for k in range(j, j + 8)) >= 6 for j in (0, 8))
        ]
        for side in ear_names
    ]
    report.update(
        sample_starts=starts,
        ear_leads=chosen,
        drop_windows=sum(x is None for x in signals),
    )
    if not all(chosen):
        report["status"] = "no_stable_ear"
        return report
    bands = {}
    for k, signal in enumerate(signals):
        if signal is None:
            continue
        scalp, ear = signal
        means = [sum(ear[n] for n in side) / len(side) for side in chosen]
        bands[k] = [
            power_direct(means[0] - means[1], b.fs),
            power_direct(scalp["F3"] - scalp["M2"], a.fs),
            power_direct(scalp["F4"] - scalp["M1"], a.fs),
        ]
    for key, fields, step, minimum in (
        ("primary", 2, 1, 5),
        ("alternate", 2, 2, 3),
        ("frontal", 3, 1, 5),
    ):
        values = [
            [
                bands[k][:fields]
                for k in range(j, j + 8, step)
                if k in bands and np.isfinite(bands[k][:fields]).all()
            ]
            for j in (0, 8)
        ]
        counts = tuple(map(len, values))
        if key == "primary":
            report["paired_counts"] = counts
        report[key] = None
        if min(counts) >= minimum:
            early, late = (np.median(v, axis=0) for v in values)
            report[key] = [math.log2(y / x) for x, y in zip(early, late)]
    report["status"] = (
        "accepted" if report["primary"] is not None else "insufficient_paired_signal"
    )
    return report


def features_digest(records):
    rows = []
    for key, r in sorted(records.items()):
        powers = []
        for name in ("primary", "alternate", "frontal"):
            change = r.get(name)
            powers.append([round(x, 6) for x in change] if change is not None else None)
        rows.append(
            [
                key,
                r["status"],
                r["available"],
                r.get("sample_starts"),
                r.get("ear_leads"),
                r.get("paired_counts"),
                powers,
            ]
        )
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def direct_model(records, field, reference):
    train, test = [], []
    for study, out in (("EESM19", train), ("EESM23", test)):
        by_person = defaultdict(list)
        for key, r in sorted(records.items()):
            dataset, person, _ = key.split("/")
            value = r.get(field)
            if dataset == study and value is not None:
                by_person[person].append((value[0], value[reference]))
        out.extend(by_person.values())
    if min(len(train), len(test)) < 2:
        return {
            "estimable": False,
            "train_people": len(train),
            "test_people": len(test),
            "train_nights": sum(map(len, train)),
            "test_nights": sum(map(len, test)),
        }

    def expand(group):
        x, y, w, p = [], [], [], []
        for person, night in enumerate(group):
            for v, s in night:
                x.append(v)
                y.append(s)
                w.append(1 / len(night))
                p.append(person)
        return (
            np.column_stack([np.ones(len(x)), x]),
            np.asarray(y),
            np.asarray(w),
            np.asarray(p),
        )

    X, y, w, p = expand(train)
    Z, t, v, q = expand(test)

    def fit_and_score(train_counts, test_counts):
        f = w * train_counts[p]
        g = v * test_counts[q]
        mean = np.average(y, weights=f)
        root = np.sqrt(f)
        if (
            np.average((X[:, 1] - np.average(X[:, 1], weights=f)) ** 2, weights=f)
            > 1e-12
        ):
            coef = np.linalg.lstsq(X * root[:, None], y * root, rcond=None)[0]
        else:
            coef = np.array([mean, 0.0])
        baseline = np.sqrt(np.average((t - mean) ** 2, weights=g))
        model = np.sqrt(np.average((t - Z @ coef) ** 2, weights=g))
        return mean, coef, baseline, model

    mean, coef, base, model = fit_and_score(np.ones(len(train)), np.ones(len(test)))
    rng = np.random.default_rng(10044)
    draws = [rng.integers(n, size=(10000, n)) for n in (len(train), len(test))]
    gains = []
    for i, j in zip(*draws):
        *_, a, b = fit_and_score(
            np.bincount(i, minlength=len(train)), np.bincount(j, minlength=len(test))
        )
        gains.append(a - b)
    return {
        "estimable": True,
        "train_people": len(train),
        "test_people": len(test),
        "train_nights": len(y),
        "test_nights": len(t),
        "training_mean_scalp": mean,
        "intercept": coef[0],
        "slope": coef[1],
        "heldout_fixed_mean_rmse": base,
        "heldout_calibrated_rmse": model,
        "heldout_rmse_reduction": base - model,
        "refitted_participant_bootstrap95": np.percentile(gains, [2.5, 97.5]),
        "heldout_uncalibrated_rmse": np.sqrt(np.average((Z[:, 1] - t) ** 2, weights=v)),
        "heldout_uncalibrated_bias_ear_minus_scalp": np.average(Z[:, 1] - t, weights=v),
        "heldout_calibrated_bias_predicted_minus_scalp": np.average(
            Z @ coef - t, weights=v
        ),
        "heldout_direction_agreement": np.average(
            np.sign(t) == np.sign(Z[:, 1]), weights=v
        ),
        "heldout_always_decline_accuracy": np.average(t < 0, weights=v),
        "heldout_median_person_geometric_late_early_ratio": np.exp2(
            np.median([np.mean(r, axis=0) for r in test], axis=0)
        ),
    }


def check_timing(store, records, expected):
    grouped_errors = defaultdict(list)
    for key, record in records.items():
        study, person, session = key.split("/")
        if study != "EESM23":
            continue
        prefix = f"{person}/{session}/"
        raw = [
            table(store, study, prefix + device + "trigger_events.tsv")
            for device in ("PSG", "earEEG")
        ]
        x, y = [np.array([float(row["onset"]) / 250 for row in rows]) for rows in raw]
        if (
            len(x) != len(y)
            or len(x) < 3
            or not all(np.all(np.diff(z) > 0) for z in (x, y))
        ):
            continue
        errors = [
            abs(y[j] - np.interp(x[j], np.delete(x, j), np.delete(y, j)))
            for j in range(1, len(x) - 1)
        ]
        grouped_errors["all_matched_nights"].append(errors)
        if record["status"] != "alignment":
            grouped_errors["passed_primary_alignment"].append(errors)
    assert set(grouped_errors) == set(expected)
    for name, days in grouped_errors.items():
        ref = expected[name]
        maxima = np.array([max(day) for day in days])
        assert ref["nights"] == len(days)
        assert ref["interior_landmarks"] == sum(map(len, days))
        assert ref["nights_exceeding_nine_seconds"] == sum(maxima > 9)
        np.testing.assert_allclose(
            [
                ref["median_nightly_maximum_absolute_seconds"],
                ref["largest_absolute_seconds"],
            ],
            [np.median(maxima), maxima.max()],
            rtol=0,
            atol=1e-9,
        )


def check_frozen_training(records, reference):
    training = {k: r for k, r in records.items() if k.startswith("EESM19/")}
    digest = features_digest(training)
    assert (
        len(training) == reference["screened_nights"]
        and digest == reference["training_features_sha256_at_1e_6"]
    )
    for name, field, column in (
        ("primary_F3_M2", "primary", 1),
        ("alternating_F3_M2", "alternate", 1),
        ("common_support_F4_M1", "frontal", 2),
    ):
        groups = defaultdict(list)
        for key, night in training.items():
            value = night.get(field)
            if value is not None:
                groups[key.split("/")[1]].append((value[0], value[column]))
        target = reference["calibrations"][name]
        assert (
            len(groups) == target["people"]
            and sum(map(len, groups.values())) == target["nights"]
        )
        if len(groups) < 2:
            continue
        x, y = np.array([row for group in groups.values() for row in group]).T
        weight = np.array([1 / len(group) for group in groups.values() for _ in group])
        root = np.sqrt(weight)
        mean = np.average(y, weights=weight)
        if np.average((x - np.average(x, weights=weight)) ** 2, weights=weight) > 1e-12:
            intercept, slope = np.linalg.lstsq(
                np.column_stack((root, x * root)), y * root, rcond=None
            )[0]
        else:
            intercept, slope = mean, 0.0
        np.testing.assert_allclose(
            [mean, intercept, slope],
            [target["training_mean_scalp"], target["intercept"], target["slope"]],
            atol=1e-9,
            rtol=0,
        )
    return digest


def main():
    if not __debug__:
        raise SystemExit("Verification requires Python assertions enabled.")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--result", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument(
        "--training-only",
        action="store_true",
        help="Check the calibration result without reading held-out nights.",
    )
    args = ap.parse_args()
    manifest = json.loads((HERE / "fragments.json").read_text())
    store = Store(args.cache, manifest)
    ref = json.loads(args.result.read_text())
    studies = ("EESM19",) if args.training_only else ("EESM19", "EESM23")
    jobs = [
        (c, p, f"ses-{n:03d}")
        for c in studies
        for p in store.catalog[c]["subjects"]
        for n in (1, 2)
    ]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        records = dict(
            zip(
                ("/".join(j) for j in jobs),
                pool.map(lambda j: check_night(store, j), jobs),
            )
        )
    if args.training_only:
        ids = {v["sha256"] for v in store.catalog["EESM19"]["files"].values()}
        assert store.used == {
            k: v for k, v in manifest.items() if k.split("/")[0] in ids
        }
        fingerprint = check_frozen_training(records, ref)
        checked = {
            "nights_checked": len(records),
            "fragment_hashes_checked": len(store.used),
            "training_features_sha256_at_1e_6": fingerprint,
            "calibrations_checked": len(ref["calibrations"]),
        }
        args.output.write_text(json.dumps(checked, indent=2, sort_keys=True) + "\n")
        return
    check_reference_headers(store)
    assert store.used == manifest
    check_timing(store, records, ref["supplementary_withheld_trigger_errors"])
    check_frozen_training(records, json.loads((HERE / "calibration.json").read_text()))
    digest = features_digest(records)
    assert digest == ref["night_feature_sha256_at_1e_6"], (
        "Night selection or independently computed powers differ"
    )
    for c, flow in ref["flow"].items():
        members = [r for k, r in records.items() if k.startswith(c + "/")]
        assert Counter(r["status"] for r in members) == flow["night_status"]
        assert (
            sum(r.get("scheduled_windows", 0) for r in members)
            == flow["scheduled_windows_after_clock_gate"]
        )
        assert (
            sum(r.get("scheduled_drop_windows", 0) for r in members)
            == flow["scheduled_windows_overlapping_logged_ear_failures"]
        )
        assert (
            sum(r.get("drop_windows", 0) for r in members)
            == flow["windows_overlapping_ear_failures"]
        )
        accepted = [r for r in members if r["status"] == "accepted"]
        assert [sum(r["paired_counts"][j] for r in accepted) for j in (0, 1)] == flow[
            "accepted_joint_windows_by_third"
        ]
    fits = 0
    for name, field, j in (
        ("primary", "primary", 1),
        ("alternating_ranks", "alternate", 1),
        ("ear_against_F4_M1_on_three_derivation_support", "frontal", 2),
    ):
        checked = direct_model(records, field, j)
        for k, v in checked.items():
            np.testing.assert_allclose(
                v, ref[name][k], rtol=0, atol=1e-8, err_msg=f"{name}/{k}"
            )
        fits += int(checked["estimable"])
    by_person = defaultdict(list)
    for k, r in records.items():
        study, person, _ = k.split("/")
        if study == "EESM23" and r.get("frontal") is not None:
            _, left, right = r["frontal"]
            by_person[person].append((right - left) ** 2)
    if by_person:
        value = np.sqrt(np.mean([np.mean(v) for v in by_person.values()]))
        np.testing.assert_allclose(
            value,
            ref["frontal_comparison"]["F4_M1_vs_F3_M2_uncalibrated_rmse"],
            atol=1e-8,
            rtol=0,
        )
    output = {
        "nights_checked": len(records),
        "fragment_hashes_checked": len(manifest),
        "recording_layouts_checked_with_scipy_loadmat": 3,
        "withheld_trigger_landmarks_checked": ref[
            "supplementary_withheld_trigger_errors"
        ]["all_matched_nights"]["interior_landmarks"],
        "matching_feature_sha256_at_1e_6": digest,
        "estimable_models_verified": fits,
        "participant_bootstrap_refits_checked": 10000 * fits,
        "model_tolerance_absolute": 1e-8,
        "shared_component": "Both implementations use the same versioned byte reader. They reconstruct scoring, alignment, spectra and regression independently. SciPy also checks the three representative header layouts.",
    }
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
