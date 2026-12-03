"""Score fixed historical injury risks against subsequent field-recorded mortality."""

import argparse
import csv
import json
from math import isfinite
from pathlib import Path
from statistics import mean

CLASSES = ("Break", "Uprooting")


def load_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def probabilities(history):
    h = {r["hugo_damage"]: r for r in history}
    risks = {}
    count = dead = 0
    for source, cls in [("Broken", "Break"), ("Uprooted", "Uprooting")]:
        d, a = int(h[source]["dead_1995"]), int(h[source]["alive_1995"])
        if d < 0 or a < 0 or d + a == 0:
            raise ValueError("Invalid Hugo counts")
        risks[cls] = d / (d + a)
        count += d + a
        dead += d
    return risks, dead / count


def score(rows, risks, pool, horizon=None):
    groups = {c: [r for r in rows if r["injury"] == c] for c in CLASSES}
    if not rows or not all(groups.values()):
        raise ValueError("Both injuries must be present")
    weights = {c: len(v) / len(rows) for c, v in groups.items()}
    details = {}
    individual = []
    for cls, values in groups.items():
        obs = []
        pred = []
        base = []
        mix = []
        years = []
        for r in values:
            t = float(r["years"])
            y = int(r["dead"])
            if not isfinite(t) or t <= 0 or y not in {0, 1}:
                raise ValueError("Invalid field outcome")

            def at(p):
                return p if horizon is None else 1 - (1 - p) ** (t / horizon)

            f, b, m = (
                at(risks[cls]),
                at(pool),
                sum(weights[k] * at(v) for k, v in risks.items()),
            )
            years.append(t)
            obs.append(y)
            pred.append(f)
            base.append(b)
            mix.append(m)
            individual.append(
                {
                    "tag": r["tag"],
                    "species": r["species"],
                    "injury": cls,
                    "dead": y,
                    "years": t,
                    "split": f,
                    "pooled": b,
                    "later_mix": m,
                }
            )
        rate = mean(obs)
        expected = mean(pred)
        details[cls] = {
            "n": len(values),
            "species": len(set(r["species"] for r in values)),
            "years_min": min(years),
            "years_mean": mean(years),
            "years_max": max(years),
            "count_dead": sum(obs),
            "observed": rate,
            "expected_dead": sum(pred),
            "forecast": expected,
            "observed_minus_forecast": rate - expected,
            "split": mean((y - p) ** 2 for y, p in zip(obs, pred)),
            "pooled": mean((y - p) ** 2 for y, p in zip(obs, base)),
            "later_mix": mean((y - p) ** 2 for y, p in zip(obs, mix)),
        }
    totals = {}
    for label, w in [
        ("balanced", {k: 0.5 for k in groups}),
        ("tree_weighted", weights),
    ]:
        metrics = {
            m: sum(w[k] * v[m] for k, v in details.items())
            for m in ("split", "pooled", "later_mix")
        }
        totals[label] = {
            **metrics,
            "pooled_minus_split": metrics["pooled"] - metrics["split"],
            "later_mix_minus_split": metrics["later_mix"] - metrics["split"],
        }
    return {
        "n": len(rows),
        "species": len({r["species"] for r in rows}),
        "injuries": details,
        "observed_uproot_minus_break": details["Uprooting"]["observed"]
        - details["Break"]["observed"],
        **totals,
    }, individual


def analyze(folder, out):
    out.mkdir(parents=True, exist_ok=True)
    data = load_csv(folder / "maria-cohort.csv")
    if len({r["tag"] for r in data}) != len(data) or any(
        r["injury"] not in CLASSES
        or r["source"] not in {"primary", "supplementary_palm"}
        for r in data
    ):
        raise ValueError("Unexpected tag cohort")
    risks, pool = probabilities(load_csv(folder / "hugo-counts.csv"))
    main = [r for r in data if r["source"] == "primary"]
    cases = {}
    primary, forecasts = score(main, risks, pool)
    cases["primary"] = primary
    for name, subset in [
        ("followup_at_least_4_5", [r for r in main if float(r["years"]) >= 4.5]),
        ("growth_recorded", [r for r in main if int(r["growth_recorded"])]),
        ("including_palm", data),
    ]:
        cases[name] = score(subset, risks, pool)[0]
    for t in (4, 5, 6):
        cases[f"constant_hazard_{t}y"] = score(main, risks, pool, t)[0]
    species = sorted({r["species"] for r in main})
    omissions = {
        sp: score([r for r in main if r["species"] != sp], risks, pool)[0]["balanced"][
            "pooled_minus_split"
        ]
        for sp in species
    }
    sizes = {
        s: {
            k: sum(r["species"] == s and r["injury"] == k for r in main)
            for k in CLASSES
        }
        for s in species
    }
    result = {
        "hugo_split": risks,
        "hugo_pooled": pool,
        "n_species_with_both_injuries": sum(
            min(d.values()) > 0 for d in sizes.values()
        ),
        "species_injury_counts": sizes,
        "leave_one_species_out_balanced_gain": omissions,
        "leave_one_species_out_range": [
            min(omissions.values()),
            max(omissions.values()),
        ],
        "cases": cases,
    }
    (out / "scores.json").write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
    with (out / "primary-forecasts.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(forecasts[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(forecasts, key=lambda r: r["tag"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    analyze(args.input, args.output)
