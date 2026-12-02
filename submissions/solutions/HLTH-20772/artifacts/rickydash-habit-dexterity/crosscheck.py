"""Independent OOXML, rank and denominator checks for released functional tests."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import correlation, mean
from xml.etree import ElementTree as E
from zipfile import ZipFile

import numpy as np


def read(path):
    with ZipFile(path) as z:
        styles = E.fromstring(z.read("xl/styles.xml"))
        strings = ["".join(n.itertext()) for n in E.fromstring(z.read("xl/sharedStrings.xml"))]
        sheet = E.fromstring(z.read("xl/worksheets/sheet2.xml"))
    fills = styles.find("{*}fills")
    marked_ids = {i for i, f in enumerate(fills) if f.find(".//{*}fgColor[@theme='5']") is not None}
    marked_styles = {i for i,f in enumerate(styles.find("{*}cellXfs")) if int(f.get("fillId","0")) in marked_ids}
    records = []
    for row in sheet.findall(".//{*}sheetData/{*}row"):
        values, colored = {}, set()
        for cell in row.findall("{*}c"):
            col = re.match("[A-Z]+", cell.get("r"))[0]
            attr = cell.get("t")
            v = cell.findtext("{*}v")
            if attr == "s" and v is not None:
                values[col] = strings[int(v)]
            elif attr in (None, "n") and v is not None:
                values[col] = float(v)
            if int(cell.get("s","0")) in marked_styles:
                colored.add(col)
        if isinstance(values.get("A"), float):
            records.append((values, set("PQTW").issubset(colored)))
    return records


def eligible(rows, cols):
    return [r for r in rows if all(isinstance(r.get(c),float) for c in cols)]


def summarize(rows, cols, mean_score=False):
    fitted = eligible(rows, cols)
    n = len(cols)//2
    return [(sum(r[k] for k in cols[:n])/(n if mean_score else 1),
             sum(r[k] for k in cols[n:])/(n if mean_score else 1)) for r in fitted]


def ranks(v):
    sorted_v = sorted(v)
    return [(sorted_v.index(a)+1 + sum(b <= a for b in sorted_v))/2 for a in v]


def main(path, output):
    records = read(path)
    counts = Counter(r["A"] for r, _ in records)
    rows = [r for r, h in records if h]
    assert len(records) == output["behavioral_rows"] and len(rows) == output["highlighted_behavioral_outcome_rows"]
    groups = {
        "all_highlighted_rows": rows,
        "highlighted_unique": [r for r in rows if counts[r["A"]]==1],
        "retaining_earlier_duplicate": [r for i,r in enumerate(rows) if all(x["A"]!=r["A"] for x in rows[:i])],
        "retaining_later_duplicate": [r for i,r in enumerate(rows) if all(x["A"]!=r["A"] for x in rows[i+1:])],
    }
    for name, group in groups.items():
        out = output[name]
        panels = {"seven_tasks": ("BDFHJLNCEGIKMO",False),
                  "six_without_writing": ("DFHJLNEGIKMO",False), "two_peg_trials": ("RSUV",True),
                  "cached_jebsen": ("PQ",False), "cached_peg": ("TW",False)}
        for k,(cols,avg) in panels.items():
            pairs = summarize(group,cols,avg)
            pre,post = zip(*pairs)
            expected = out["outcomes"][k]
            assert len(pairs) == expected["n"]
            np.testing.assert_allclose([mean(pre),mean(post),mean([100*(1-b/a) for a,b in pairs]),100*(1-mean(post)/mean(pre))],
                [expected[z] for z in ("pre_mean","post_mean","mean_individual_reduction_pct","reduction_in_mean_time_pct")],atol=1e-9)
        both = eligible(group, "BCDEFGHIJKLMNORSUV")
        a=[b-e for b,e in summarize(both,panels["seven_tasks"][0])]
        b=[v-w for v,w in summarize(both,"RSUV",True)]
        c=Counter((np.sign(i),np.sign(j)) for i,j in zip(a,b))
        assert [c[k] for k in [(1,1),(1,-1),(-1,1),(-1,-1)]] == [out["joint"]["counts"][k] for k in ("both_shorter","jebsen_only","peg_only","both_longer")]
        np.testing.assert_allclose(correlation(ranks(a),ranks(b)),out["joint"]["rank_correlation_change_seconds"],atol=1e-10)
    print("Independent XML style decoding, scoring, both denominators, four identity policies and joint change counts agree.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook",type=Path)
    parser.add_argument("result",type=Path,nargs="?",default=Path("result.json"))
    args=parser.parse_args()
    main(args.workbook,json.loads(args.result.read_text()))
