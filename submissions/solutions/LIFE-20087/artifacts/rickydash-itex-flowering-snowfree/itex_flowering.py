"""Held-out control-plot flowering benchmark. Python 3.10+, standard library only."""
import csv
import io
import json
import statistics as stats
from collections import defaultdict
from urllib.request import urlopen

SOURCE = (
    "https://raw.githubusercontent.com/cour10eygrace/OTC_synthesis_analyses/"
    "ca50facdedb79a4a757b2905951aba24c76289dc/Data/"
)


def read_table(path):
    with urlopen(SOURCE + path, timeout=45) as response:
        return list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig"), newline="")))


def day(text):
    if text in ("", "NA"):
        return None
    value = float(text)
    if not 1 <= value <= 366:
        raise ValueError(f"Unexpected day of year: {text}")
    return value


def observations():
    melt_days = defaultdict(set)
    for row in read_table("Climate.data/snowfree_data.csv"):
        if row["treatment"] != "CTL":
            continue
        melt = day(row["doy"])
        if melt is not None:
            melt_days[row["subsite"], int(row["year"]), row["plot"]].add(melt)

    # Conflicting dates for the same plot-year cannot identify a single predictor.
    melt = {key: next(iter(values)) for key, values in melt_days.items() if len(values) == 1}
    snow_years = defaultdict(set)
    for subsite, year, _ in melt:
        snow_years[subsite].add(year)
    stages = {
        (row["subsite"], row["phen_stage"])
        for row in read_table("LOOKUPS/phenophases.csv")
        if row["phen_stage_standardized"] == "FO"
    }
    earliest = {}
    for subsite, years in sorted(snow_years.items()):
        if len(years) < 15:
            continue
        for row in read_table(f"Phenology.data/rawdata/{subsite}/{subsite}.phen.csv"):
            year = int(row["year"])
            plot = row["plot"]
            if row["treatment"] != "CTL" or (subsite, row["phen_stage"]) not in stages:
                continue
            date = day(row["doy"])
            if date is None or (subsite, year, plot) not in melt:
                continue
            key = (row["site_name"], subsite, row["spp"], year, plot)
            earliest[key] = min(earliest.get(key, date), date)
    return earliest, melt, snow_years, len(melt_days) - len(melt)


def evaluate(earliest, melt, snow_years, fraction, matched_snow):
    regional_snow = defaultdict(list)
    for (subsite, year, _), date in melt.items():
        regional_snow[subsite, year].append(date)

    plot_pairs = defaultdict(list)
    for (site, subsite, species, year, plot), flower in earliest.items():
        snow = melt[subsite, year, plot]
        plot_pairs[site, subsite, species, year].append((snow, flower))

    groups = defaultdict(list)
    for (site, subsite, species, year), pairs in sorted(plot_pairs.items()):
        if len(pairs) >= 2:
            matched_dates, flowering = zip(*pairs)
            melt_dates = matched_dates if matched_snow else regional_snow[subsite, year]
            groups[site, subsite, species].append((year, stats.mean(melt_dates), stats.mean(flowering)))

    errors = defaultdict(list)
    group_counts = defaultdict(int)
    predictions = []
    for (site, subsite, species), rows in sorted(groups.items()):
        years = sorted(snow_years[subsite])
        cutoff = years[int(len(years) * fraction)]
        train = [row for row in rows if row[0] < cutoff]
        test = [row for row in rows if row[0] >= cutoff]
        if len(train) < 8 or len(test) < 3:
            continue
        train_year, train_melt, train_flower = zip(*train)
        if len(set(train_melt)) < 2:
            continue
        group_counts[site] += 1
        year_fit = stats.linear_regression(train_year, train_flower)
        snow_fit = stats.linear_regression(train_melt, train_flower)
        calendar = stats.mean(train_flower)
        lag = stats.mean(flower - snow for _, snow, flower in train)
        for year, snow, flower in test:
            predicted = [
                calendar,
                year_fit.intercept + year_fit.slope * year,
                snow_fit.intercept + snow_fit.slope * snow,
                snow + lag,
            ]
            errors[site, year].append([abs(pred - flower) for pred in predicted])
            predictions.append([site, subsite, species, year, cutoff, snow, flower, *predicted])

    yearly = defaultdict(list)
    for (site, _), rows in sorted(errors.items()):
        yearly[site].append([stats.mean(column) for column in zip(*rows)])
    site_scores = {site: [stats.mean(column) for column in zip(*rows)] for site, rows in yearly.items()}
    return {
        "training_fraction": fraction,
        "use_only_snowfree_dates_from_flowering_plots": matched_snow,
        "test_species_subsite_years": len(predictions),
        "site_balanced_mae_days": [round(stats.mean(c), 6) for c in zip(*site_scores.values())],
        "sites": {
            site: {
                "groups": group_counts[site],
                "test_years": len(yearly[site]),
                "mae_days": [round(value, 6) for value in score],
            }
            for site, score in site_scores.items()
        },
    }, predictions


def main():
    earliest, melt, snow_years, conflicts = observations()
    primary, predictions = evaluate(earliest, melt, snow_years, 2 / 3, False)
    print(json.dumps({
        "model_order": ["historical_mean", "linear_year", "linear_snowfree", "fixed_lag_after_snowfree"],
        "plot_species_years_joined": len(earliest),
        "plot_species_years_before_snowfree": sum(
            flower < melt[subsite, year, plot]
            for (_, subsite, _, year, plot), flower in earliest.items()
        ),
        "conflicting_snowfree_plot_years_excluded_in_archive": conflicts,
        "primary": primary,
        "sensitivity_earlier_cutoff": evaluate(earliest, melt, snow_years, 0.6, False)[0],
        "sensitivity_flowering_plot_snowfree": evaluate(earliest, melt, snow_years, 2 / 3, True)[0],
        "primary_predictions": predictions,
    }, indent=2))


if __name__ == "__main__":
    main()
