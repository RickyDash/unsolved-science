"""Score the fixed planting-density contrasts from the Lambir survival workbook."""

import argparse
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

import pandas as pd


VISITS = [f"T{i}" for i in range(60)] + ["TFINAL"]
META = ["id", "site", "plot", "planted", "effective_density", "neighborhood", "arm"]


def read_records(path):
    data = pd.read_excel(path, sheet_name="Segnitz_2021_EcoEvo_survival")
    data = data.rename(
        columns={
            "density_number": "planted",
            "density_full_m2": "effective_density",
            "h.a": "neighborhood",
            "f.c": "arm",
        }
    )
    assert set(data.census) == set(VISITS) and not data.duplicated(["id", "census"]).any()
    assert data.living.dropna().isin([0, 1]).all() and data[META].notna().all().all()
    roster = data[META].drop_duplicates()
    assert roster.id.is_unique
    plots = roster.drop(columns="id").drop_duplicates()
    assert plots["plot"].is_unique and set(plots.arm) == {"C", "F"}
    assert set(plots.neighborhood) == {"H", "A"}
    assert set(plots.planted) == {4, 9, 12, 16, 20, 25}
    sizes = roster.groupby("plot").size()
    assert (plots.set_index("plot").planted - sizes).eq(0).all()
    treatments = plots.groupby(["site", "arm"]).planted.agg(["size", "nunique"])
    assert treatments.eq(2).all().all() and len(treatments) == 24
    assert plots.groupby("site").neighborhood.nunique().eq(1).all()
    assert plots.groupby(["site", "planted"]).arm.nunique().eq(2).all()
    data["census"] = pd.Categorical(data.census, categories=VISITS, ordered=True)
    data["date"] = pd.to_datetime(data.date)
    return data, roster


def plot_and_pair_counts(data, roster):
    attributes = roster.drop(columns="id").drop_duplicates()
    cells = data.groupby(["plot", "census"], observed=True).agg(
        date_first=("date", "min"),
        date_last=("date", "max"),
        alive=("living", "sum"),
        known=("living", "count"),
    )
    counts = cells.reset_index().merge(attributes, on="plot", validate="many_to_one")
    assert len(counts) == len(attributes) * len(VISITS)
    counts["alive"] = counts.alive.astype(int)
    counts["unresolved"] = counts.planted - counts.known
    assert counts.unresolved.ge(0).all()
    counts = counts.sort_values(["census", "site", "arm", "planted"])
    grouping = ["census", "site", "neighborhood", "arm"]
    levels = counts.groupby(grouping, observed=True, as_index=False)
    fields = grouping + ["plot", "planted", "alive", "unresolved"]
    pairs = levels.first()[fields].merge(
        levels.last()[fields], on=grouping, suffixes=("_low", "_high"), validate="one_to_one"
    )
    assert pairs.planted_high.gt(pairs.planted_low).all()
    complete = (pairs.unresolved_low + pairs.unresolved_high).eq(0)
    difference = pairs.alive_high - pairs.alive_low
    pairs["count_difference_lower"] = difference - pairs.unresolved_low
    pairs["count_difference_upper"] = difference + pairs.unresolved_high
    pairs["count_difference"] = difference.where(complete)
    pairs["survival_difference_pp"] = (
        100 * (pairs.alive_high / pairs.planted_high - pairs.alive_low / pairs.planted_low)
    ).where(complete)
    pairs["survivors_per_extra_transplant"] = pairs.count_difference / (
        pairs.planted_high - pairs.planted_low
    )
    pairs["survival_cross_product"] = (
        pairs.alive_high * pairs.planted_low - pairs.alive_low * pairs.planted_high
    ).where(complete)
    return counts, pairs.sort_values(["census", "site", "arm"])


def bootstrap_count_interval(final):
    """Exact percentile interval for the mean, resampling six sites in each stratum."""
    distribution = Counter({0: 1})
    for _, stratum in final.groupby("neighborhood"):
        observations = Counter(stratum.count_difference.astype(int))
        for _ in range(len(stratum)):
            expanded = Counter()
            for total, ways in distribution.items():
                for observed, multiplicity in observations.items():
                    expanded[total + observed] += ways * multiplicity
            distribution = expanded
    n = sum(distribution.values())

    def quantile(fraction):
        cumulative = 0
        for total, ways in sorted(distribution.items()):
            cumulative += ways
            if cumulative * fraction.denominator >= n * fraction.numerator:
                return total / len(final)
        raise ValueError("empty resampling distribution")

    return [quantile(Fraction(1, 40)), quantile(Fraction(39, 40))]


