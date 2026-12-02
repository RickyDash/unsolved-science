"""Independent workbook XML, exact integer resampling and original-paper checks."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import posixpath
import re
from statistics import mean, stdev
import subprocess
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from scipy.stats import binom

PAPER = (
    "https://findresearcher.sdu.dk/ws/portalfiles/portal/270087397/"
    "Development_and_evaluation_of_a_novel_user-operated_slider-based_audiometry_method.pdf"
)
FREQUENCIES = (500, 1000, 2000, 4000)
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def xml_records(file, sheet):
    with ZipFile(file) as z:
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            strings = [
                "".join(t.text or "" for t in el.iter(S + "t"))
                for el in ET.fromstring(z.read("xl/sharedStrings.xml"))
            ]
        book = ET.fromstring(z.read("xl/workbook.xml"))
        part = next(e for e in book.iter(S + "sheet") if e.get("name") == sheet)
        rid = part.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        rel = next(e for e in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")) if e.get("Id") == rid)
        path = posixpath.normpath(posixpath.join("xl", rel.get("Target"))).lstrip("/")
        data = []
        for row in ET.fromstring(z.read(path)).iter(S + "row"):
            cols = {}
            for cell in row.findall(S + "c"):
                col = re.match(r"[A-Z]+", cell.get("r")).group(0)
                value = cell.findtext(S + "v")
                if cell.get("t") == "s":
                    value = strings[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(t.text or "" for t in cell.iter(S + "t"))
                cols[col] = value
            data.append(cols)
    names = data[0]
    return [{names[c]: v for c, v in row.items() if c in names} for row in data[1:]]


def integer(value):
    if value in (None, "", "#N/A"):
        return None
    q = Fraction(value.strip())
    assert q.denominator == 1
    return int(q)


def pta_sum(row, cols):
    values = [integer(row.get(c)) for c in cols]
    return None if None in values else sum(values)


def exact_ci(participants):
    groups = Counter(participants)
    # Every ordered bootstrap sample of whole participants has integer weight one.
    state = {(0, 0): 1}
    for _ in participants:
        after = defaultdict(int)
        for (d, m), weight in state.items():
            for (dd, mm), n in groups.items():
                after[d + dd, m + mm] += n * weight
        state = after
    assert sum(state.values()) == len(participants) ** len(participants)
    mass = Counter()
    for (d, m), n in state.items():
        if d:
            mass[Fraction(m, d)] += n
    total = sum(mass.values())
    result, cumulative = [], 0
    for q, n in sorted(mass.items()):
        cumulative += n
        if not result and cumulative * 40 >= total:
            result.append(float(100 * q))
        if cumulative * 40 >= 39 * total:
            result.append(float(100 * q))
            break
    return result


def close(a, b):
    assert np.allclose(a, b, rtol=0, atol=6e-8), (a, b)


def check_device(entries, reported):
    full = [r for r in entries if None not in r[1:]]
    raw = Counter((m > 100, d > 100, t > 100) for _, m, d, t in full)
    assert [[[raw[x, y, z] for z in (0, 1)] for y in (0, 1)] for x in (0, 1)] == reported["cells"]
    assert [
        reported[k]
        for k in (
            "manual_ears",
            "manual_positive_ears",
            "complete_ears",
            "all_measured_people",
            "complete_people",
            "first_complete_ears",
            "repeat_complete_ears",
        )
    ] == [
        len(entries),
        sum(m > 100 for _, m, _, _ in entries),
        len(full),
        len(set(r[0] for r in entries)),
        len(set(r[0] for r in full)),
        sum(r[2] is not None for r in entries),
        sum(r[3] is not None for r in entries),
    ]
    agreements = sum(raw[m, x, x] for m in (0, 1) for x in (0, 1))
    assert agreements == reported["same_category_ears"]
    close(100 * agreements / len(full), reported["same_category_percent"])
    by_person = defaultdict(list)
    for person, m, d, t in full:
        by_person[person].append((m, d, t))
    counts = [
        (sum(m > 100 for m, d, t in group), sum(m > 100 and d <= 100 and t <= 100 for m, d, t in group))
        for group in by_person.values()
    ]
    pos, miss = map(sum, zip(*counts))
    p = reported["persistent_miss"]
    assert (pos, miss) == (p["manual_positive_complete"], p["ears"])
    close(100 * miss / pos, p["percent"])
    close(exact_ci(counts), p["exact_resampling_95_percent"])
    rng = np.random.PCG64(10054)
    picks = np.random.Generator(rng).integers(len(counts), size=(9999, len(counts)))
    trials = []
    denominator, numerator = np.array(counts).T
    for ix in picks:
        d = sum(denominator[ix])
        if d:
            trials.append(100 * sum(numerator[ix]) / d)
    assert len(trials) == p["valid_draws"]
    close(np.percentile(trials, [2.5, 97.5]), p["percentile_95_percent"])
    n = sum(d > 0 for d, _ in counts)
    k = sum(m > 0 for _, m in counts)
    assert (n, k) == (reported["manual_positive_people"], reported["people_with_persistent_miss"])
    lo, hi = np.array(reported["person_rate_exact_95_percent"]) / 100
    close(binom.sf(k - 1, n, lo), 0.025)
    close(binom.cdf(k, n, hi), 0.025)
    neg = len(full) - pos
    close(
        [
            100 * (raw[1, 1, 0] + raw[1, 1, 1]) / pos,
            100 * (raw[1, 0, 1] + raw[1, 1, 1]) / pos,
            100 * (raw[0, 0, 0] + raw[0, 0, 1]) / neg,
            100 * raw[0, 0, 0] / neg,
        ],
        [
            reported[k]
            for k in (
                "first_sensitivity_percent",
                "repeat_sensitivity_percent",
                "first_specificity_percent",
                "either_test_specificity_percent",
            )
        ],
    )
    for name, a, b in (("near_boundary_25_to_30", 100, 120), ("above_30", 120, math.inf)):
        group = [r for r in full if a < r[1] <= b]
        assert [sum(max(r[2:]) <= 100 for r in group), len(group)] == reported[name]
    possible = sum(
        m > 100 and not any(v > 100 for v in (d, t) if v is not None) for _, m, d, t in entries
    )
    assert [miss, possible] == reported["persistent_miss_count_bounds_all_manual_positive"]
    close(
        [mean((d - m) / 4 for _, m, d, t in full), mean((t - m) / 4 for _, m, d, t in full)],
        [reported["mean_first_minus_manual_db"], reported["mean_repeat_minus_manual_db"]],
    )


def verify(folder, data, fetch):
    assert (
        sha256((folder / "plos.xlsx").read_bytes()).hexdigest()
        == "31cf7fbb43d0d741f7f49ba5319f12e769b606f714a07b232d18438f52f21f2f"
    )
    assert (
        sha256((folder / "slider.xlsx").read_bytes()).hexdigest()
        == "9d0506bfa2e8fa7e7a3696703f010c5d857502f1d264768b9d30d1e9855ff98f"
    )
    plos = xml_records(folder / "plos.xlsx", "Sheet2")
    sl = [r for r in xml_records(folder / "slider.xlsx", "Data") if r.get("id")]
    later = {r["ID"]: r for r in plos if r.get("redcap_event_name") == "visit_1_arm_1"}
    records = {"R-App": [], "AMTAS": [], "fine slider": []}
    common = []
    for r in plos:
        if r.get("redcap_event_name") != "baseline_arm_1":
            continue
        for side in ("dxt", "sin"):
            current = {}
            for device, prefix in (("manual", "gold"), ("R-App", "app"), ("AMTAS", "pc")):
                cols = [f"{prefix}_{f}_{side}" for f in FREQUENCIES]
                value = pta_sum(r, cols)
                current[device] = value
                cached = r.get(f"pta_{prefix}_{side}")
                if value is not None and cached not in (None, "", "#N/A"):
                    assert Fraction(cached) * 4 == value
                if device != "manual":
                    records[device].append(
                        (r["ID"], current["manual"], value, pta_sum(later.get(r["ID"], {}), cols))
                    )
            if None not in current.values():
                common.append(current)
    article = ET.parse(folder / "plos.xml")
    tbl = next(t for t in article.iter("table-wrap") if t.findtext("label") == "Table 2")
    rows = [
        [int("".join(c.itertext()).strip()) for c in list(tr)[1:]] for tr in list(tbl.iter("tr"))[1:]
    ]
    assert rows[-1] == [len(common)] * 3
    reported = data["plos_table2"]
    assert reported["n"] == len(common)
    for col, name in enumerate(("manual", "R-App", "AMTAS")):
        hist = Counter(sum(row[name] > bound for bound in (100, 160, 240)) for row in common)
        assert [hist[i] for i in range(4)] == [r[col] for r in rows[:4]] == reported["grades"][name]
        if name != "manual":
            assert [
                [
                    sum((r["manual"] > 100) == bool(i) and (r[name] > 100) == bool(j) for r in common)
                    for j in (0, 1)
                ]
                for i in (0, 1)
            ] == reported["manual_by_device_2x2"][name]
    for r in sl:
        for side in ("dxt", "sin"):
            levels = [
                pta_sum(r, [f"{side}_{f}_{m}" for f in FREQUENCIES]) for m in ("man", "sf", "sf_re")
            ]
            assert all(
                integer(r[f"{side}_{f}_{m}"]) < cap - 5
                for f, cap in zip(FREQUENCIES, (100.6, 101.4, 99.8, 98.5))
                for m in ("sf", "sf_re")
            )
            records["fine slider"].append((r["id"], *levels))
    assert data["slider_PTA_components_censored"] == 0
    for name, entries in records.items():
        check_device(entries, data["by_device"][name])

    pdf = folder / "slider.pdf"
    if fetch and not pdf.exists():
        request = Request(
            PAPER, headers={"User-Agent": "Codex functional-measurement reproducibility check"}
        )
        with urlopen(request, timeout=40) as f:
            pdf.write_bytes(f.read())
    # The SDU repository stamps its PDF on each request. Check the published table content.
    text = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"]).decode()
    assert "Fine slider thresholds were subtracted from manual audiometry thresholds." in text
    assert "subtracting the manual threshold from" in text and "the slider audiometry threshold." in text
    table = text.split("Table 3. Mean and SD of real and absolute differences between fine slider", 1)[1]
    table = table.split("Fixed test effect coefficient", 1)[0].replace("−", "-")
    labels = {
        "mean_slider_minus_manual": "Mean real dB differences",
        "sd_signed": "SD real dB differences",
        "mean_absolute": "Mean absolute dB differences",
        "sd_absolute": "SD absolute dB differences",
        "n": "Number of ears",
    }
    published = {
        k: [float(v) for v in re.search(r"(?m)^" + label + r"\s+([^\n]+)", table).group(1).split()]
        for k, label in labels.items()
    }
    for j, (f, upper) in enumerate(
        zip((250, 500, 1000, 2000, 4000, 8000), (96.1, 100.6, 101.4, 99.8, 98.5, 87.5))
    ):
        diff = []
        for r in sl:
            for side in ("dxt", "sin"):
                d = integer(r[f"{side}_{f}_sf"])
                if d < upper - 5:
                    diff.append(d - integer(r[f"{side}_{f}_man"]))
        actual = [mean(diff), stdev(diff), mean(map(abs, diff)), stdev(map(abs, diff)), len(diff)]
        for k, v in zip(labels, actual):
            close(v, data["slider_table3"][str(f)][k])
            assert abs(v - published[k][j]) < 0.050001
    print(
        "Passed direct XLSX XML decoding, both publication tables, all paired counts, three exact bootstrap laws, seeded participant resampling and interval checks."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--fetch-paper", action="store_true")
    args = parser.parse_args()
    verify(args.source_dir, json.loads(args.result.read_text()), args.fetch_paper)
