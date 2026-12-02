"""Independent verification from CSV column positions, article text and radial Fourier series."""
import argparse
import csv
from collections import Counter
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
from scipy.special import j0, j1, jn_zeros
from scipy.stats import binom


def fraction_above(k, n, probability):
    return sum(math.comb(n, j) * probability**j * (1 - probability)**(n-j)
               for j in range(k, n+1))


def inverse_tail(k, n, target):
    low, high = 0., 1.
    for _ in range(55):
        mid = (low + high) / 2
        if fraction_above(k, n, mid) < target:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def quantile(values, fraction):
    data = sorted(values)
    pos = fraction * (len(data) - 1)
    k = math.floor(pos)
    return data[k] + (pos - k) * (data[math.ceil(pos)] - data[k])


def calibrated(counts):
    # Full Holm step-down computed with integer comparisons on the MC rank grid.
    rejected = 0
    for i, b in enumerate(sorted(counts)):
        if (len(counts) - i) * (b + 1) * 20 > 100001:
            break
        rejected += 1
    return rejected


def separated_series(n, radius, roots):
    # Expand the radial density in J0 eigenfunctions on a disk larger than its support.
    edge = n + 1
    terms = (2 * radius / edge) * j1(roots * radius / edge) * j0(roots / edge)**n
    terms /= roots * j1(roots)**2
    return max(0., min(1., 1 - float(terms.sum())))


