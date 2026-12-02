"""Independent workbook decoding and rank statistics for the balance comparison."""

import argparse
import hashlib
import io
import itertools
import json
import math
import re
import statistics
import zipfile
from collections import Counter
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np


def workbook(blob):
    """Read the source Excel files' XML, resolving sheet paths and shared strings."""
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        book = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        targets = {r.get("Id"): r.get("Target") for r in rels}
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            strings = ["".join(n.text or "" for n in cell.findall(".//{*}t"))
                       for cell in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        output = {}
        for sheet in book.findall(".//{*}sheet"):
            target = targets[next(v for k, v in sheet.attrib.items() if k.endswith("}id"))]
            path = target.lstrip("/") if target.startswith("/") else "xl/" + target
            rows = []
            for row in ET.fromstring(z.read(path)).findall(".//{*}sheetData/{*}row"):
                cells = {}
                for cell in row.findall("{*}c"):
                    value = cell.findtext("{*}v")
                    if cell.get("t") == "s" and value is not None:
                        value = strings[int(value)]
                    elif cell.get("t") == "inlineStr":
                        value = "".join(n.text or "" for n in cell.findall(".//{*}t"))
                    elif cell.get("t") in (None, "n") and value is not None:
                        value = Decimal(value)
                    cells[re.match("[A-Z]+", cell.get("r"))[0]] = value
                rows.append(cells)
            output[sheet.get("name")] = rows
        return output


def pid(x):
    m = re.fullmatch(r"(CP|TD)\s*(\d+)", str(x).strip().upper())
    return (m[1], int(m[2])) if m else None


def checked_bytes(path, sha):
    value = path.read_bytes()
    assert hashlib.sha256(value).hexdigest() == sha
    return value


def data(cache, result):
    lock = json.loads(Path(__file__).with_name("source-lock.json").read_text())
    files = {f["name"]: checked_bytes(cache/f["name"], f["sha256"]) for f in lock["files"]}
    scores = {}
    for muscle, rows in workbook(files["Zones_EMG.xlsx"]).items():
        if muscle not in ("LG", "MG", "SOL"):
            continue
        assert rows[0]["B"] == "Level 1" and rows[1]["C"] == "Zone 2" and rows[1]["D"] == "Zone 3"
        for row in rows[2:]:
            key = pid(row.get("A"))
            if key:
                values = scores.setdefault(key, [])
                early, late = row.get("C"), row.get("D")
                if isinstance(early, Decimal) and isinstance(late, Decimal):
                    size = abs(early) + abs(late)
                    delta = ((late-early)/size) if size else Decimal(0)
                    values.append((delta, int(late >= early)))

    with zipfile.ZipFile(io.BytesIO(files["ku-s001.docx"])) as z:
        doc = ET.fromstring(z.read("word/document.xml"))
    kinds = {}
    for table in doc.iterfind(".//{*}tbl"):
        rows = [["".join(t.text or "" for t in c.iterfind(".//{*}t")).strip()
                 for c in r.findall("{*}tc")] for r in table.findall("{*}tr")]
        if rows and "Hemi vs. Di" in rows[0]:
            column = rows[0].index("Hemi vs. Di")
            kinds = {pid(a[0]): a[column] for a in rows[1:] if pid(a[0]) and a[column] in ("H", "D")}
            break
    assert Counter(kinds.values()) == {"H": 14, "D": 6}
    observed = {}
    for fname in ("Zones_CoM.xlsx", "Zones_IK.xlsx"):
        for rows in workbook(files[fname]).values():
            columns = [k for k, v in rows[0].items() if isinstance(v, str) and v.strip().startswith("Level ")]
            levels = {pid(r.get("A")): tuple(isinstance(r.get(k), Decimal) for k in columns)
                      for r in rows[2:] if pid(r.get("A"))}
            assert not observed or levels == observed
            observed = levels

    people = []
    mismatches, onset_counts, summary_counts = Counter(), Counter(), Counter()
    observed_trial_counts = set()
    for entry in lock["archives"]:
        key = pid(Path(entry["file"]).stem)
        blob = checked_bytes(cache/"tails"/(entry["file"]+".tail"), entry["tail_sha256"])
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            [docname] = [s for s in z.namelist() if s.lower().endswith("/onsetplatform.xlsx")]
            onset = z.read(docname)
            assert hashlib.sha256(onset).hexdigest() == entry["onset_workbook_sha256"]
            c3d = sorted(int(m[1]) for s in z.namelist()
                         if (m := re.search(r"/pt_to_(?:l|t)(\d)\.c3d$", s, re.I)))
        rows = workbook(onset)["TO"]
        exposure = []
        for j, col in enumerate("BCDE", 1):
            assert rows[0][col] == f"L{j}"
            trials = sum(isinstance(r.get(col), Decimal) and r[col] > 0 for r in rows[1:])
            if trials:
                observed_trial_counts.add(trials)
            active = trials > 0
            exposure.append(active)
            onset_counts[(key[0], j)] += active
            summary_counts[(key[0], j)] += observed[key][j-1]
            if active != observed[key][j-1]:
                mismatches[f"{key[0]}_L{j}"] += 1
        assert c3d == [i+1 for i, value in enumerate(exposure) if value]
        assert observed[key][-1] == exposure[-1]
        usable = scores[key]
        people.append({"id": key, "case": key[0] == "CP", "type": kinds.get(key),
                       "stop": not exposure[-1], "n": len(usable),
                       "contrast": float(round(statistics.mean(v for v, _ in usable), 12)) if usable else None,
                       "sign": round(statistics.mean(v for _, v in usable), 12) if usable else None})
    assert sorted(observed_trial_counts) == result["positive_onsets_per_recorded_level"]
    assert len(people) == result["participants"] == result["raw_c3d_onset_subjects_in_agreement"]
    assert dict(mismatches) == result["within_level_raw_summary_disagreements"]
    assert dict(Counter(p["type"] or "unmatched" for p in people if p["case"])) == result["cp_subtypes_matched"]
    for g in ("CP", "TD"):
        assert [onset_counts[g, j] for j in range(1, 5)] == result["levels"][g]["onsets"]
        assert [summary_counts[g, j] for j in range(1, 5)] == result["levels"][g]["kinematics"]
    return sorted(people, key=lambda p: p["id"])


def check_concordance(pos, neg, result):
    def pair_counts(first, second):
        return [sum((x > y) - (x < y) == outcome for x in first for y in second)
                for outcome in (1, 0, -1)]

    def auc(first, second):
        wins, ties, _ = pair_counts(first, second)
        return (wins + 0.5 * ties)/(len(first)*len(second))

    def close(v, reference):
        assert abs(v-reference) <= 5.1e-11, (v, reference)

    a, b = len(pos), len(neg)
    assert (a, b) == (result["positive"], result["negative"])
    if not a or not b:
        return
    wins, ties, losses = pair_counts(pos, neg)
    assert (wins, ties, losses) == (result["wins"], result["ties"], result["losses"])
    close(auc(pos, neg), result["auc"])
    deletions = [auc(pos[:i]+pos[i+1:], neg) for i in range(a) if a > 1]
    deletions += [auc(pos, neg[:i]+neg[i+1:]) for i in range(b) if b > 1]
    for x, y in zip([min(deletions), max(deletions)], result["delete_one_range"]):
        close(x, y)

    merged = sorted(pos + neg)
    ranks = [merged.index(x)+len(merged)-merged[::-1].index(x)+1 for x in pos+neg]
    dist = abs(sum(ranks[:a])-a*(a+b+1))
    if math.comb(a+b, a) <= 50000:
        extreme = sum(abs(sum(values)-a*(a+b+1)) >= dist
                      for values in itertools.combinations(ranks, a))
    else:
        # Count allocations of tied participants at each distinct rank.
        hist = {(0, 0): 1}
        for rank, frequency in Counter(ranks).items():
            updated = Counter()
            for (size, total), count in hist.items():
                for i in range(min(frequency, a-size)+1):
                    updated[size+i, total+i*rank] += count*math.comb(frequency, i)
            hist = updated
        extreme = sum(count for (size, total), count in hist.items()
                      if size == a and abs(total-a*(a+b+1)) >= dist)
    close(extreme / math.comb(a+b, a), result["exact_two_sided_p"])

    rng = np.random.default_rng(20772)
    left = np.asarray(pos)[rng.integers(a, size=(20000, a))]
    right = np.sort(np.asarray(neg)[rng.integers(b, size=(20000, b))], axis=1)
    samples = []
    for x, y in zip(left, right):
        lo = np.searchsorted(y, x, side="left").sum()
        hi = np.searchsorted(y, x, side="right").sum()
        samples.append((lo+hi)/(2*a*b))
    percentiles = statistics.quantiles(samples, n=40, method="inclusive")
    for x, y in zip([percentiles[0], percentiles[-1]], result["interval95"]):
        close(x, y)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("cache"))
    parser.add_argument("--result", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    assert result["random_seed"] == 20772 and result["bootstrap_draws"] == 20000
    people = data(args.cache, result)
    groups = {"unilateral": [p for p in people if p["type"] == "H"],
              "all_cp": [p for p in people if p["case"]],
              "td": [p for p in people if not p["case"]]}
    for name, group in groups.items():
        assert result["coverage"][name] == {
            "participants": len(group), "early_stoppers": sum(p["stop"] for p in group),
            "with_two_or_more_muscles": sum(p["n"] >= 2 for p in group),
            "with_all_three_muscles": sum(p["n"] == 3 for p in group),
        }
    for label, group in (("unilateral", groups["unilateral"]), ("all_cp", groups["all_cp"]),
                         ("cp_versus_td", people)):
        for method in ("contrast", "sign", "three_muscles"):
            valid = [p for p in group if p["n"] >= (3 if method == "three_muscles" else 2)]
            endpoint = "case" if label == "cp_versus_td" else "stop"
            value = "sign" if method == "sign" else "contrast"
            check_concordance([p[value] for p in valid if p[endpoint]],
                              [p[value] for p in valid if not p[endpoint]],
                              result["comparisons"][label][method])
    print("Verified 40 archive directories and onset workbooks, six kinematic sheets, "
          "clinical subgroup coverage, and nine comparisons including exact and bootstrap statistics.")
