"""Independent SQL selection, timestamp parsing, filter implementation and inference."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from zipfile import ZipFile

import numpy as np
from scipy.signal import bilinear_zpk, buttap, lp2bp_zpk, sosfilt, sosfilt_zi, zpk2sos
from scipy.stats import beta

HERE = Path(__file__).resolve().parent


def close(a, b):
    np.testing.assert_allclose(a, b, atol=1e-7, rtol=0)


def value(x):
    try:
        f = float(x)
        return f if math.isfinite(f) else None
    except (ValueError, TypeError):
        return None


def source_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def database(cache):
    con = sqlite3.connect(":memory:")
    con.executescript("""
    CREATE TABLE subject(person PRIMARY KEY, offL,offR,onL,onR,days,med,dbs);
    CREATE TABLE hour(person, k, day, clock, visit, kinetic, tremor, worn, lf, rf,
                      PRIMARY KEY(person,k));
    """)
    manifest = json.loads((HERE / "members.json").read_text())
    people = sorted(manifest, key=lambda s: int(s.split("-")[-1]))
    for person in people:
        folder = cache / person
        for name, digest in manifest[person].items():
            if hashlib.sha256((folder / name).read_bytes()).hexdigest() != digest:
                raise ValueError("Pinned source member mismatch")
        exams = {}
        for state in ("OFF", "ON"):
            path = folder / f"{person}_UPDRS_{state}.csv"
            exams[state] = source_rows(path)[0] if path.name in manifest[person] else {}
        fields = [
            value(exams[state].get(col))
            for state in ("OFF", "ON")
            for col in ("Item3c_TremorAtRestLeftArm", "Item3b_TremorAtRestRightArm")
        ]
        fields += [
            value(exams["OFF"].get(col))
            for col in ("DaysSinceExamination", "MedicationState", "DBSState")
        ]
        con.execute("INSERT INTO subject VALUES (?,?,?,?,?,?,?,?)", [person, *fields])
        rec = []
        for row in source_rows(folder / f"{person}_symptomdiary.csv"):
            day = int(row["Day"].split()[0])
            clock = int(row["Time"].split()[0])
            rec.append(
                (
                    person,
                    day * 24 + clock,
                    day,
                    clock,
                    row["Visit"].lower(),
                    row["Kinesia"],
                    value(row["TremorScore"]),
                    row["WearableDataAvailability"],
                    row["WearableDataLeftZIP"],
                    row["WearableDataRightZIP"],
                )
            )
        con.executemany("INSERT INTO hour VALUES(?,?,?,?,?,?,?,?,?,?)", rec)
    con.executescript("""
    CREATE VIEW available AS
      SELECT h.* FROM hour h JOIN subject s USING(person)
      WHERE s.offL IN (0,1,2,3,4) AND s.offR IN (0,1,2,3,4) AND s.offL != s.offR
        AND h.kinetic IN ('Severe Akinesia','Discomforting Akinesia','Slight Akinesia','Good Kinesia',
                          'Slight Dyskinesia','Discomforting Dyskinesia','Severe Dyskinesia')
        AND h.visit IN ('mixed','outpatient','inpatient') AND h.tremor IN (0,1,2)
        AND h.worn='Wearable Worn' AND h.lf LIKE '%.zip' AND h.rf LIKE '%.zip';
    CREATE TABLE primary_hours AS
      WITH ranked AS (SELECT *,row_number() OVER (PARTITION BY person ORDER BY k) AS pos,
                      count(*) OVER (PARTITION BY person) AS n FROM available WHERE tremor>0)
      SELECT person,k,(pos=(n+1)/2) AS middle FROM ranked WHERE pos IN (1,(n+1)/2,n);
    CREATE TABLE pairs AS
      WITH matched AS (SELECT y.person,y.k AS yes,n.k AS no,
          row_number() OVER(PARTITION BY y.person ORDER BY abs(y.day-n.day),min(y.k,n.k),y.k) AS rank
        FROM available y JOIN available n USING(person,clock,visit,kinetic)
        WHERE y.tremor>0 AND n.tremor=0)
      SELECT person,yes,no FROM matched WHERE rank=1;
    CREATE VIEW chosen AS SELECT person,k FROM primary_hours UNION SELECT person,yes FROM pairs
                          UNION SELECT person,no FROM pairs;
    """)
    rows = con.execute(
        "SELECT person,k,clock,lf,rf FROM chosen JOIN hour USING(person,k)"
    ).fetchall()
    for person in people:
        waves = {
            name
            for subject, _, _, left, right in rows
            if subject == person
            for name in (left, right)
        }
        if waves != {name for name in manifest[person] if name.endswith(".zip")}:
            raise AssertionError("Independent hour selection differs from pinned files")
    return con, people, rows


def analog_filter(band):
    z, p, gain = buttap(4)
    a, b = 200 * np.tan(np.pi * np.asarray(band) / 100)
    zp = lp2bp_zpk(z, p, gain, wo=np.sqrt(a * b), bw=b - a)
    return zpk2sos(*bilinear_zpk(*zp, fs=100))


FILTERS = [analog_filter(band) for band in ((4, 8), (0.1, 3))]


def forward_backward(samples, sos):
    edge = 3 * (2 * len(sos) + 1)
    reflected = np.vstack(
        (
            2 * samples[0] - samples[1 : edge + 1][::-1],
            samples,
            2 * samples[-1] - samples[-edge - 1 : -1][::-1],
        )
    )
    zi = sosfilt_zi(sos)[:, :, None]
    forward, _ = sosfilt(sos, reflected, axis=0, zi=zi * reflected[0])
    back, _ = sosfilt(sos, forward[::-1], axis=0, zi=zi * forward[-1])
    return back[::-1][edge:-edge]


def windows(path, end_hour):
    dtype = [("time", "S12"), ("x", "f8"), ("y", "f8"), ("z", "f8")]
    with ZipFile(path) as z, z.open(z.namelist()[0]) as f:
        raw = np.loadtxt(f, dtype=dtype, delimiter=";", skiprows=1, usecols=(0, 1, 2, 3))
    clock_dtype = [
        ("h", "S2"),
        ("colon1", "S1"),
        ("m", "S2"),
        ("colon2", "S1"),
        ("s", "S2"),
        ("point", "S1"),
        ("ms", "S3"),
    ]
    t = np.ascontiguousarray(raw["time"]).view(clock_dtype)
    stamp = ((t["h"].astype(int) * 60 + t["m"].astype(int)) * 60 + t["s"].astype(int)) * 1000 + t[
        "ms"
    ].astype(int)
    elapsed = stamp - (end_hour - 1) * 3_600_000
    elapsed[elapsed < 0] += 86_400_000
    inside = (elapsed >= 1) & (elapsed <= 3_600_000)
    elapsed = elapsed[inside]
    if np.any(elapsed % 10) or np.any(np.diff(elapsed) <= 0):
        return {}
    vals = np.stack([raw["x"][inside], raw["y"][inside], raw["z"][inside]], axis=1)
    finite = np.isfinite(vals).all(axis=1)
    vals = vals[finite]
    ticks = elapsed[finite] // 10
    lengths = np.r_[0, np.flatnonzero(np.diff(ticks) > 1) + 1, len(ticks)]
    result = {}
    for lo, hi in zip(lengths, lengths[1:]):
        if hi - lo < 30000:
            continue
        starts = [
            m for m in range(56) if 6000 * m + 1 >= ticks[lo] and 6000 * m + 30000 <= ticks[hi - 1]
        ]
        amplitudes = [np.linalg.norm(forward_backward(vals[lo:hi], s), axis=1) for s in FILTERS]
        for minute in starts:
            offset = 6000 * minute + 1 - ticks[lo]
            result[minute] = [a[offset : offset + 30000].mean() for a in amplitudes]
    return result


def pair_measure(cache, row):
    person, k, clock, left, right = row
    left_windows, right_windows = [windows(cache / person / f, clock) for f in (left, right)]
    common = sorted(left_windows.keys() & right_windows.keys())
    ratio = None
    if len(common) >= 50:
        left_median = np.percentile([left_windows[m] for m in common], 50, axis=0)
        right_median = np.percentile([right_windows[m] for m in common], 50, axis=0)
        if np.all(left_median > 0) and np.all(right_median > 0):
            ratio = (np.log(right_median) - np.log(left_median)) / np.log(2)
    return ((person, k), (len(common), ratio))


def verify_summary(expected, values):
    a = np.asarray(values)
    assert len(a) == expected["participants"]
    if not len(a):
        return
    pos = int(np.count_nonzero(a > 0))
    t = int(np.count_nonzero(a != 0))
    assert (pos, len(a) - t) == (expected["positive"], expected["ties"])
    if t:
        ci = [
            beta.ppf(0.025, pos, t - pos + 1) if pos else 0,
            beta.ppf(0.975, pos + 1, t - pos) if pos < t else 1,
        ]
        close(expected["positive_fraction"], pos / t)
        close(expected["exact95_fraction"], ci)
    ids = np.random.default_rng(10044).integers(len(a), size=(10000, len(a)))
    sim = np.percentile(np.percentile(a[ids], 50, axis=1), [2.5, 97.5])
    central = np.percentile(a, 50)
    close([expected["median_log2"], expected["median_fold"]], [central, 2**central])
    close(expected["bootstrap95_median_log2"], sim)
    close(expected["bootstrap95_median_fold"], 2**sim)


def verify_pair(expected, a, b):
    signs = [(int(x > 0), int(y > 0)) for x, y in zip(a, b) if x != 0 and y != 0]
    count = Counter(signs)
    assert expected["participants"] == len(signs)
    close(
        [expected[k] for k in ("first_only", "second_only", "both_positive", "both_negative")],
        [count[key] for key in ((1, 0), (0, 1), (1, 1), (0, 0))],
    )
    d = np.array([x - y for x, y in signs])
    ids = np.random.default_rng(10044).integers(len(d), size=(10000, len(d)))
    close(expected["difference_fraction"], d.mean())
    close(expected["bootstrap95_difference"], np.percentile(np.mean(d[ids], axis=1), [2.5, 97.5]))


def verify(cache, result, workers):
    assert result["bootstrap"] == {"draws": 10000, "seed": 10044, "unit": "participant"}
    con, people, records = database(cache)
    with ThreadPoolExecutor(workers) as pool:
        measurements = dict(pool.map(lambda row: pair_measure(cache, row), records))
    quantized = []
    for person in people:
        for _, k in sorted(key for key in measurements if key[0] == person):
            n, arr = measurements[person, k]
            quantized.append(
                [person, k, n, None if arr is None else np.rint(arr * 1e6).astype(int).tolist()]
            )
    actual_digest = hashlib.sha256(
        json.dumps(quantized, separators=(",", ":")).encode()
    ).hexdigest()
    assert actual_digest == result["quality"]["feature_sha256_micro_log2"]
    histogram = Counter(str(n) for n, _ in measurements.values())
    assert dict(histogram) == result["quality"]["aligned_windows_histogram"]

    high, low, mid, norm, explicit, recent, days = [], [], [], [], [], [], []
    by_side = {"left": [], "right": []}
    yes, no, movement_change = [], [], []
    on_categories, use, settings, flow = Counter(), Counter(), Counter(), Counter()
    flow["participants_in_archive"] = len(people)
    flow["distinct_bilateral_hours_read"] = len(records)
    for person in people:
        left, right, on_left, on_right, exam_days, med, dbs = con.execute(
            "SELECT offL,offR,onL,onR,days,med,dbs FROM subject WHERE person=?", (person,)
        ).fetchone()
        if left not in range(5) or right not in range(5):
            flow["no_valid_off_arm_pair"] += 1
            continue
        if left == right:
            flow["equal_off_arm_grades"] += 1
            continue
        flow["unequal_off_arm_grades"] += 1
        side = 1 if right > left else -1
        main = con.execute(
            "SELECT k,middle,visit FROM primary_hours JOIN hour USING(person,k) "
            "WHERE person=? ORDER BY k",
            (person,),
        ).fetchall()
        if not main:
            flow["no_eligible_diary_tremor_hour"] += 1
            continue
        flow["eligible_positive_participant"] += 1
        flow["selected_primary_hours"] += len(main)
        good = []
        for k, m, v in main:
            arr = measurements[person, k][1]
            if arr is not None:
                good.append(arr * side)
                settings[v] += 1
                if m:
                    mid.append(arr[0] * side)
        if good:
            flow["valid_primary_hours"] += len(good)
            flow["primary_after_qc"] += 1
            use[str(len(good))] += 1
            h, g = np.percentile(good, 50, axis=0)
            high.append(h)
            low.append(g)
            by_side["right" if right > left else "left"].append(h)
            norm.append(np.median([x - y for x, y in good]))
            if med == 0 and dbs == 0:
                explicit.append(h)
            if exam_days is not None:
                days.append(abs(exam_days))
                if abs(exam_days) <= 180:
                    recent.append(h)
            if on_left not in range(5) or on_right not in range(5):
                on_categories["missing"] += 1
            elif on_left == on_right:
                on_categories["tied"] += 1
            elif np.sign(on_right - on_left) == side:
                on_categories["same_side"] += 1
            else:
                on_categories["opposite_side"] += 1
        pair = con.execute("SELECT yes,no FROM pairs WHERE person=?", (person,)).fetchone()
        if pair:
            flow["matched_before_waveform_qc"] += 1
            up, down = (measurements[person, k][1] for k in pair)
            if up is not None and down is not None:
                yes.append(side * up[0])
                no.append(side * down[0])
                movement_change.append(side * (up[1] - down[1]))
    flow["matched_after_qc"] = len(yes)
    assert dict(flow) == result["flow"]
    assert result["quality"]["usable_primary_hours_per_participant"] == dict(use)
    assert result["quality"]["valid_primary_hours_by_setting"] == dict(settings)
    ref = result["reference"]
    assert dict(on_categories) == ref["separate_on_exam"]
    for key in by_side:
        assert len(by_side[key]) == ref[key + "_worse"]
    assert ref["majority_side_correct"] == max(map(len, by_side.values()))
    close(
        [ref["absolute_exam_days"][k] for k in ("known", "min", "median", "max")],
        [len(days), min(days), np.median(days), max(days)],
    )
    primary, matched, sens = result["primary"], result["matched"], result["sensitivities"]
    for expected, values in [
        (primary["tremor_band"], high),
        (primary["general_movement"], low),
        (matched["tremor_hour"], yes),
        (matched["no_tremor_hour"], no),
        (matched["change_in_log_ratio"], np.subtract(yes, no)),
        (matched["general_movement_change"], movement_change),
        (sens["activity_normalized"], norm),
        (sens["middle_hour_only"], mid),
        (sens["explicit_med_off_and_dbs_off"], explicit),
        (sens["within_180_days"], recent),
    ]:
        verify_summary(expected, values)
    for key, values in by_side.items():
        verify_summary(primary["by_clinical_side"][key], values)
    verify_pair(primary["tremor_minus_movement_accuracy"], high, low)
    verify_pair(matched["concordance_change"], yes, no)
    print(
        f"Verified pinned members from {len(people)} archives, {len(records)} bilateral hours, "
        f"{len(high)} participant decisions, {len(yes)} matched pairs and all reported intervals."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--result", type=Path, default=HERE / "result.json")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    verify(args.cache, json.loads(args.result.read_text()), args.workers)