def verify(source, result):
    with ZipFile(source / "supplement.zip") as z:
        csv_data = z.read("PATECG supplementary/finalPATclassification.csv")
        assert hashlib.sha256(csv_data).hexdigest() == "5cd90a1c2f7f26fac3e9b1bb146cd072ca00e30ca3af5214eaaaa083aa517c37"
        code = z.read("PATECG supplementary/s02_PATscoring.m").decode()
        null_code = z.read("PATECG supplementary/nullGenerator_PAT.m").decode()
        assert re.search(r'nIterations\s*=\s*100000;', code)
        assert 'thetaVec  = 2*pi*(delayVec./periodVec)' in code
        assert 'delay_sim = rand(size(delay)) .* period;' in null_code
        assert 'delay_sim = rand(size(delay)) .* 1000 - 200;' in null_code
    article = ElementTree.parse(source / "article.xml")
    text = " ".join(" ".join("".join(p.itertext()).split()) for p in article.iter("p"))
    for detail in ("91 consenting adult volunteers", "84 (92%) participants",
                   "Fourteen participants (16.7%)", "ten were classified as interoceptive across all eight",
                   "13 participants in our sample (15.5%)", "eleven of our interoceptive participants (13.1%)"):
        assert detail in text, detail
    head, *rows = csv.reader(io.StringIO(csv_data.decode("utf-8-sig")))
    people = [r for r in rows if r[0]]
    footer, = [r for r in rows if not r[0]]
    assert sum(bool(x) for x in footer) == 8 and len(set(r[0] for r in people)) == 91
    root = "meanResultantLength_values_vibration_observed_unweighted_fixed"
    screened = [r for r in people if Fraction(r[head.index(root)]) > Fraction(33, 100)]
    pars = [(i, name.split("_pValueEmp_")[1]) for i, name in enumerate(head) if "_pValueEmp_PAT_" in name]
    observed_pair = [i for i, (_, name) in enumerate(pars) if "observed_unweighted" in name]
    totals, histogram = Counter(), Counter()
    per_name = {name: [0, 0] for _, name in pars}
    # Store only aggregate checks. All row-level arrays are transient.
    events = []
    bounds = {name: [0, 0] for name in ["any_eight_nominal", "all_eight_nominal",
                                         "any_eight_Bonferroni", "any_observed_unweighted_Bonferroni"]}
    for row in screened:
        b = [int(Fraction(row[i]) * 100000) for i, _ in pars]
        flags = [row[head.index(head[i].replace("_pValueEmp_", "_signifFlag_"))] == "1" for i, _ in pars]
        assert flags == [x < 5000 for x in b]
        for j, (_, name) in enumerate(pars):
            per_name[name][0] += flags[j]
            per_name[name][1] += (b[j]+1)*160 <= 100001
        any_sig, adjusted, all_sig = any(flags), calibrated(b) > 0, all(flags)
        events.append(any_sig)
        pair = [b[i] for i in observed_pair]
        calls = dict(any_eight_nominal=any_sig, any_eight_Bonferroni=adjusted,
                     all_eight_nominal=all_sig, both_Bonferroni_and_all_eight=adjusted and all_sig,
                     lost_under_eight_route_adjustment=any_sig and not adjusted,
                     any_observed_unweighted_nominal=min(pair) < 5000,
                     both_observed_unweighted_nominal=max(pair) < 5000,
                     any_observed_unweighted_Bonferroni=calibrated(pair) > 0)
        totals.update(calls)
        histogram[sum(flags)] += 1
        for name, counts, cutoff, combine in [
            ("any_eight_nominal", b, .05, any), ("all_eight_nominal", b, .05, all),
            ("any_eight_Bonferroni", b, .00625, any),
            ("any_observed_unweighted_Bonferroni", pair, .025, any),
        ]:
            tail = .05 / (2 * len(screened) * 8)
            bounds[name][0] += combine(binom.cdf(v, 100000, cutoff) <= tail for v in counts)
            bounds[name][1] += combine(binom.sf(v-1, 100000, cutoff) >= tail for v in counts)
    out = result["classifications"]
    assert result["participant_rows"] == len(people) and result["unkeyed_footer_rows"] == 1
    assert out["n"] == len(screened) == 84 and out["Monte_Carlo_95_simultaneous_count_ranges"] == bounds
    assert [histogram[i] for i in range(9)] == out["route_count_histogram"] == [70,0,0,0,1,1,1,1,10]
    assert totals["any_observed_unweighted_nominal"] == 13 and totals["both_observed_unweighted_nominal"] == 11
    assert out["any_positive_among_screen_exclusions"] == sum(
        any(Fraction(r[i]) < Fraction(1, 20) for i, _ in pars) for r in people if r not in screened)
    for i, name in pars:
        pub = out["route_totals"][name]
        assert per_name[name] == [pub["nominal"], pub["adjusted_cutoff"]]
        assert per_name[name][0] == int(footer[head.index(head[i].replace("_pValueEmp_", "_signifFlag_"))])
    for name, k in totals.items():
        pub = out["per_person_rules"][name]
        n = len(screened)
        exact = [100 * inverse_tail(k, n, .025) if k else 0,
                 100 * inverse_tail(k+1, n, .975) if k<n else 100]
        assert pub["count"] == k and pub["n"] == n and abs(pub["percent"]-100*k/n) < 6e-8
        assert np.allclose(exact, pub["exact_95_percent"], atol=6e-8, rtol=0)
    for name, group in [("vibration_all", people), ("vibration_screened", screened)]:
        offsets = []
        for row in group:
            angle = float(row[head.index("meanResultantAngle_values_vibration_observed_unweighted_fixed")])
            offsets.append(1000 * math.atan2(math.sin(angle), math.cos(angle)) / (2*math.pi))
        absolute = list(map(abs, offsets))
        pub = result[name]
        assert pub["n"] == len(group) and pub["farther_than_125_ms"] == sum(x>125 for x in absolute)
        assert np.allclose([quantile(offsets,.5), quantile(absolute,.5), quantile(absolute,.25), quantile(absolute,.75)],
                           [pub["median_signed_ms"], pub["median_absolute_ms"], *pub["quartiles_absolute_ms"]],
                           rtol=0, atol=6e-8)
        if name == "vibration_screened":
            assert pub["any_cardiac_positive_farther_than_125_ms"] == sum(y and x>125 for x,y in zip(absolute, events))

    roots = jn_zeros(0, 480)
    validated = 0
    for name, pub in result["unweighted_null_verification"].items():
        digest = hashlib.sha256()
        discrepancies = []
        outside = disagreements = 0
        for row in people:
            n = int(row[head.index("nTrials_" + name)])
            radius = n * float(row[head.index("meanResultantLength_values_" + name)])
            theory = separated_series(n, radius, roots)
            assert abs(theory - separated_series(n, radius, roots[:240])) < 1e-9
            digest.update(struct.pack(">I", round(theory * 10**7)))
            obs = Fraction(row[head.index("meanResultantLength_pValueEmp_" + name)])
            hits = int(obs * 100000)
            tail = .05 / (2 * len(people) * 3)
            outside += min(binom.cdf(hits, 100000, theory), binom.sf(hits-1, 100000, theory)) < tail
            disagreements += (theory < .05) != (obs < Fraction(1,20))
            discrepancies.append(abs(theory-float(obs)))
            validated += 1
        assert digest.hexdigest() == pub["rounded_tail_digest"] and len(people) == pub["n"]
        assert pub["outside_simultaneous_MC_interval"] == outside == 0 and pub["different_05_flags"] == disagreements == 0
        assert abs(pub["max_abs_p_difference"] - max(discrepancies)) < 6e-8
    print(f"Verified {validated} analytic tails, 672 cardiac probabilities, source counts, confidence intervals and external control summaries.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    verify(args.source_directory, json.loads(args.result.read_text()))
