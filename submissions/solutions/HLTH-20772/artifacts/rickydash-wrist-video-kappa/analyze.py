"""Reconstruct binary agreement and bound high individual scores from printed moments."""
import argparse
from decimal import Decimal as D
import json
from pathlib import Path
import re
import subprocess

from sources import source_bytes


def read_page(pdf, page, layout="raw"):
    cmd = ["pdftotext", "-f", str(page), "-l", str(page), "-" + layout, "-", "-"]
    data = subprocess.run(cmd, input=pdf, capture_output=True, check=True).stdout
    return " ".join(data.decode("utf-8").split())


def extract_journal(pdf):
    methods = read_page(pdf, 4)
    if "0.81 to 1.0 = excellent" not in methods or "absence or presence of movement matched" not in methods:
        raise ValueError("Unexpected definition of the reference or the category scale")
    n_td = int(re.search(r"group with typical development consisted of (\d+) participants", methods)[1])
    n_hcp = int(re.search(r"HCP group consisted of (\d+) participants", methods)[1])
    page = read_page(pdf, 5)
    if "VM > 2.0 counts per epoch" not in page:
        raise ValueError("Unexpected sensor threshold")
    validity = page.split("Criterion Validity of Accelerometry ")[1].split("Known-Groups Validity")[0]
    typical, hemiparetic = validity.split("Among the participants with HCP")
    result = {}
    for group, paragraph, arm, n in [
        ("typical", typical, "nondominant", n_td), ("hcp", hemiparetic, "hemiparetic", n_hcp)
    ]:
        proportions = re.findall(r"(\d+\.\d+)% \[(\d+\.\d+)%\]", paragraph)
        kappas = re.findall(r"(0\.\d+) \[(0\.\d+)\]", paragraph)
        if len(proportions) != 3 or len(kappas) != 2:
            raise ValueError(f"Ambiguous extraction of {group} arm means and SDs")
        arms = {}
        for name, (p, s), (k, u) in zip(("dominant", arm), proportions[:2], kappas, strict=True):
            arms[name] = summarize_arm(p, s, k, u)
        result[group] = {"n": n, "arms": arms, "both_arms_agreement_percent": float(proportions[2][0]),
                         "both_arms_implied_pabak": float(D(proportions[2][0])/50 - 1)}
    return result


def rounded(value):
    number = D(value)
    half_step = D(1).scaleb(number.as_tuple().exponent) / 2
    return number - half_step, number + half_step


def intersects(first, second):
    return max(first[0], second[0]) <= min(first[1], second[1])


def summarize_arm(p, sd, k, k_sd):
    mean_bounds = [v / 50 - 1 for v in rounded(p)]
    sd_bounds = [v / 50 for v in rounded(sd)]
    pabak = D(p) / 50 - 1
    return {"agreement_percent": float(p), "agreement_sd_percent": float(sd),
            "reported_pabak": float(k), "reported_pabak_sd": float(k_sd),
            "implied_pabak": float(pabak), "implied_pabak_sd": float(D(sd) / 50),
            "mean_rounding_envelope": list(map(float, mean_bounds)),
            "sd_rounding_envelope": list(map(float, sd_bounds)),
            "reported_minus_implied_pabak": float(D(k) - pabak),
            "agreement_percent_required_by_reported_pabak": float(50 * (1 + D(k))),
            "mean_rounding_envelopes_intersect": intersects(mean_bounds, rounded(k)),
            "sd_rounding_envelopes_intersect": intersects(sd_bounds, rounded(k_sd))}


def hemiparetic_counts(n, row):
    # Both source summaries are printed to a tenth of a percentage point.
    m_upper = rounded(str(row["agreement_percent"]))[1] / 100
    s_upper = rounded(str(row["agreement_sd_percent"]))[1] / 100
    limits = {}
    for name, kappa in [("above_0.70", D("0.70")), ("at_least_0.81", D("0.81"))]:
        threshold = (1 + kappa) / 2
        if threshold <= m_upper:
            raise ValueError("This moment bound expects a cutoff above the rounded mean")
        by_divisor = {}
        for divisor_name, divisor in [("sample", n-1), ("population", n)]:
            # If k scores reach threshold, the smallest possible total squared deviation
            # is n*k*(threshold-mean)^2/(n-k). Include equality to allow every rounding tie.
            feasible = [k for k in range(n)
                        if n*k*(threshold-m_upper)**2 <= divisor*s_upper**2*(n-k)]
            by_divisor[divisor_name] = max(feasible)
        limits[name] = {"agreement_cutoff": float(threshold), "count_upper_by_sd_divisor": by_divisor,
                        "minimum_count_failing": n-max(by_divisor.values())}
    return limits


def thesis_at_two(pdf):
    # Figures 9 and 10 print three bars per arm in the legend order 0, 4.88, 2.0.
    p_text = read_page(pdf, 57, "layout")
    k_text = read_page(pdf, 58, "layout")
    for text, caption in [(p_text, "Figure 9."), (k_text, "Figure 10.")]:
        if caption not in text or "At zero At 4.88 At 2.0" not in text:
            raise ValueError("Unexpected thesis figure or bar ordering")
    percentages = re.findall(r"(?<![\d.])(\d{2}\.\d{2,3}) (\d{2}\.\d{2}) (\d{2}\.\d{2})(?!\d)", p_text)
    kappas = re.findall(r"(0\.\d{3,4}) (0\.\d{3}) (0\.\d{3})(?!\d)", k_text)
    # Poppler layout sorts lines by height: dominant, combined, hemiparetic.
    if len(percentages) != 3 or len(kappas) != 3:
        raise ValueError("Cannot identify the three figure groups")
    out = {}
    for index, name in [(0, "dominant"), (2, "hemiparetic")]:
        p, k = D(percentages[index][2]), D(kappas[index][2])
        out[name] = {"agreement_percent": float(p), "reported_pabak": float(k),
                     "implied_pabak": float(p / 50 - 1)}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal")
    parser.add_argument("--thesis")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    groups = extract_journal(source_bytes("journal", args.journal))
    affected = groups["hcp"]["arms"]["hemiparetic"]
    typical = groups["typical"]["arms"]["nondominant"]
    def diff(a, b):
        return float(D(str(a))-D(str(b)))
    lo, hi = affected["mean_rounding_envelope"]
    tlo, thi = typical["mean_rounding_envelope"]
    result = {"journal": groups,
              "hemiparetic_minus_typical_nondominant": {
                  "reported_pabak_gap": diff(affected["reported_pabak"], typical["reported_pabak"]),
                  "implied_pabak_gap": diff(affected["implied_pabak"], typical["implied_pabak"]),
                  "implied_gap_rounding_envelope": [diff(lo, thi), diff(hi, tlo)]},
              "hcp_hemiparetic_count_bounds": hemiparetic_counts(groups["hcp"]["n"], affected),
              "thesis_2_count_historical_comparison": thesis_at_two(source_bytes("thesis", args.thesis))}
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