def summarize(frame):
    assert frame.count_difference.notna().all()
    d = frame.count_difference
    p = frame.survival_cross_product
    return {
        "sites": len(frame),
        "low_start_mean": float(frame.planted_low.mean()),
        "high_start_mean": float(frame.planted_high.mean()),
        "low_living_mean": float(frame.alive_low.mean()),
        "high_living_mean": float(frame.alive_high.mean()),
        "count_difference": float(d.mean()),
        "count_bounds": [
            float(frame.count_difference_lower.mean()),
            float(frame.count_difference_upper.mean()),
        ],
        "survival_difference_pp": float(frame.survival_difference_pp.mean()),
        "survivors_per_extra_transplant": float(frame.survivors_per_extra_transplant.mean()),
        "more_living": int((d > 0).sum()),
        "ties": int((d == 0).sum()),
        "fewer_living": int((d < 0).sum()),
        "lower_survival_fraction": int((p < 0).sum()),
        "lower_fraction_more_living": int(((p < 0) & (d > 0)).sum()),
        "lower_fraction_equal_living": int(((p < 0) & (d == 0)).sum()),
        "lower_fraction_fewer_living": int(((p < 0) & (d < 0)).sum()),
    }


def audit(path, data, roster):
    states = data.pivot(index="id", columns="census", values="living")[VISITS]
    dates = data.pivot(index="id", columns="census", values="date")[VISITS]
    returns_to_live = ((states == 0).cummax(axis=1) & states.eq(1)).any(axis=1)
    grow = pd.read_excel(path, sheet_name="Segnitz_2021_EcoEvo_growth")
    july = grow[pd.to_datetime(grow.date, errors="coerce").dt.to_period("M") == pd.Period("2018-07")]
    measured = set(july.loc[pd.to_numeric(july.log_biomass_estimated, errors="coerce").notna(), "id"])
    living = set(states.index[states.T59 == 1])
    reversed_dates = []
    for before, after in zip(VISITS, VISITS[1:]):
        mask = dates[before].gt(dates[after])
        if mask.any():
            reversed_dates.append(
                {
                    "from": before,
                    "to": after,
                    "ids": int(mask.sum()),
                    "earlier_label_date_range": [
                        str(x.date())
                        for x in (dates.loc[mask, before].min(), dates.loc[mask, before].max())
                    ],
                    "later_label_date_range": [
                        str(x.date())
                        for x in (dates.loc[mask, after].min(), dates.loc[mask, after].max())
                    ],
                }
            )
    return {
        "rows": len(data),
        "tags": len(roster),
        "plots": int(roster["plot"].nunique()),
        "sites": int(roster.site.nunique()),
        "visits": len(VISITS),
        "missing_tag_visits": int(states.isna().sum().sum()),
        "baseline_living": int(states.T0.sum()),
        "t59_living": len(living),
        "tfinal_living": int(states.TFINAL.sum()),
        "t59_tfinal_disagreements": int((states.T59 != states.TFINAL).sum()),
        "ids_with_live_after_dead": sorted(map(int, states.index[returns_to_live])),
        "ids_with_reversed_visit_dates": int(dates.diff(axis=1).lt(pd.Timedelta(0)).any(axis=1).sum()),
        "reversed_date_steps": reversed_dates,
        "july_growth_measured_ids": len(measured),
        "july_growth_measured_but_not_t59_live": sorted(map(int, measured - living)),
        "t59_live_without_july_growth_measure": sorted(map(int, living - measured)),
    }


