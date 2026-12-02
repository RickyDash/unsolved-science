"""Cross-check source figures, MAT files and full-cohort subset exclusions by other methods."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from math import comb
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np

from inputs import HERE, load_module, prepare
from stage_start import michigan, search


def verify_figure(cache, published):
    text = subprocess.check_output(["tesseract", str(cache / "figure4.jpg"), "stdout", "--psm", "6"],
                                   stderr=subprocess.DEVNULL, text=True)
    # The first two panels carry the same reference columns and different predictions.
    rows = []
    for line in text.splitlines():
        if re.match(r"^(Wake|Light|Deep|REM)\s+\d+\s+\d+", line):
            nums = list(map(int, re.findall(r"\b\d+\b", line)))
            if len(nums) >= 8:
                rows.append(nums[:8])
        if len(rows) == 4:
            break
    a = np.array(rows)
    assert a.shape == (4, 8)
    assert a[:, :4].tolist() == published["article_figure_predicted_rows"]
    assert a[:, :4].sum(axis=0).tolist() == a[:, 4:].sum(axis=0).tolist() == published["article_reference"]
    assert round(100 * a[:, 4:].trace() / a[:, 4:].sum(), 2) == 69.15
    nb = json.loads((cache / "testing.ipynb").read_text())
    output = next("".join(out["text"]) for c in nb["cells"] for out in c.get("outputs", [])
                  if "Val Mode ACCV" in "".join(out.get("text", [])))
    header = output.split("Val Mode Confusion matrix")[0].splitlines()
    margins = list(map(lambda x: int(float(x)), header[-1].split()))
    assert margins == published["notebook_reference"]
    paper = Counter(dict(enumerate(published["article_reference"])))
    notebook = Counter(dict(enumerate(margins)))
    overlaps = sum((paper & notebook).values())
    assert max(sum(paper.values()), sum(notebook.values())) - overlaps == published["minimum_changes_allowing_relabel"]


def read_labels(files, cache):
    decoder = load_module(cache / "bid_decoder.py", "mat_reader")
    people = defaultdict(dict)
    for f in files:
        m = decoder.mat_vectors(f)
        subject, night = f.parent.parent.name, int(f.parent.name)
        people[subject][night] = m
    return people


def independent_rows(people, field, mode):
    rows = []
    for records in people.values():
        vectors = [r[field] for r in records.values()]
        if mode == "all_nights_fit" and max(map(len, vectors)) > 1200:
            continue
        if mode == "first_1200":
            vectors = [v[:1200] for v in vectors]
        stages = Counter(b"".join(vectors))
        affected = [v for v in vectors if 0 < v[0] < 5]
        rows.append([len(vectors), stages[0], stages[1] + stages[2], stages[3], stages[4],
                     len(affected), sum(len(v) - v.count(5) for v in affected)])
    return rows


def verify_sizes(rows, expected):
    # Enumerate numbers selected from the groups of equal recording count.
    groups = sorted(Counter(row[0] for row in rows).items())
    def count(index, people, nights):
        if index == len(groups):
            return int(people == nights == 0)
        size, number = groups[index]
        return sum(comb(number, n) * count(index + 1, people - n, nights - size * n)
                   for n in range(min(number, people, nights // size) + 1))
    assert count(0, 11, 64) == expected["possible_size_only_groups"]


# Different subdivision and additive signature than the C++ exact checker. Zero
# matching signatures proves exclusion, since equal integer counts must hash equally.
COEFFICIENTS = (703120403011, 257213067637, 1987056686408497, 142139339973,
                1275822393298583)
MASK = (1 << 64) - 1


def signature(row):
    return np.uint64(sum(x * y for x, y in zip(row, COEFFICIENTS)) & MASK)


def subset_signatures(quarter):
    by_size = [np.array([0], dtype=np.uint64)]
    for row in quarter:
        by_size.append(np.array([], dtype=np.uint64))
        element = signature(row)
        for i in range(len(by_size) - 1, 0, -1):
            by_size[i] = np.concatenate([by_size[i], by_size[i - 1] + element])
    return by_size


def combinations_of_quarters(a, b, n):
    parts = [(a[i][:, None] + b[n-i]).ravel() for i in range(len(a)) if 0 <= n-i < len(b)]
    return np.concatenate(parts) if parts else np.array([], dtype=np.uint64)


def count_signatures(rows, targets, k):
    quarters = [subset_signatures(rows[q::4]) for q in range(4)]
    answer = [0] * len(targets)
    for i in range(k + 1):
        left = combinations_of_quarters(quarters[0], quarters[1], i)
        right = combinations_of_quarters(quarters[2], quarters[3], k - i)
        small, large = (left, right) if len(left) < len(right) else (right, left)
        if not small.size:
            continue
        small.sort()
        for start in range(0, len(large), 100000):
            chunk = large[start:start + 100000]
            for j, target in enumerate(targets):
                wanted = signature(target) - chunk
                lo = small.searchsorted(wanted)
                hi = small.searchsorted(wanted, side="right")
                answer[j] += int((hi - lo).sum())
    return answer


def controls(rows):
    # Genuine profiles; an intentionally constructed known-positive group validates both searches.
    sample = [r for r in rows if r[0] == 6][:10] + [r for r in rows if r[0] == 5][:4]
    chosen = sample[:9] + sample[10:12]
    target = [sum(r[k] for r in chosen) for k in range(5)]
    assert target[0] == 64
    brute = sum(all(sum(row[j] for row in group) == target[j] for j in range(5))
                for group in combinations(sample, 11))
    assert brute > 0 and count_signatures(sample, [target], 11) == [brute]
    with tempfile.TemporaryDirectory() as tmp:
        executable = Path(tmp) / "control"
        subprocess.run(["c++", "-O2", "-std=c++17", str(HERE / "cohort_search.cpp"), "-o", str(executable)], check=True)
        assert search(executable, sample, target[1:])["exact_groups"] == brute


def verify(cache, results):
    files = prepare(cache)
    pub = results["published"]
    verify_figure(cache, pub)
    people = read_labels(files, cache)
    for field, archive in results["archive"].items():
        arrays = [d[field] for nights in people.values() for d in nights.values()]
        c = Counter(v[0] for v in arrays)
        assert {str(k): n for k, n in c.items()} == archive["starts_by_original_code"]
        first_known = Counter(next(x for x in v if x < 5) for v in arrays)
        assert {str(k): n for k, n in first_known.items()} == archive["first_known_by_code"]
        assert c[0] + c[5] == archive["nights_matching_fixed_wake_token"]
        affected = sum(len(v) - v.count(5) for v in arrays if v[0] in (1, 2, 3, 4))
        assert affected == archive["known_epochs_on_changed_token_nights"]
        assert sum(len(v) - v.count(5) for v in arrays) == archive["known_epochs"]
        for mode, row in results["cohort_checks"][field].items():
            rows = independent_rows(people, field, mode)
            verify_sizes(rows, row)
            targets = [[64] + pub[k + "_reference"] for k in ("article", "notebook")]
            assert count_signatures(rows, targets, 11) == [0, 0]
            assert row["article"]["exact_groups"] == row["notebook"]["exact_groups"] == 0
    controls(independent_rows(people, "expert_label", "full_counts"))
    ext = michigan(cache, independent=True)
    assert json.loads(json.dumps(ext)) == results["michigan_PSG_starts"]
    print("Passed independent MAT decoding, figure OCR, margin and group-count checks, six full subset searches, positive control and external PSG reconstruction.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    verify(args.cache.resolve(), json.loads(args.results.read_text()))
