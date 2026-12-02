"""Independently recover the rank order from Figure 4 bar geometry and verify exact tails."""
import argparse
import itertools
import json
import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image
from scipy.stats import mannwhitneyu, rankdata


def figure_heights(pdf):
    with tempfile.TemporaryDirectory() as scratch:
        prefix = Path(scratch) / "figure"
        subprocess.run(["pdfimages","-f","35","-l","35","-j",str(pdf),str(prefix)],check=True)
        with Image.open(prefix.with_name("figure-000.jpg")) as fig:
            assert fig.size == (540,595)
            pixels = np.array(fig.convert("L"))
    heights = []
    for x in [133,177,221,265,309,353,397,441,485]:
        # Median across the middle of the bar suppresses JPEG speckle. Count the
        # connected ink above or below the two-pixel zero line, excluding labels.
        ink = np.median(pixels[:,x-5:x+6],axis=1) < 110
        top, bottom = 230,231
        assert ink[top] and ink[bottom]
        while ink[top-1]:
            top -= 1
        while ink[bottom+1]:
            bottom += 1
        heights.append(231-bottom if bottom>231 else 230-top)
    return np.array(heights,dtype=float)


def near(left,right):
    assert np.allclose(left,right,atol=1e-10,rtol=0), (left,right)


def check_contrast(vals, n):
    m = len(vals)-n
    ranks = rankdata(vals)
    # An independent binary-mask enumeration uses differences in rank sums.
    scores = []
    for bits in range(1<<len(vals)):
        if bits.bit_count()==n:
            ranksum = sum(rank for j,rank in enumerate(ranks) if bits & (1<<j))
            scores.append(ranksum - n*(n+1)/2)
    scores = np.array(scores)
    observed = ranks[:n].sum()-n*(n+1)/2
    count = int((np.abs(scores-n*m/2) >= abs(observed-n*m/2)).sum())
    twice_tail = min(1.0,2*min(np.mean(scores<=observed),np.mean(scores>=observed)))
    return {"group_sizes":[n,m],"assignments":len(scores),"at_least_as_extreme":count,
            "u":observed,"pairwise_superiority":observed/(n*m),"exact_p":count/len(scores),
            "twice_smaller_tail_p":twice_tail}


def comparisons(values):
    groups = {"bilateral_vs_contralateral":list(range(3))+list(range(6,9)),
              "bilateral_vs_ipsilateral":list(range(6)),
              "bilateral_vs_pooled_unilateral":list(range(9))}
    return {k:check_contrast(values[idx],3) for k,idx in groups.items()}


def main(source,result):
    d = json.loads(result.read_text())
    raw = figure_heights(source)
    assert len(raw) == d["n_children"]
    for key,metrics in comparisons(raw).items():
        for metric,value in metrics.items():
            near(value,d["contrasts"][key][metric])
    # Vertical resolution is about 3.93 percentage points per pixel. The primary
    # analysis uses printed labels for magnitudes and the bars for independent ranks.
    groups = ("bilateral","ipsilateral","contralateral")
    for key,v in zip(groups,np.split(raw,3)):
        assert abs(np.median(v)*3.93-d["median_mli_percent"][key]) < 5
    for key,value in d["contrasts"].items():
        secondary = (np.median(raw[3:]) if key.endswith("pooled_unilateral")
                     else np.median(raw[3:6] if key.endswith("ipsilateral") else raw[6:]))
        assert abs((np.median(raw[:3])-secondary)*3.93-value["median_difference_percentage_points"]) < 5
    tied = [np.flatnonzero(raw==v) for v in set(raw) if np.sum(raw==v)>1]
    assert len(tied)==2 and all(len(indices)==2 for indices in tied)
    variants=[]
    for orders in itertools.product((-1,0,1),repeat=len(tied)):
        v=raw.copy()
        for indices,order in zip(tied,orders):
            v[indices[1]] += 0.1*order
        variants.append(comparisons(v))
    assert len(variants)==d["possible_rounding_orderings"]
    for key, bounds in d["rounding_ranges"].items():
        for metric, span in bounds.items():
            values=[case[key][metric] for case in variants]
            near((min(values),max(values)),span)
    p=mannwhitneyu(raw[:3],raw[6:],method="asymptotic",use_continuity=False).pvalue
    near(p,d["bilateral_contralateral_normal_no_continuity"]["two_sided_p"])
    near(2/math.comb(6,3),d["two_sided_3v3_lower_bound"])
    print("PASS: figure bar ranks, exact tails, both two-sided conventions and all rounding orders.")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    p.add_argument("result",type=Path)
    args=p.parse_args()
    main(args.pdf,args.result)
