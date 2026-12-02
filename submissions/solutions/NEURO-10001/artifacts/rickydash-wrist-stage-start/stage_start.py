"""Audit the recorded stage-evaluation totals and the decoder's reference-dependent start."""
import argparse
import ast
from collections import Counter, defaultdict
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import numpy as np
from scipy.io import loadmat

from inputs import HERE, load_module, prepare

# Primary Figure 4(a), rows as printed are predictions. Columns are reference stages.
# The independent check extracts the cells from the checksum-pinned image with OCR.
FIGURE_ROWS = [[2876, 1146, 146, 437], [1124, 17741, 2194, 3690],
               [159, 2172, 8434, 245], [442, 4052, 263, 10374]]
LABELS = ("expert_label", "dreem_label")


def active_statements(source):
    tree = ast.parse(source)
    return {ast.unparse(n) for n in ast.walk(tree) if isinstance(n, (ast.Assign, ast.Call))}


def study(cache):
    nb = json.loads((cache / "testing.ipynb").read_bytes())
    cells = nb["cells"]
    code = "\n".join("".join(c["source"]) for c in cells if c["cell_type"] == "code")
    shared = active_statements(code) & active_statements((cache / "model.py").read_text())
    for line in ("input = trg[:, 0]", "input = trg[:, t] if teacher_force else output.squeeze(0)",
                 "rnn_input = torch.cat((input, weighted), dim=2)",
                 "output = self.out(torch.cat((output, weighted, input, cnnf, micro), dim=2))"):
        assert line in shared, line
    testing = active_statements(code)
    for line in ("outputs = model(tmp, t_x, trg, 0.0)", "y = np.squeeze(data['stg_cor_cln'])",
                 "y2 = torch.nn.functional.one_hot(y11, num_classes=4)", "y = np.where(y == 5, 0, y)"):
        assert line in testing, line
    text = "\n".join("".join(o.get("text", [])) for c in cells for o in c.get("outputs", []))
    table = text.split("Val Mode Confusion matrix :")[1]
    notebook = np.array([int(float(n)) for n in re.findall(r"\d+\.", table)]).reshape(4, 4)
    saved_accuracy = float(re.search(r"Val Mode ACCV\s*:\s*([\d.]+)", text)[1])
    assert np.isclose(saved_accuracy, notebook.trace() / notebook.sum(), rtol=0, atol=1e-12)
    assert re.search(r"\b189\s+189\s+64\b", text)
    figure = np.array(FIGURE_ROWS)
    document = ET.parse(cache / "article.xml")
    table_v = next(t for t in document.findall(".//table-wrap") if t.findtext("label") == "TABLE V")
    accuracy_row = next(row for row in table_v.findall(".//tr") if " ".join("".join(row[0].itertext()).split()) == "Overall Accuracy")
    article_value = float("".join(accuracy_row[1].itertext()))
    assert round(float(figure.trace() / figure.sum()), 4) == article_value
    paper_counts = figure.sum(axis=0)
    notebook_counts = notebook.sum(axis=1)
    delta = paper_counts - notebook_counts
    # Insertions, deletions and relabellings can each resolve at most one surplus or deficit.
    additions, removals = int(delta[delta > 0].sum()), int(-delta[delta < 0].sum())
    return {
        "stage_order": ["wake", "light", "deep", "REM"],
        "article_figure_predicted_rows": figure.tolist(), "notebook_reference_rows": notebook.tolist(),
        "article_reference": paper_counts.tolist(), "notebook_reference": notebook_counts.tolist(),
        "article_total": int(figure.sum()), "notebook_total": int(notebook.sum()),
        "article_correct": int(figure.trace()), "notebook_correct": int(notebook.trace()),
        "article_accuracy_percent": float(100 * figure.trace() / figure.sum()),
        "notebook_accuracy_percent": 100 * saved_accuracy,
        "reference_delta_article_minus_notebook": delta.tolist(),
        "minimum_changes_allowing_relabel": max(additions, removals),
        "minimum_insertions_deletions_only": additions + removals,
    }


def bid_arrays(files):
    people = defaultdict(list)
    for file in files:
        source = loadmat(file, squeeze_me=True)
        pairs = {k: source[k] for k in LABELS}
        if any(a.ndim != 1 or not np.isin(a, range(6)).all() for a in pairs.values()):
            raise ValueError("Unexpected shape or coding of source stages")
        people[file.parent.parent.name].append(pairs)
    return people


