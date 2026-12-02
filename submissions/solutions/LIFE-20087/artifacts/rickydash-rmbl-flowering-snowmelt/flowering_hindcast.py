"""Replay the RMBL first-flowering hindcast with Python 3.10+ (stdlib only)."""
import csv
import hashlib
import io
import json
import statistics as stats
from collections import defaultdict
from urllib.request import urlopen

ARCHIVE = "https://zenodo.org/records/4936749/files/"
HASHES = {
    "Observational_phenology.txt": "bab80242e5d9efeb39c5abb6162ca550edab8ddcdc40d8f23bfa088a29836c64",
    "Snowmelt.txt": "01ce8f958e791e8d2050cb792db6b899d7e6f2f8a47d19b56c916db719bfa111",
}


def read_table(name):
    with urlopen(ARCHIVE + name + "?download=1", timeout=60) as response:
        raw = response.read()
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError(f"Archive checksum mismatch: {name}")
    return list(csv.DictReader(io.StringIO(raw.decode(), newline=None), delimiter="\t"))


def evaluate(groups, snow, first_test_year):
    errors = defaultdict(list)
    for species, observations in sorted(groups.items()):
        years = sorted(observations)
        train_years = [year for year in years if year < first_test_year]
        y_train = [observations[year] for year in train_years]
        calendar = stats.mean(y_train)
        year_fit = stats.linear_regression(train_years, y_train)
        melt_fit = stats.linear_regression([snow[year] for year in train_years], y_train)
        for year in years:
            if year < first_test_year:
                continue
            actual = observations[year]
            predictions = (
                calendar,
                year_fit.intercept + year_fit.slope * year,
                melt_fit.intercept + melt_fit.slope * snow[year],
            )
            errors[species].append((year, tuple(abs(actual - pred) for pred in predictions)))

    def mae(rows):
        return [round(stats.mean(column), 6) for column in zip(*(err for _, err in rows))]

    by_year = defaultdict(list)
    for rows in errors.values():
        for year, err in rows:
            by_year[year].append(err)
    annual_errors = [
        (year, [stats.mean(column) for column in zip(*rows)])
        for year, rows in sorted(by_year.items())
    ]
    return {
        "first_test_year": first_test_year,
        "test_years": len(by_year),
        "equal_year_mae_days": mae(annual_errors),
        "years_snow_beats_linear_year": sum(err[2] < err[1] for _, err in annual_errors),
        "species": {
            species: {
                "training_years": len(groups[species]) - len(rows),
                "test_years": len(rows),
                "mae_days": mae(rows),
            }
            for species, rows in errors.items()
        },
    }


def main():
    snow_rows = read_table("Snowmelt.txt")
    snow = {
        int(row["Year"]): float(row["Ordinal_date_of_snowmelt"])
        for row in snow_rows
        if row["Measurement_method"] == "Observed"
    }
    flowers = defaultdict(list)
    keys = set()
    for row in read_table("Observational_phenology.txt"):
        species, year, plot = row["Species"], int(row["Year"]), row["Plot"]
        key = (species, year, plot)
        if key in keys:
            raise ValueError(f"Duplicate plot-year-species: {key}")
        keys.add(key)
        date = row["Ordinal_date_of_flower"]
        if year in snow and date != "NA":
            flowers[species, year].append(float(date))

    groups = defaultdict(dict)
    for (species, year), dates in flowers.items():
        groups[species][year] = stats.mean(dates)
    print(json.dumps({
        "model_order": ["historical_mean", "linear_year", "linear_snowmelt"],
        "plot_flowering_records": sum(map(len, flowers.values())),
        "species_years_flowering_before_regional_melt": sum(
            date < snow[year] for dates in groups.values() for year, date in dates.items()
        ),
        "primary": evaluate(groups, snow, 2004),
        "cutoff_sensitivity": [evaluate(groups, snow, year) for year in (2001, 2007)],
    }, indent=2))


if __name__ == "__main__":
    main()
