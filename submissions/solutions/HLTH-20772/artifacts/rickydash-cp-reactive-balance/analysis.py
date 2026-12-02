"""Validate first-challenge calf EMG against later platform exposure."""

import argparse
import io
import json
import math
import re
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import openpyxl

from sources import LOCK, digest, prepare


MUSCLES = ("LG", "MG", "SOL")
DRAWS = 20_000
SEED = 20772


def code(value):
    match = re.fullmatch(r"(CP|TD)\s*0*(\d+)", str(value).strip().upper())
    return (match[1], int(match[2])) if match else None


def finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def read_workbook(path):
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheets = {}
        for sheet in book:
            rows = iter(sheet.values)
            levels, zones = next(rows), next(rows)
            for level in range(4):
                start = 1 + 4 * level
                assert levels[start].strip() == f"Level {level+1}"
                assert [v.strip() for v in zones[start:start+3]] == ["Zone 1", "Zone 2", "Zone 3"]
            values = {}
            for row in rows:
                key = code(row[0])
                if key:
                    assert key not in values
                    values[key] = [row[k:k+3] for k in (1, 5, 9, 13)]
            sheets[sheet.title] = values
        return sheets
    finally:
        book.close()


def subtypes(path):
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    result = {}
    table = root.find(".//w:tbl", ns)
    for row in table.findall("w:tr", ns):
        cells = ["".join(node.text or "" for node in cell.findall(".//w:t", ns)).strip()
                 for cell in row.findall("w:tc", ns)]
        key = code(cells[0])
        if key and len(cells) >= 3 and cells[2] in {"H", "D"}:
            assert key not in result
            result[key] = cells[2]
    return result


def platform_recordings(cache):
    by_person = {}
    for item in LOCK["archives"]:
        name = item["file"]
        with zipfile.ZipFile(cache / "tails" / (name + ".tail")) as archive:
            names = archive.namelist()
            [onset_name] = [v for v in names if v.lower().endswith("/onsetplatform.xlsx")]
            document = archive.read(onset_name)
            assert digest(document) == item["onset_workbook_sha256"]
            # One archive uses T1–T4 names for the C3D recordings.
            raw_levels = {int(m[1]) for v in names
                          if (m := re.search(r"/C3D/PT_TO_[LT]([1-4])\.c3d$", v, re.I))}
        onset = openpyxl.load_workbook(io.BytesIO(document), read_only=True, data_only=True)
        try:
            rows = list(onset["TO"].values)
        finally:
            onset.close()
        assert list(rows[0][1:5]) == ["L1", "L2", "L3", "L4"]
        assert [r[0] for r in rows[1:]] == [f"P{i}" for i in range(1, 9)]
        counts = [sum(finite(r[j]) and r[j] > 0 for r in rows[1:]) for j in range(1, 5)]
        assert raw_levels == {j+1 for j, n in enumerate(counts) if n > 0}
        key = code(Path(name).stem)
        assert key and key not in by_person
        by_person[key] = counts
    return by_person


def exact_p(scores, group, observed_twice_u):
    # Integer midranks let us count all permutations, including tied scores.
    n_pos = int(group.sum())
    n_neg = len(scores) - n_pos
    twice_ranks = [2 * int((scores < x).sum()) + int((scores == x).sum()) + 1 for x in scores]
    distribution = [Counter() for _ in range(n_pos + 1)]
    distribution[0][0] = 1
    for i, rank in enumerate(twice_ranks):
        for size in range(min(i+1, n_pos), 0, -1):
            for total, ways in distribution[size-1].items():
                distribution[size][total + rank] += ways
    center = n_pos * n_neg
    distance = abs(observed_twice_u - center)
    extreme = sum(ways for total, ways in distribution[n_pos].items()
                  if abs(total - n_pos*(n_pos+1) - center) >= distance)
    return extreme / math.comb(len(scores), n_pos)