def archive_summary(people, field):
    starts, scored_starts = Counter(), Counter()
    exposed = long_nights = changed_people = valid_epochs = nights = 0
    for records in people.values():
        changed = False
        for r in records:
            seq = r[field]
            known = seq[seq < 5]
            first = int(seq[0])
            starts[first] += 1
            scored_starts[int(known[0])] += 1
            if first not in (0, 5):
                exposed += len(known)
                changed = True
            long_nights += int(len(seq) > 1200)
            valid_epochs += len(known)
            nights += 1
        changed_people += int(changed)
    return {"nights": nights, "starts_by_original_code": dict(starts), "first_known_by_code": dict(scored_starts),
            "nights_matching_fixed_wake_token": starts[0] + starts[5], "people_with_changed_token": changed_people,
            "known_epochs": valid_epochs, "known_epochs_on_changed_token_nights": exposed, "nights_over_1200": long_nights}


def person_rows(people, field, convention):
    rows = []
    for records in people.values():
        if convention == "all_nights_fit" and any(len(r[field]) > 1200 for r in records):
            continue
        counts = np.zeros(6, dtype=int)
        changed = exposed = 0
        for r in records:
            stage = r[field][:1200] if convention == "first_1200" else r[field]
            bins = np.bincount(stage, minlength=6)
            counts += bins
            if stage[0] not in (0, 5):
                changed += 1
                exposed += int(bins[:5].sum())
        rows.append([len(records), int(counts[0]), int(counts[1] + counts[2]),
                     int(counts[3]), int(counts[4]), changed, exposed])
    return rows


def allocation_bounds(rows):
    # A layer per person prevents reusing that person's nights. State values are
    # group counts and min/max exposed epoch counts, conditional on sizes only.
    dp = {(0, 0): (1, 0, 0)}
    for row in rows:
        updated = dp.copy()
        for (people, nights), (ways, lo, hi) in dp.items():
            key = (people + 1, nights + row[0])
            if key[0] > 11 or key[1] > 64:
                continue
            v = updated.get(key)
            if v is None:
                updated[key] = (ways, lo + row[-1], hi + row[-1])
            else:
                updated[key] = (v[0] + ways, min(v[1], lo + row[-1]), max(v[2], hi + row[-1]))
        dp = updated
    ways, lo, hi = dp[11, 64]
    return {"possible_size_only_groups": ways, "size_only_exposed_epoch_range": [lo, hi]}


def search(executable, rows, target):
    lines = [[len(rows), 11, 64, *target], *rows]
    request = "\n".join(" ".join(map(str, row)) for row in lines) + "\n"
    res = subprocess.run([str(executable)], input=request, text=True, capture_output=True, check=True)
    values = list(map(int, res.stdout.split()))
    out = {"exact_groups": values[0]}
    if values[0]:
        out.update({"changed_night_range": values[1:3], "exposed_epoch_range": values[3:5]})
    return out


def michigan(cache, independent=False):
    # Reuse the source-verified 2019 epoch mask. No Michigan model is fitted.
    path = cache / "michigan_code"
    sys.path.insert(0, str(path))
    try:
        readers = load_module(path / "sources.py", "michigan_source")
        workflow = load_module(path / ("independent.py" if independent else "coverage.py"), "michigan_reader")
        root = cache / "michigan"
        if independent:
            epoch_dictionary = workflow.upstream_dictionary(root)
        raw, known, kept = Counter(), Counter(), Counter()
        with readers.Nights(root) as bundle:
            for person in bundle.subjects:
                reference = np.loadtxt(io.BytesIO(bundle.read("labels", person)), dtype=int)[:, 1]
                indices = (workflow.compute_night(bundle, person, epoch_dictionary)["indices"] if independent else
                           workflow.evaluate(bundle, person)["valid_indices"])
                raw[int(reference[0])] += 1
                known[int(reference[reference >= 0][0])] += 1
                kept[int(reference[indices[0]])] += 1
        return {"release_grid": dict(raw), "first_scored": dict(known), "first_original_pipeline_epoch": dict(kept)}
    finally:
        sys.path.remove(str(path))


def run(cache, fetch, output):
    files = prepare(cache, fetch)
    published = study(cache)
    people = bid_arrays(files)
    result = {"published": published, "archive": {}, "cohort_checks": {}, "people": len(people)}
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "cohort_search"
        subprocess.run(["c++", "-std=c++17", "-O2", str(HERE / "cohort_search.cpp"), "-o", str(exe)], check=True)
        for field in LABELS:
            result["archive"][field] = archive_summary(people, field)
            result["cohort_checks"][field] = {}
            for rule in ("all_nights_fit", "first_1200", "full_counts"):
                rows = person_rows(people, field, rule)
                record = {"eligible_people": len(rows), **allocation_bounds(rows)}
                for target in ("article", "notebook"):
                    record[target] = search(exe, rows, published[target + "_reference"])
                result["cohort_checks"][field][rule] = record
    result["michigan_PSG_starts"] = michigan(cache)
    output.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.cache.resolve(), args.fetch, args.out)
