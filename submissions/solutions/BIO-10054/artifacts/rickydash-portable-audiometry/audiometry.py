"""Compare two portable hearing tests per ear to the four-frequency manual audiogram."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, stdev
from urllib.request import urlopen

import numpy as np
from openpyxl import load_workbook
from scipy.stats import binomtest

FREQ = (500, 1000, 2000, 4000)
SIDES = ("dxt", "sin")
# Conservative lower maximum across the two calibrations in slider Table 1.
MAX_DB = {250: 96.1, 500: 100.6, 1000: 101.4, 2000: 99.8, 4000: 98.5, 8000: 87.5}
SEED = 10054
DRAWS = 9999


@dataclass(frozen=True)
class Ear:
    person: str
    side: str
    manual: float
    first: float | None
    repeat: float | None


def fetch_and_check(folder, fetch):
    manifest = json.loads(Path(__file__).with_name("repro.json").read_text())
    folder.mkdir(parents=True, exist_ok=True)
    for src in manifest["datasets"]:
        path = folder / src["name"]
        if fetch and not path.exists():
            with urlopen(src["url"], timeout=40) as response:
                payload = response.read()
            if sha256(payload).hexdigest() != src["sha256"]:
                raise ValueError("Download checksum mismatch for " + path.name)
            path.write_bytes(payload)
        if sha256(path.read_bytes()).hexdigest() != src["sha256"]:
            raise ValueError("Source checksum mismatch for " + path.name)


def sheet(path, name):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        records = iter(workbook[name].values)
        columns = next(records)
        return [dict(zip(columns, row)) for row in records]
    finally:
        workbook.close()


def db(value):
    if value in (None, "", "#N/A"):
        return None
    return float(value)


def average(row, columns):
    values = [db(row.get(c)) for c in columns]
    return None if None in values else mean(values)


def app_ears(folder):
    rows = sheet(folder / "plos.xlsx", "Sheet2")
    visits = {}
    for key in ("baseline_arm_1", "visit_1_arm_1"):
        records = [r for r in rows if r["redcap_event_name"] == key]
        visits[key] = {r["ID"]: r for r in records}
        if len(visits[key]) != len(records):
            raise ValueError("Duplicate participant visit")
    if not visits["visit_1_arm_1"].keys() <= visits["baseline_arm_1"].keys():
        raise ValueError("Unmatched repeat participant")
    devices = {"R-App": [], "AMTAS": []}
    for key, first in visits["baseline_arm_1"].items():
        second = visits["visit_1_arm_1"].get(key, {})
        for side in SIDES:
            manual = average(first, [f"gold_{f}_{side}" for f in FREQ])
            assert manual is not None
            for label, prefix in (("R-App", "app"), ("AMTAS", "pc")):
                cols = [f"{prefix}_{f}_{side}" for f in FREQ]
                devices[label].append(
                    Ear(str(key), side, manual, average(first, cols), average(second, cols))
                )
    return devices


def slider_ears(folder):
    records = [r for r in sheet(folder / "slider.xlsx", "Data") if r["id"] is not None]
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("Duplicate slider participant key")
    ears, table, capped = [], {}, 0
    for r in records:
        for side in SIDES:
            levels = []
            for method in ("man", "sf", "sf_re"):
                vals = [db(r[f"{side}_{f}_{method}"]) for f in FREQ]
                if method != "man":
                    for i, f in enumerate(FREQ):
                        if vals[i] is not None and vals[i] >= MAX_DB[f] - 5:
                            vals[i] = None
                            capped += 1
                levels.append(None if None in vals else mean(vals))
            assert levels[0] is not None
            ears.append(Ear(str(r["id"]), side, *levels))
    for f in (250, 500, 1000, 2000, 4000, 8000):
        signed = []
        for r in records:
            for side in SIDES:
                device = db(r[f"{side}_{f}_sf"])
                manual = db(r[f"{side}_{f}_man"])
                if device is not None and manual is not None and device < MAX_DB[f] - 5:
                    signed.append(device - manual)
        absolute = [abs(v) for v in signed]
        table[str(f)] = dict(
            n=len(signed),
            mean_slider_minus_manual=mean(signed),
            sd_signed=stdev(signed),
            mean_absolute=mean(absolute),
            sd_absolute=stdev(absolute),
        )
    return ears, table, capped


def grade(pta):
    return sum(pta > cutoff for cutoff in (25, 40, 60))


def plos_table2(devices):
    common = []
    for phone, pc in zip(devices["R-App"], devices["AMTAS"], strict=True):
        assert (phone.person, phone.side, phone.manual) == (pc.person, pc.side, pc.manual)
        if phone.first is not None and pc.first is not None:
            common.append((phone.manual, phone.first, pc.first))
    grades, paired = {}, {}
    for i, name in enumerate(("manual", "R-App", "AMTAS")):
        grades[name] = [sum(grade(v[i]) == c for v in common) for c in range(4)]
        if i:
            paired[name] = [
                [
                    sum((row[0] > 25) == bool(m) and (row[i] > 25) == bool(d) for row in common)
                    for d in range(2)
                ]
                for m in range(2)
            ]
    return dict(n=len(common), grades=grades, manual_by_device_2x2=paired)


def exact_cluster_bootstrap(pairs):
    # Convolve participant contributions (manual-positive ears, persistent misses).
    multiplicity = Counter(pairs)
    mass = np.ones((1, 1))
    n = len(pairs)
    for _ in range(n):
        x, y = mass.shape
        after = np.zeros((x + 2, y + 2))
        for (d, m), count in multiplicity.items():
            after[d : d + x, m : m + y] += mass * (count / n)
        mass = after
    law = defaultdict(float)
    for d, m in zip(*np.nonzero(mass)):
        if d:
            law[Fraction(int(m), int(d))] += mass[d, m]
    cutoffs = [0.025 * sum(law.values()), 0.975 * sum(law.values())]
    result, cdf = [], 0.0
    for value, probability in sorted(law.items()):
        cdf += probability
        while len(result) < 2 and cdf >= cutoffs[len(result)]:
            result.append(100 * float(value))
    assert len(result) == 2 and abs(mass.sum() - 1) < 1e-10
    return result


def bootstrap(pairs):
    draws = np.random.default_rng(SEED).integers(0, len(pairs), size=(DRAWS, len(pairs)))
    totals = np.asarray(pairs)[draws].sum(axis=1)
    counts = totals[totals[:, 0] > 0]
    values = 100 * counts[:, 1] / counts[:, 0]
    return dict(
        percentile_95_percent=np.quantile(values, [0.025, 0.975]).tolist(),
        valid_draws=len(counts),
        exact_resampling_95_percent=exact_cluster_bootstrap(pairs),
    )


def flag_summary(ears):
    both = [r for r in ears if r.first is not None and r.repeat is not None]
    cells = Counter((int(r.manual > 25), int(r.first > 25), int(r.repeat > 25)) for r in both)
    person = defaultdict(lambda: [0, 0])
    for r in both:
        v = person[r.person]
        v[0] += int(r.manual > 25)
        v[1] += int(r.manual > 25 and max(r.first, r.repeat) <= 25)
    pairs = list(map(tuple, person.values()))
    positive = [r for r in both if r.manual > 25]
    missed = [r for r in positive if max(r.first, r.repeat) <= 25]
    pplus = sum(c > 0 for c, _ in pairs)
    pmiss = sum(m > 0 for _, m in pairs)
    pci = binomtest(pmiss, pplus).proportion_ci(0.95)
    all_positive = [r for r in ears if r.manual > 25]
    possible_missed = sum(all(v is None or v <= 25 for v in (r.first, r.repeat)) for r in all_positive)
    near = [r for r in positive if r.manual <= 30]
    agreements = sum((r.first > 25) == (r.repeat > 25) for r in both)
    return dict(
        manual_ears=len(ears),
        manual_positive_ears=len(all_positive),
        complete_ears=len(both),
        all_measured_people=len(set(r.person for r in ears)),
        complete_people=len(pairs),
        first_complete_ears=sum(r.first is not None for r in ears),
        repeat_complete_ears=sum(r.repeat is not None for r in ears),
        cells=[[[cells[m, f, t] for t in (0, 1)] for f in (0, 1)] for m in (0, 1)],
        same_category_ears=agreements,
        same_category_percent=100 * agreements / len(both),
        persistent_miss=dict(
            ears=len(missed),
            manual_positive_complete=len(positive),
            percent=100 * len(missed) / len(positive),
            **bootstrap(pairs),
        ),
        manual_positive_people=pplus,
        people_with_persistent_miss=pmiss,
        person_rate_exact_95_percent=[100 * pci.low, 100 * pci.high],
        first_sensitivity_percent=100 * sum(r.first > 25 for r in positive) / len(positive),
        repeat_sensitivity_percent=100 * sum(r.repeat > 25 for r in positive) / len(positive),
        first_specificity_percent=100 * (cells[0, 0, 0] + cells[0, 0, 1]) / (len(both) - len(positive)),
        either_test_specificity_percent=100 * cells[0, 0, 0] / (len(both) - len(positive)),
        near_boundary_25_to_30=[sum(r.manual <= 30 for r in missed), len(near)],
        above_30=[sum(r.manual > 30 for r in missed), len(positive) - len(near)],
        persistent_miss_count_bounds_all_manual_positive=[len(missed), possible_missed],
        mean_first_minus_manual_db=mean(r.first - r.manual for r in both),
        mean_repeat_minus_manual_db=mean(r.repeat - r.manual for r in both),
    )


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(v) for v in value]
    return round(value, 8) if isinstance(value, float) else value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    fetch_and_check(args.source_dir, args.fetch)
    devices = app_ears(args.source_dir)
    table2 = plos_table2(devices)
    devices["fine slider"], table3, capped = slider_ears(args.source_dir)
    result = dict(
        by_device={name: flag_summary(ears) for name, ears in devices.items()},
        plos_table2=table2,
        slider_table3=table3,
        slider_PTA_components_censored=capped,
    )
    args.out.write_text(json.dumps(rounded(result), indent=2, sort_keys=True) + "\n")
