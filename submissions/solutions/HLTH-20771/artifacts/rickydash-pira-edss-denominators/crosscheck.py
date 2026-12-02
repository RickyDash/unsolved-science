"""Verify Table 1 from PMC HTML, using integer arrays and a different LP parameterization."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from lxml import html
from scipy.optimize import linprog

SOURCE = "https://pmc.ncbi.nlm.nih.gov/articles/PMC12477792/"
HEADERS = ["Definition", "Sensitivity", "Specificity", "NPV", "PPV", "Accuracy"]
# The Web page contains changing navigation. Pin the full displayed Table 1, including CIs.
TABLE_DIGEST = "abc5cb0c41873d3089ca468e96e144dcd17f80591a8d6ea9cf7007e649b26cc7"


def read_html(path):
    document = html.parse(str(path))
    for table in document.xpath("//table"):
        rows = [[" ".join("".join(cell.itertext()).split()) for cell in row.xpath("./td|./th")]
                for row in table.xpath(".//tr")]
        if rows and rows[0] == HEADERS:
            break
    else:
        raise ValueError("Missing clinical performance table")
    payload = json.dumps(rows, ensure_ascii=False, separators=(",",":")).encode()
    if hashlib.sha256(payload).hexdigest() != TABLE_DIGEST:
        raise ValueError("Table of published percentages has changed")
    text = " ".join("".join(document.xpath("//body")[0].itertext()).split())
    assert "4,401 (15%) of 29,410 patients" in text
    return {r[0]: np.array([float(s.split()[0]) for s in r[1:]]) for r in rows[1:]}


def counts_at_stated_totals(values, cases, n):
    tp = np.arange(cases+1)
    tn = np.arange(n-cases+1)
    tp = tp[np.abs(100*tp/cases - values[0]) <= 0.050000001]
    tn = tn[np.abs(100*tn/(n-cases) - values[1]) <= 0.050000001]
    t, z = np.meshgrid(tp, tn)
    t,z = t.ravel(),z.ravel()
    p = np.column_stack([t/cases,z/(n-cases),z/(z+cases-t),
                         t/(t+n-cases-z),(z+t)/n])
    matches = np.all(np.abs(100*p-values) <= 0.050000001, axis=1)
    return int(matches.sum()), np.column_stack([p.min(axis=0),p.max(axis=0)])


def margins(variables, lo, hi):
    # pi is the fraction with EDSS 6, q the fraction positive by PIRA, t true positives.
    pi,q,t = variables
    u = 1 - pi - q + t  # true-negative fraction
    numer = np.array([t,u,u,t,t+u])
    denom = np.array([pi,1-pi,1-q,q,1])
    return np.r_[lo*denom - numer, numer-hi*denom, t-pi,t-q,-u]


def lp_interval(values):
    lo,hi = (values-0.05)/100, (values+0.05)/100
    at_zero = margins(np.zeros(3),lo,hi)
    slopes = np.column_stack([margins(v,lo,hi)-at_zero for v in np.eye(3)])
    limits = []
    for objective in ([1,0,0],[-1,0,0]):
        fit = linprog(objective, A_ub=slopes, b_ub=-at_zero, bounds=(0,1),
                      method="highs")
        if fit.status==2:
            return None
        if not fit.success:
            raise RuntimeError(fit.message)
        limits.append(fit.x[0])
    return limits


def common(spans):
    if any(s is None for s in spans):
        return None
    a=max(s[0] for s in spans)
    b=min(s[1] for s in spans)
    return [a,b] if a<=b+1e-12 else None


def same(a,b):
    if a is None or b is None:
        assert a is None and b is None
    else:
        np.testing.assert_allclose(a,b,rtol=0,atol=2e-9)


def main(source,result):
    published=read_html(source)
    out=json.loads(result.read_text())
    assert set(published)==set(out["rows"]) and len(published)==18==out["definitions"]
    cases,n=4401,29410
    assert (out["caption"]["reached_edss_6"],out["caption"]["eligible"])==(cases,n)
    same(cases/n,out["caption"]["prevalence"])
    whole_hits=0
    feas=[]
    families={}
    for label,stats in published.items():
        result_row=out["rows"][label]
        same(stats,[result_row["printed_percent"][k] for k in HEADERS[1:]])
        number, limits=counts_at_stated_totals(stats,cases,n)
        assert number==result_row["compatible_integer_tables_at_caption_counts"]
        whole_hits+=number>0
        for j,name in enumerate(HEADERS[3:],2):
            same(limits[j],result_row["implied_by_caption_counts_and_reported_sensitivity_specificity"][name])
        bounds=lp_interval(stats)
        same(bounds,result_row["all_metric_prevalence_range"])
        if bounds:
            feas.append(bounds)
        families.setdefault(label.rsplit("-",1)[0],[]).append(bounds)
    assert whole_hits==out["definitions_compatible_at_caption_counts"]
    assert len(feas)==out["definitions_internally_feasible_at_some_prevalence"]
    same([min(x[0] for x in feas),max(x[1] for x in feas)],out["envelope_of_feasible_prevalences"])
    same(common(feas) if len(feas)==len(published) else None,out["common_prevalence_for_all_rows"])
    for family,spans in families.items():
        same(common(spans),out["common_prevalence_by_baseline_and_confirmation"][family])
    print("PASS: separate HTML source, whole-cohort integer tables, all prevalence bounds and family intersections.")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("html",type=Path)
    ap.add_argument("result",type=Path)
    ap.add_argument("--fetch",action="store_true")
    args=ap.parse_args()
    if args.fetch:
        subprocess.run(["curl","-fLsS","--retry","2","--max-time","90",SOURCE,"-o",str(args.html)],check=True)
    main(args.html,args.result)