def compare(values, flags):
    scores = np.round(np.asarray(values, dtype=float), 12)
    group = np.asarray(flags, dtype=bool)
    positive, negative = scores[group], scores[~group]
    n_pos, n_neg = len(positive), len(negative)
    record = {"positive": n_pos, "negative": n_neg}
    if min(n_pos, n_neg) == 0:
        return record
    difference = positive[:, None] - negative
    wins = int((difference > 0).sum())
    ties = int((difference == 0).sum())
    pairs = (difference > 0) + 0.5 * (difference == 0)
    rng = np.random.default_rng(SEED)
    pos_samples = rng.integers(n_pos, size=(DRAWS, n_pos))
    neg_samples = rng.integers(n_neg, size=(DRAWS, n_neg))
    boot = pairs[pos_samples[:, :, None], neg_samples[:, None, :]].mean(axis=(1, 2))
    delete_one = []
    if n_pos > 1:
        delete_one.extend((pairs.sum() - pairs.sum(axis=1)) / ((n_pos-1)*n_neg))
    if n_neg > 1:
        delete_one.extend((pairs.sum() - pairs.sum(axis=0)) / (n_pos*(n_neg-1)))
    record.update({
        "wins": wins, "ties": ties, "losses": n_pos*n_neg-wins-ties,
        "auc": round(float(pairs.mean()), 10),
        "interval95": np.quantile(boot, [0.025, 0.975]).round(10).tolist(),
        "exact_two_sided_p": round(exact_p(scores, group, 2*wins+ties), 10),
        "delete_one_range": [round(float(x), 10) for x in (min(delete_one), max(delete_one))],
    })
    return record


def analyze(cache):
    prepare(cache)
    traces = platform_recordings(cache)
    phenotypes = subtypes(cache / "ku-s001.docx")
    emg = read_workbook(cache / "Zones_EMG.xlsx")
    kinematics = {**read_workbook(cache / "Zones_CoM.xlsx"), **read_workbook(cache / "Zones_IK.xlsx")}
    assert all(set(sheet) == set(traces) for sheet in [*emg.values(), *kinematics.values()])
    records = []
    level_counts = {g: {k: [0]*4 for k in ("onsets", "kinematics")} for g in ("CP", "TD")}
    mismatches = Counter()
    for key in sorted(traces):
        group = key[0]
        exposed = [n > 0 for n in traces[key]]
        observed = []
        for i in range(4):
            present = [all(finite(x) for x in sheet[key][i]) for sheet in kinematics.values()]
            assert len(set(present)) == 1
            observed.append(present[0])
            level_counts[group]["onsets"][i] += int(exposed[i])
            level_counts[group]["kinematics"][i] += int(observed[i])
            if exposed[i] != observed[i]:
                mismatches[(group, i + 1)] += 1
        contrasts, signs = [], []
        for muscle in MUSCLES:
            _, early, late = emg[muscle][key][0]
            if finite(early) and finite(late):
                scale = abs(early) + abs(late)
                contrasts.append((late-early) / scale if scale else 0)
                signs.append(late >= early)
        records.append({
            "group": group, "subtype": phenotypes.get(key), "stop": not exposed[-1],
            "kinematic_stop": not observed[-1], "muscles": len(contrasts),
            "contrast": np.mean(contrasts) if contrasts else None,
            "sign_fraction": np.mean(signs) if signs else None,
        })

    comparisons = {}
    for label, participants in (
        ("unilateral", [r for r in records if r["subtype"] == "H"]),
        ("all_cp", [r for r in records if r["group"] == "CP"]),
        ("cp_versus_td", records),
    ):
        comparisons[label] = {}
        for method, field, needed in (("contrast", "contrast", 2), ("sign", "sign_fraction", 2),
                                      ("three_muscles", "contrast", 3)):
            selected = [r for r in participants if r["muscles"] >= needed]
            is_positive = [r["group"] == "CP" if label == "cp_versus_td" else r["stop"]
                           for r in selected]
            comparisons[label][method] = compare([r[field] for r in selected], is_positive)
    coverage = {}
    for name, subset in (("unilateral", [r for r in records if r["subtype"] == "H"]),
                         ("all_cp", [r for r in records if r["group"] == "CP"]),
                         ("td", [r for r in records if r["group"] == "TD"])):
        coverage[name] = {
            "participants": len(subset), "early_stoppers": sum(r["stop"] for r in subset),
            "with_two_or_more_muscles": sum(r["muscles"] >= 2 for r in subset),
            "with_all_three_muscles": sum(r["muscles"] == 3 for r in subset),
        }
    assert all(r["stop"] == r["kinematic_stop"] for r in records)
    return {
        "coverage": coverage, "participants": len(records), "levels": level_counts,
        "cp_subtypes_matched": dict(Counter(r["subtype"] or "unmatched" for r in records
                                            if r["group"] == "CP")),
        "within_level_raw_summary_disagreements": {
            f"{g}_L{level}": n for (g, level), n in sorted(mismatches.items())},
        "raw_c3d_onset_subjects_in_agreement": len(traces),
        "positive_onsets_per_recorded_level": sorted({n for row in traces.values() for n in row if n}),
        "bootstrap_draws": DRAWS, "random_seed": SEED, "comparisons": comparisons,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("cache"))
    parser.add_argument("--output", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    args.output.write_text(json.dumps(analyze(args.cache), indent=2) + "\n")
