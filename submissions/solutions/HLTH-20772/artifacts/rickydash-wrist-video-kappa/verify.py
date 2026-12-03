"""Verify the article with pypdf, balanced 2x2 tables and a separate order-statistic bound."""
import argparse
from fractions import Fraction as F
from io import BytesIO
import json
import math
from pathlib import Path
import re
from statistics import mean, pstdev, stdev

from pypdf import PdfReader
from sources import source_bytes


def require(test, reason):
    if not test:
        raise ValueError(reason)


def same(value, expected, reason):
    require(F(str(value)) == expected, reason)


def table_kappa(p):
    # Preserve the matching fraction and balance both raters' prevalences at 1/2.
    # These cell counts implement the adjustment. They are not the observed counts.
    a = p.numerator
    b = p.denominator - a
    table = [[a, b], [b, a]]
    rows = [sum(row) for row in table]
    columns = [sum(col) for col in zip(*table)]
    total = sum(rows)
    expected = sum(F(row*col, total**2) for row, col in zip(rows, columns))
    observed = F(table[0][0]+table[1][1], total)
    return (observed-expected)/(1-expected)


def arm_values(section, label, is_unaffected):
    decimal = r"(\d+\.\d+)"
    pct_label = r"dominant \(ie, unaffected\)" if is_unaffected else label
    pct = re.search(decimal+r"% \["+decimal+r"%\] for "+pct_label+r" arm", section)
    coef = re.search(decimal+r" \["+decimal+r"\] for "+label+r" arm", section)
    require(pct and coef, "Could not read both agreement statistics for "+label)
    return F(pct[1])/100, F(pct[2])/100, F(coef[1]), F(coef[2])


def verify_arm(row, p, s, k, ks):
    calc = table_kappa(p)
    spread = (table_kappa(p+s) - table_kappa(p-s))/2
    values = {"agreement_percent": 100*p, "agreement_sd_percent": 100*s,
              "reported_pabak": k, "reported_pabak_sd": ks,
              "implied_pabak": calc, "implied_pabak_sd": spread,
              "reported_minus_implied_pabak": k-calc,
              "agreement_percent_required_by_reported_pabak": 100*(1+k)/2}
    for metric, value in values.items():
        same(row[metric], value, metric)
    margin = F(1, 2000)  # Half of 0.1 percentage point as a proportion.
    mean_range = [table_kappa(p-margin), table_kappa(p+margin)]
    # Convert the SD proportion to kappa SD using two balanced tables separated by s.
    sd_range = [table_kappa(p+s+delta)-table_kappa(p) for delta in [-margin, margin]]
    for name, bounds, printed in [("mean", mean_range, k), ("sd", sd_range, ks)]:
        require([F(str(v)) for v in row[name+"_rounding_envelope"]] == bounds, name+" limits")
        overlap = bounds[0] <= printed+F(1,200) and printed-F(1,200) <= bounds[1]
        require(overlap == row[name+"_rounding_envelopes_intersect"], name+" overlap")


def check_counts(n, p, s, result):
    m, sd = float(p), float(s)
    m_upper, s_upper = float(p+F(1,2000)), float(s+F(1,2000))
    out = {}
    for tag, threshold, strict in [("above_0.70", 0.85, True), ("at_least_0.81", 0.905, False)]:
        def passes(value):
            return value > threshold if strict else value >= threshold
        side = {}
        for name, divisor, spread in [("sample", n-1, stdev), ("population", n, pstdev)]:
            def coefficient(k):
                return math.sqrt(divisor*(n-k)/(n*k))
            # Upper limit on the kth largest observation at a given mean and SD.
            high = [m_upper+s_upper*coefficient(k) for k in range(1, n+1)]
            maximum = sum(passes(limit) for limit in high)
            expected = result[tag]["count_upper_by_sd_divisor"][name]
            require(maximum == expected, "Order-statistic upper limit disagrees")
            witnesses = {}
            for want in range(maximum + 1):
                k = want if want else n - 1
                top = m+sd*coefficient(k)
                bottom = (n*m-k*top)/(n-k)
                example = [top]*k + [bottom]*(n-k)
                require(0 <= min(example) <= max(example) <= 1, "Out-of-range witness")
                require(abs(mean(example)-m)<1e-12 and abs(spread(example)-sd)<1e-12,
                        "Witness does not attain the printed moments")
                require(sum(map(passes, example))==want, "Witness count differs from target")
                if want in (0, maximum):
                    witnesses[str(want)] = {"higher_n": k, "higher_agreement": round(top, 9),
                                            "lower_n": n-k, "lower_agreement": round(bottom, 9)}
            side[name] = {"maximum": maximum, "minimum": 0,
                          "upper_limit_for_next_order_statistic": round(high[maximum], 9),
                          "continuous_moment_witnesses": witnesses}
        require(result[tag]["minimum_count_failing"]==n-max(v["maximum"] for v in side.values()),
                "Minimum number failing")
        same(result[tag]["agreement_cutoff"], F(str(threshold)), "Agreement cutoff")
        out[tag] = side
    return out


