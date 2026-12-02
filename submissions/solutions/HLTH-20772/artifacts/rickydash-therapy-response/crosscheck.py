"""Independent article-table and manually counted Figure 2 reconstruction."""
import argparse
import hashlib
import itertools
import json
import math
import statistics
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

from scipy.special import betaincinv

XML_URL = "https://www.frontiersin.org/journals/neurology/articles/10.3389/fneur.2021.660780/xml/nlm"
XML_SHA = "46ca104abe7b8959cbcc73a92c5fd48bac75913c06e1cd25c4816eff85a1db09"
ARMS = ("CIMT", "HABIT")
CATEGORIES = ("ipsilateral", "bilateral", "contralateral")
# Visual count of circles at or above 5 on Fig. 2. Only aggregate cells are stored.
OBSERVED_POSITIVES = [[2, 0, 3], [9, 2, 0]]


def table_denominators(xml):
    if hashlib.sha256(xml.read_bytes()).hexdigest() != XML_SHA:
        raise ValueError("Article XML differs from the pinned version")
    article = ET.parse(xml)
    table = next(t for t in article.findall(".//table-wrap") if t.findtext("label") == "Table 1")
    rows = [["".join(c.itertext()) for c in r] for r in table.findall(".//tr")]
    assert rows[0] == ["", "CIMT group", "HABIT group"]
    cells = {r[0].lower(): list(map(int,r[1:])) for r in rows if r[0].lower() in CATEGORIES}
    body = " ".join("".join(p.itertext()) for p in article.findall(".//body//p"))
    assert "Five participants in the CIMT group and 11 in the HABIT group reached the SDD" in body
    assert "at least 5 units" in body
    assert "39 for CIMT, 40 for HABIT" in body
    return [[cells[label][arm] for label in CATEGORIES] for arm in (0,1)]


def close(actual, expected):
    assert abs(actual-expected) < 1e-11, (actual,expected)


def individual_scores(sizes, events, alpha, strength=0, min_size=0):
    arm_losses, subgroup_losses = [], []
    for ns, es in zip(sizes, events):
        trial = [(j, y) for j, (n, s) in enumerate(zip(ns,es)) for y in [1]*s+[0]*(n-s)]
        for i, (label, y) in enumerate(trial):
            if ns[label] < min_size:
                continue
            training = trial[:i] + trial[i+1:]
            outcomes = [t for k,t in training if k==label]
            arm_rate = (sum(t for k,t in training)+alpha)/(len(training)+2*alpha)
            if strength:
                group_rate = (sum(outcomes)+strength*arm_rate)/(len(outcomes)+strength)
            else:
                group_rate = (sum(outcomes)+alpha)/(len(outcomes)+2*alpha)
            arm_losses.append((y-arm_rate)**2)
            subgroup_losses.append((y-group_rate)**2)
    a,b = statistics.mean(arm_losses),statistics.mean(subgroup_losses)
    return len(arm_losses),a,b,a-b


def inside_arm(ns, wins):
    for es in itertools.product(*(range(min(n,wins)+1) for n in ns)):
        if sum(es)==wins:
            weight=math.prod(math.comb(n,e) for n,e in zip(ns,es))
            yield list(es),weight


def main(xml, result):
    sizes = table_denominators(xml)
    d = json.loads(result.read_text())
    assert list(map(sum,sizes)) == [40,39]
    assert d["threshold_aha_units"] == 5 and d["n"] == 79
    for arm,ns,es in zip(ARMS,sizes,OBSERVED_POSITIVES):
        for name,n,s in zip(CATEGORIES,ns,es):
            cell=d["arms"][arm][name]
            assert (cell["n"],cell["reached_threshold"]) == (n,s)
            close(s/n,cell["proportion"])
            lo = betaincinv(s,n-s+1,0.025) if s else 0
            hi = betaincinv(s+1,n-s,0.975) if s<n else 1
            close(lo,cell["exact_95"][0])
            close(hi,cell["exact_95"][1])
    models=[(d["primary_jeffreys"],0.5,0,0), (d["sensitivities"]["raw"],0,0,0),
            (d["sensitivities"]["laplace"],1,0,0),
            (d["sensitivities"]["five_child_arm_prior"],0.5,5,0),
            (d["sensitivities"]["score_cells_n_at_least_4"],0.5,0,4)]
    for report,alpha,strength,min_size in models:
        scores=individual_scores(sizes,OBSERVED_POSITIVES,alpha,strength,min_size)
        for name,value in zip(("n_scored","arm_brier","arm_and_class_brier","brier_gain"),scores):
            close(value,report[name])
    observed=models[0][0]["brier_gain"]
    margins=[list(inside_arm(ns,sum(es))) for ns,es in zip(sizes,OBSERVED_POSITIVES)]
    numerator,denominator,tables=0,0,0
    for (c,wc),(h,wh) in itertools.product(*margins):
        gain=individual_scores(sizes,[c,h],0.5)[-1]
        if gain>=observed-1e-12:
            numerator+=wc*wh
        denominator+=wc*wh
        tables+=1
    exact=d["exact_test"]
    assert (numerator,denominator,tables)==(exact["weighted_assignments_at_least_as_favorable"],
                                            exact["weighted_assignments"],exact["distinct_tables"])
    close(numerator/denominator,exact["conditional_one_sided_p"])
    print("PASS: published thresholds and denominators, six visual counts, all held-out scores and exact conditional tail.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("xml",type=Path)
    p.add_argument("result",type=Path)
    p.add_argument("--fetch",action="store_true")
    a=p.parse_args()
    if a.fetch:
        subprocess.run(["curl","-fLsS","--retry","2","--max-time","90",XML_URL,"-o",str(a.xml)],check=True)
    main(a.xml,a.result)
