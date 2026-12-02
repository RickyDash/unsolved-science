"""Read blinded AHA change markers and validate held-out responder probabilities."""
import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from fractions import Fraction as F
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.stats import binomtest

SOURCE = "https://www.frontiersin.org/journals/neurology/articles/10.3389/fneur.2021.660780/pdf"
SHA = "67256f6319881b5213827098cd1e2d40917461495b060f6db8644630d4aa4be3"
ARMS = ("CIMT","HABIT")
CLASSES = ("ipsilateral","bilateral","contralateral")


def read_marker_grid(pdf):
    if hashlib.sha256(pdf.read_bytes()).hexdigest()!=SHA:
        raise ValueError("Unexpected source PDF digest")
    with tempfile.TemporaryDirectory() as folder:
        prefix = Path(folder)/"figure"
        subprocess.run(["pdfimages","-f","8","-l","8","-j",str(pdf),str(prefix)],check=True)
        with Image.open(prefix.with_name("figure-000.jpg")) as im:
            if im.size!=(1458,1119):
                raise ValueError("Unexpected Figure 2 dimensions")
            pixels=np.asarray(im.convert("L"))
    rows=[]
    for center in (184,322,460,836,976,1114):
        counts={}
        for change in range(-6,15):
            y=round(758.5-42.9*change)  # Read from the 0 and 14 axis ticks.
            ink=pixels[y-8:y+9,center-51:center+52]<95
            # A circle has an upper and a lower arc. Mean lines occupy only one band.
            x=np.flatnonzero(ink[:6].any(axis=0) & ink[-6:].any(axis=0))
            if x.size:
                width=x[-1]-x[0]+1
                number=1+round((width-13)/12.9)
                if abs(width-(13+12.9*(number-1)))>2.2:
                    raise ValueError("Unexpected marker spacing")
                counts[change]=number
        rows.append(counts)
    return rows


def arm_losses(sizes, responders, smoothing, shrinkage=0, min_evaluation_size=0):
    """Summed leave-one-child-out losses of the arm and arm-by-class rules."""
    total_n,total_s=sum(sizes),sum(responders)
    arm_loss,model_loss=F(0),F(0)
    for n,s in zip(sizes,responders):
        if n<min_evaluation_size:
            continue
        for y,count in ((0,n-s),(1,s)):
            if not count:
                continue
            arm_p=(total_s-y+smoothing)/(total_n-1+2*smoothing)
            if shrinkage:
                class_p=(s-y+shrinkage*arm_p)/(n-1+shrinkage)
            else:
                class_p=(s-y+smoothing)/(n-1+2*smoothing)
            arm_loss+=count*(arm_p-y)**2
            model_loss+=count*(class_p-y)**2
    return arm_loss,model_loss


def scores(sizes, responders, smoothing, shrinkage=0, min_evaluation_size=0):
    losses=[arm_losses(n,s,smoothing,shrinkage,min_evaluation_size) for n,s in zip(sizes,responders)]
    count=sum(n for arm in sizes for n in arm if n>=min_evaluation_size)
    baseline,model=[sum(col)/count for col in zip(*losses)]
    return {"n_scored":count,"arm_brier":float(baseline),"arm_and_class_brier":float(model),
            "brier_gain":float(baseline-model)}


def gain_distribution(sizes,total_responders):
    total=sum(sizes)
    outcomes=[]
    for s0 in range(min(sizes[0],total_responders)+1):
        for s1 in range(min(sizes[1],total_responders-s0)+1):
            s2=total_responders-s0-s1
            if s2>sizes[2]:
                continue
            counts=(s0,s1,s2)
            a,b=arm_losses(sizes,counts,F(1,2))
            multiplicity=math.prod(math.comb(n,s) for n,s in zip(sizes,counts))
            outcomes.append((a-b,multiplicity))
    assert sum(w for _,w in outcomes)==math.comb(total,total_responders)
    return outcomes


def exact_test(sizes,responders):
    observed=sum(a-b for a,b in (arm_losses(n,s,F(1,2)) for n,s in zip(sizes,responders)))
    c,h=[gain_distribution(n,sum(s)) for n,s in zip(sizes,responders)]
    numerator=sum(wc*wh for gc,wc in c for gh,wh in h if gc+gh>=observed)
    denominator=math.prod(math.comb(sum(n),sum(s)) for n,s in zip(sizes,responders))
    return {"weighted_assignments_at_least_as_favorable":numerator,"weighted_assignments":denominator,
            "distinct_tables":len(c)*len(h),"conditional_one_sided_p":numerator/denominator}


def analyze(pdf):
    rows=read_marker_grid(pdf)
    size=[sum(r.values()) for r in rows]
    success=[sum(n for score,n in r.items() if score>=5) for r in rows]
    sizes=[size[:3],size[3:]]
    counts=[success[:3],success[3:]]
    if sizes!=[[26,7,7],[30,6,3]] or list(map(sum,counts))!=[5,11]:
        raise ValueError("Figure does not reproduce Table 1 and the published threshold totals")
    cells={}
    for arm,nrow,srow in zip(ARMS,sizes,counts):
        cells[arm]={}
        for label,n,s in zip(CLASSES,nrow,srow):
            interval=binomtest(s,n).proportion_ci()
            cells[arm][label]={"n":n,"reached_threshold":s,"proportion":s/n,
                               "exact_95":[float(interval.low),float(interval.high)]}
    return {"source_sha256":SHA,"visit":"immediate post-treatment minus pre-treatment",
            "threshold_aha_units":5,"n":sum(size),"arms":cells,
            "primary_jeffreys":scores(sizes,counts,F(1,2)),"exact_test":exact_test(sizes,counts),
            "sensitivities":{"laplace":scores(sizes,counts,F(1)),"raw":scores(sizes,counts,F(0)),
                             "five_child_arm_prior":scores(sizes,counts,F(1,2),shrinkage=5),
                             "score_cells_n_at_least_4":scores(sizes,counts,F(1,2),min_evaluation_size=4)}}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf",type=Path)
    ap.add_argument("--fetch",action="store_true")
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    if a.fetch:
        subprocess.run(["curl","-fLsS","--retry","2","--max-time","90",SOURCE,"-o",str(a.pdf)],check=True)
    a.out.write_text(json.dumps(analyze(a.pdf),indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