def flag_sensitivity(data, pairs, checks):
    """Allow arbitrary final fates for every previously reversed or cross-sheet discordant tag."""
    suspect = (
        set(checks["ids_with_live_after_dead"])
        | set(checks["july_growth_measured_but_not_t59_live"])
        | set(checks["t59_live_without_july_growth_measure"])
    )
    flagged = data[(data.census == "T59") & data.id.isin(suspect)]
    by_plot = flagged.groupby("plot").living.agg(["sum", "count"])
    out = []
    for pair in pairs[pairs.census == "T59"].itertuples():

        def bounds(plot, observed):
            if plot not in by_plot.index:
                return observed, observed
            low = observed - int(by_plot.at[plot, "sum"])
            return low, low + int(by_plot.at[plot, "count"])

        lo_min, lo_max = bounds(pair.plot_low, pair.alive_low)
        hi_min, hi_max = bounds(pair.plot_high, pair.alive_high)
        out.append(
            {
                "site": pair.site,
                "arm": pair.arm,
                "lower_count_difference": hi_min - lo_max,
                "upper_count_difference": hi_max - lo_min,
            }
        )
    bounds_table = pd.DataFrame(out)
    controls = bounds_table[bounds_table.arm == "C"]
    sensitivity = {
        "flagged_tags_all": len(suspect),
        "flagged_control_tags": int((flagged.arm == "C").sum()),
        "control_mean_bounds": [
            float(controls.lower_count_difference.mean()),
            float(controls.upper_count_difference.mean()),
        ],
        "control_reversal_count_bounds": [
            int((controls.upper_count_difference < 0).sum()),
            int((controls.lower_count_difference < 0).sum()),
        ],
    }
    return bounds_table, sensitivity


def run(inputs, output):
    path = inputs / "seedlings.xlsx"
    data, roster = read_records(path)
    counts, pairs = plot_and_pair_counts(data, roster)
    primary = pairs[(pairs.arm == "C") & (pairs.census == "T59")]
    summary = summarize(primary)
    summary["count_interval_95"] = bootstrap_count_interval(primary)
    omissions = pd.DataFrame(
        [
            {
                "site_omitted": site,
                **{
                    k: v
                    for k, v in summarize(primary[primary.site != site]).items()
                    if k
                    in ("count_difference", "survival_difference_pp", "survivors_per_extra_transplant")
                },
            }
            for site in sorted(primary.site)
        ]
    )
    focus = pairs[(pairs.arm == "C") & (pairs.census != "TFINAL")]
    histories = []
    for site, group in focus.groupby("site"):
        inversions = group[group.count_difference < 0]
        histories.append(
            {
                "site": site,
                "negative_visits": len(inversions),
                "first_negative_visit": str(inversions.census.iloc[0]) if len(inversions) else "",
                "last_negative_visit": str(inversions.census.iloc[-1]) if len(inversions) else "",
            }
        )
    by_visit = []
    for (census, arm), frame in pairs.groupby(["census", "arm"], observed=True):
        m = summarize(frame)
        by_visit.append(
            {"census": census, "arm": arm, **{k: v for k, v in m.items() if k != "count_bounds"}}
        )
    checks = audit(path, data, roster)
    flag_bounds, sensitivity = flag_sensitivity(data, pairs, checks)
    scores = {
        "primary": summary,
        "audit": checks,
        "flagged_status_sensitivity": sensitivity,
        "neighborhood": {n: summarize(f) for n, f in primary.groupby("neighborhood")},
        "later_visits": {
            f"{arm}_{visit}": summarize(pairs[(pairs.census == visit) & (pairs.arm == arm)])
            for visit in ("T57", "T58", "T59", "TFINAL")
            for arm in ("C", "F")
        },
        "sites_ever_negative_by_t59": sum(h["negative_visits"] > 0 for h in histories),
        "omission_range": {
            col: [float(omissions[col].min()), float(omissions[col].max())]
            for col in omissions.columns
            if col != "site_omitted"
        },
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, frame in (
        ("plots", counts),
        ("pairs", pairs),
        ("visits", pd.DataFrame(by_visit)),
        ("omissions", omissions),
        ("flag_bounds", flag_bounds),
        ("control_histories", pd.DataFrame(histories)),
    ):
        frame.to_csv(
            output / f"{name}.csv",
            index=False,
            float_format="%.10f",
            date_format="%Y-%m-%d",
            lineterminator="\n",
        )
    (output / "results.json").write_text(json.dumps(scores, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.inputs, args.output)
