"""Finite-sample inference for Carneiro et al.'s printed finger-sequence learning scores."""
import argparse
import hashlib
import json
import math
import statistics
import subprocess
from itertools import combinations, product
from pathlib import Path

URL = "https://discovery.ucl.ac.uk/id/eprint/10103859/1/EJPN_2019_292_R2%20%281%29%20for%20REF.pdf"
DIGEST = "3f96ddf2be4eb7f98a5c24defadd8564580294b1736d497570730904068f03ec"
# Numeric labels above the nine bars, Figure 4A, PDF page 35. Preserve no individual identifiers.
LABELS = {"bilateral": [138, 700, 33], "ipsilateral": [0, 33, 9], "contralateral": [9, -19, 26]}


def twice_u(first, second):
    return sum(2 * (a > b) + (a == b) for a in first for b in second)


def compare(first, second):
    n, m = len(first), len(second)
    scores = first + second
    u2 = twice_u(first, second)
    center2 = n * m
    permutations = []
    for choice in combinations(range(len(scores)), n):
        group = set(choice)
        assigned = [scores[i] for i in choice]
        rest = [v for i, v in enumerate(scores) if i not in group]
        permutations.append(twice_u(assigned, rest))
    tail = sum(abs(u-center2) >= abs(u2-center2) for u in permutations)
    smaller_tail = min(sum(u <= u2 for u in permutations), sum(u >= u2 for u in permutations))
    return {
        "group_sizes": [n, m], "u": u2/2, "pairwise_superiority": u2/(2*n*m),
        "median_difference_percentage_points": statistics.median(first)-statistics.median(second),
        "at_least_as_extreme": tail, "assignments": len(permutations),
        "exact_p": tail/len(permutations),
        "twice_smaller_tail_p": min(1.0, 2*smaller_tail/len(permutations)),
    }


def contrasts(groups):
    b, i, c = (groups[key] for key in ("bilateral","ipsilateral","contralateral"))
    return {"bilateral_vs_contralateral": compare(b,c),
            "bilateral_vs_ipsilateral": compare(b,i),
            "bilateral_vs_pooled_unilateral": compare(b,i+c)}


def rounding_checks():
    all_cases = []
    # The 33 and 9 pairs are the only printed ties. For each, allow both strict
    # orderings and equality. Quarter points encode ranks only, never extra precision.
    for order33, order9 in product((-1,0,1), repeat=2):
        groups = {k: v.copy() for k,v in LABELS.items()}
        groups["bilateral"][2] += order33/4
        groups["contralateral"][0] += order9/4
        all_cases.append(contrasts(groups))
    metrics = ("pairwise_superiority", "exact_p", "twice_smaller_tail_p")
    return {contrast: {metric: [min(case[contrast][metric] for case in all_cases),
                                max(case[contrast][metric] for case in all_cases)]
                       for metric in metrics}
            for contrast in all_cases[0]}


def analyze(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Accepted manuscript SHA-256 differs from the pinned source")
    observed = contrasts(LABELS)
    b, c = LABELS["bilateral"], LABELS["contralateral"]
    if len(set(b+c)) != len(b+c):
        raise ValueError("Normal approximation here assumes no tied pair of scores")
    n, m = len(b), len(c)
    center = n*m/2
    z = (observed["bilateral_vs_contralateral"]["u"] - center)/math.sqrt(n*m*(n+m+1)/12)
    return {"source_sha256": DIGEST, "n_children": sum(map(len,LABELS.values())),
            "median_mli_percent": {name: statistics.median(values) for name,values in LABELS.items()},
            "contrasts": observed, "possible_rounding_orderings": 9, "rounding_ranges": rounding_checks(),
            "bilateral_contralateral_normal_no_continuity": {"z":z, "two_sided_p":math.erfc(z/math.sqrt(2))},
            "two_sided_3v3_lower_bound": 2/math.comb(6,3)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    p.add_argument("--fetch",action="store_true")
    p.add_argument("--out",required=True,type=Path)
    args = p.parse_args()
    if args.fetch:
        subprocess.run(["curl","-fLsS","--retry","2","--max-time","90",URL,"-o",str(args.pdf)],check=True)
    args.out.write_text(json.dumps(analyze(args.pdf),indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