def historical_figure(pdf, result):
    # Here the PDF content-stream order is dominant, hemiparetic, combined.
    reader = PdfReader(BytesIO(pdf))
    selected = []
    for page_i in [56, 57]:
        page = " ".join(reader.pages[page_i].extract_text().split())
        require("At zero At 4.88 At 2.0" in page, "Thesis legend order")
        before = page.rsplit("Dominant arm Hemiparetic arm Both arms", 1)[0]
        scores = re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", before)[-9:]
        require(len(scores)==9, "Thesis chart labels")
        selected.append([F(scores[2]), F(scores[5])])
    for index, label in enumerate(["dominant", "hemiparetic"]):
        p, k = selected[0][index]/100, selected[1][index]
        row = result[label]
        same(row["agreement_percent"], 100*p, "Thesis observed agreement")
        same(row["reported_pabak"], k, "Thesis printed PABAK")
        same(row["implied_pabak"], table_kappa(p), "Thesis figure cross-check")
        require(abs(k-table_kappa(p))<=F(1,2000), "Thesis figure rounding")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--journal")
    parser.add_argument("--thesis")
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = json.loads(args.result.read_text())
    page = PdfReader(BytesIO(source_bytes("journal", args.journal))).pages[4]
    text = " ".join(page.extract_text().split())
    body = text.split("Criterion Validity of Accelerometry")[1].split("Known-Groups Validity")[0]
    td, hcp = body.split("Among the participants with HCP")
    observations = {}
    for name, section, second in [("typical", td, "nondominant"), ("hcp", hcp, "hemiparetic")]:
        cohort = result["journal"][name]
        # The paired dominant-versus-other-arm t test supplies another check on sample size.
        n = int(re.search(r"\(t\s*(\d+) =", section)[1]) + 1
        require(n == cohort["n"], "Group size differs from paired degrees of freedom + 1")
        pooled = F(re.search(r"agreement for both arms\s*=\s*(\d+\.\d+)%", section)[1])/100
        same(cohort["both_arms_agreement_percent"], 100*pooled, "Both-arm agreement")
        same(cohort["both_arms_implied_pabak"], table_kappa(pooled), "Both-arm kappa")
        for label in ["dominant", second]:
            obs = arm_values(section, label, name=="hcp" and label=="dominant")
            verify_arm(cohort["arms"][label], *obs)
            observations[(name,label)] = obs
    p, s, k, _ = observations["hcp", "hemiparetic"]
    tp, _, tk, _ = observations["typical", "nondominant"]
    contrast = result["hemiparetic_minus_typical_nondominant"]
    same(contrast["reported_pabak_gap"], k-tk, "Printed between-group gap")
    same(contrast["implied_pabak_gap"], table_kappa(p)-table_kappa(tp), "Implied between-group gap")
    margin = F(1,2000)
    for value, sign in zip(contrast["implied_gap_rounding_envelope"], [-1,1], strict=True):
        same(value, table_kappa(p+sign*margin)-table_kappa(tp-sign*margin), "Contrast rounding")
    bounds = check_counts(result["journal"]["hcp"]["n"], p, s, result["hcp_hemiparetic_count_bounds"])
    historical_figure(source_bytes("thesis", args.thesis), result["thesis_2_count_historical_comparison"])
    output = {"journal_arms_independently_read": len(observations), "thesis_arms_independently_read": 2,
              "hcp_hemiparetic_pabak_from_balanced_table": float(table_kappa(p)),
              "hcp_hemiparetic_count_bounds": bounds}
    args.output.write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    main()
