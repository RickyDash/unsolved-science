"""Compare hand-test changes under fixed task scoring and explicit identifier rules."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import openpyxl
from scipy.stats import binomtest, rankdata, spearmanr

SHA = "1a9cc3afd57fd08daecc795a4f0c1201358526a7571eb7281b431bdee9e651c8"
URL = "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0313018.s001&type=supplementary"


def obtain(path, fetch):
    if fetch and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            candidate = Path(temp) / "habit.xlsx"
            subprocess.run(["curl", "-fsSL", "--retry", "3", URL, "-o", str(candidate)], check=True)
            if hashlib.sha256(candidate.read_bytes()).hexdigest() != SHA:
                raise ValueError("Unexpected PLOS workbook")
            candidate.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("Source checksum mismatch")


def is_numeric(v):
    return isinstance(v, (int, float)) and math.isfinite(v)


def marked(cell):
    color = cell.fill.fgColor
    return cell.fill.patternType == "solid" and color.type == "theme" and color.value == 5


def get_rows(path):
    book = openpyxl.load_workbook(path, data_only=True)
    sheet = book["Behavioral"]
    assert "highlighted rows" in sheet["B40"].value
    assert sheet["P1"].value == "Total pre training" and "NHPT" in sheet["R1"].value
    records = []
    for row in sheet:
        if not isinstance(row[0].value, int):
            continue
        flags = [marked(row[i]) for i in (15, 16, 19, 22)]
        assert len(set(flags)) == 1
        records.append((row[0].value, flags[0], [c.value for c in row]))
    other = book["Accelerometer Data"]
    wrist_keys = [r[0].value for r in other if isinstance(r[0].value, int)]
    book.close()
    return records, wrist_keys


def pair(values, before, after, mean=False):
    paired = [[values[i] for i in group] for group in (before, after)]
    if not before or any(not is_numeric(v) for group in paired for v in group):
        return None
    return tuple(sum(g) / (len(g) if mean else 1) for g in paired)


def measures(values):
    tasks = list(range(1, 15, 2))
    shared = [i for i in tasks if is_numeric(values[i]) and is_numeric(values[i+1])]
    return {
        "seven_tasks": pair(values, tasks, [i+1 for i in tasks]),
        "six_without_writing": pair(values, tasks[1:], [i+1 for i in tasks[1:]]),
        "within_record_common_tasks": pair(values, shared, [i+1 for i in shared]),
        "two_peg_trials": pair(values, [17,18], [20,21], mean=True),
        "cached_jebsen": pair(values, [15], [16]),
        "cached_peg": pair(values, [19], [22]),
    }


def summarize(pairs):
    pre, post = np.array(pairs, dtype=float).T
    d = pre - post
    return {"n": len(d), "pre_mean": pre.mean(), "post_mean": post.mean(),
            "mean_shorter_seconds": d.mean(), "median_shorter_seconds": np.median(d),
            "reduction_in_mean_time_pct": 100 * (1-post.mean()/pre.mean()),
            "mean_individual_reduction_pct": np.mean(100*d/pre),
            "improved": int(sum(d>0)), "tied": int(sum(d==0))}


def joint(rows, primary):
    xy = np.array([(r["seven_tasks"][0]-r["seven_tasks"][1],
                    r["two_peg_trials"][0]-r["two_peg_trials"][1])
                   for r in rows if r["seven_tasks"] is not None and r["two_peg_trials"] is not None])
    x, y = xy.T
    counts = {"both_shorter": int(sum((x>0)&(y>0))), "jebsen_only": int(sum((x>0)&(y<0))),
              "peg_only": int(sum((x<0)&(y>0))), "both_longer": int(sum((x<0)&(y<0))),
              "any_tie": int(sum((x==0)|(y==0)))}
    discord = counts["jebsen_only"] + counts["peg_only"]
    ci = binomtest(discord, len(x)).proportion_ci()
    out = {"n": len(x), "counts": counts, "discordant": discord, "discordant_exact_95pct": list(ci),
           "rank_correlation_change_seconds": float(spearmanr(x, y).statistic)}
    if primary:
        rng = np.random.default_rng(20772)
        draw = rng.integers(len(x), size=(4999, len(x)))
        ranks = [rankdata(v[draw], axis=1) for v in (x, y)]
        a, b = [v-v.mean(axis=1, keepdims=True) for v in ranks]
        corr = (a*b).sum(axis=1)/np.sqrt((a*a).sum(axis=1)*(b*b).sum(axis=1))
        out["paired_bootstrap_rho_95pct"] = np.quantile(corr, [.025,.975]).tolist()
    return out


def analyze(path):
    records, wrist_keys = get_rows(path)
    counts = Counter(key for key, _, _ in records)
    included = [(key, measures(values)) for key, flag, values in records if flag]
    assert max(counts.values()) == 2 and sum(v==2 for v in counts.values()) == 1
    groups = {"highlighted_unique": [m for key, m in included if counts[key] == 1],
              "retaining_earlier_duplicate": list(dict(reversed(included)).values()),
              "retaining_later_duplicate": list(dict(included).values()),
              "all_highlighted_rows": [m for _,m in included]}
    result = {"source_sha256": SHA, "behavioral_rows": len(records), "distinct_behavioral_serials": len(counts),
              "wrist_rows": len(wrist_keys), "distinct_wrist_serials": len(set(wrist_keys)),
              "highlighted_behavioral_outcome_rows": len(included), "published_faster_pct": {"jebsen":14.3,"peg":18.7}}
    for name, rows in groups.items():
        result[name] = {"n_rows": len(rows), "outcomes": {
            k:summarize([m[k] for m in rows if m[k] is not None]) for k in rows[0]},
            "joint": joint(rows, name=="highlighted_unique")}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("result.json"))
    args = parser.parse_args()
    obtain(args.workbook, args.fetch)
    args.out.write_text(json.dumps(analyze(args.workbook), indent=2, allow_nan=False)+"\n")
