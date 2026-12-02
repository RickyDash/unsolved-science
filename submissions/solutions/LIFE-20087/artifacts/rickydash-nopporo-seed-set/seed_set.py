"""Predict annual natural seed set from dates in two editions of the Nopporo field record."""
import argparse
import hashlib
import io
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

import numpy as np
from lxml import html
from openpyxl import load_workbook


TABLE_HASH = "4b36ea6443c0b322048246132ef42e5448f05ffddcedee56709ffbcb0107af5c"
BOOK_HASH = "29493df02afce462c3ecadabcdd67d4a267b6f2a1e9df4fc0c00d8a038a98283"
BOOK_NAME = "Kudo&Cooper_SourceData.xlsx"
MODELS = {
    "training_mean": (),
    "year": ("year",),
    "snowmelt": ("snowmelt",),
    "flowering": ("flowering",),
    "bee_delay": ("delay",),
    "flowering_and_bee_delay": ("flowering", "delay"),
    "year_and_flowering": ("year", "flowering"),
    "year_flowering_and_bee_delay": ("year", "flowering", "delay"),
}


@dataclass(frozen=True)
class Observation:
    year: int
    snowmelt: int
    flowering: int
    bee: int
    seed_set: float | None

    @property
    def delay(self):
        return self.bee - self.flowering


def checked(data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Input differs from the pinned source. Check the version.")
    return data


def fixed_day(label):
    # The Dryad sheet numbers April/May on a 365-day calendar even in leap years.
    day, month = label.split()
    month_number = {"April": 4, "May": 5}[month]
    return date(2001, month_number, int(day)).timetuple().tm_yday


def paper_table(path):
    document = html.fromstring(checked(path.read_bytes(), TABLE_HASH))
    records = {}
    for row in document.xpath("//table//tr"):
        cells = [" ".join(c.text_content().split()) for c in row.xpath("./th|./td")]
        if not cells or cells[0] != "NFP":
            continue
        _, year, natural, _, melt, flower, bee, lag = cells
        seed_set = float(natural.split()[0]) if "(" in natural else None
        record = Observation(int(year), fixed_day(melt), fixed_day(flower), fixed_day(bee), seed_set)
        if record.delay != int(lag.replace("–", "-").replace("−", "-")):
            raise ValueError(f"2013 table sign or date mismatch in {year}")
        if record.year in records:
            raise ValueError(f"Duplicate NFP year {year}")
        records[record.year] = record
    return records


def extended_table(path):
    with ZipFile(path) as archive:
        book = load_workbook(io.BytesIO(checked(archive.read(BOOK_NAME), BOOK_HASH)),
                             data_only=True, read_only=True)
    sheet = book["Fig1 LongtermData"]
    rows = iter(sheet.values)
    header = next(rows)
    required = ("Year", "Snowmelt day", "Flowering Onset day", "Bee Emergence day",
                "Mismatch Day", "Seedset rate")
    if header[:6] != required:
        raise ValueError("Unexpected Fig1 columns")
    records = {}
    for year, melt, flower, bee, lag, seed_set, _ in rows:
        record = Observation(year, melt, flower, bee, None if seed_set == "NA" else seed_set)
        if record.delay != -lag:
            raise ValueError(f"2019 sheet sign or date mismatch in {year}")
        if year in records:
            raise ValueError(f"Duplicate Fig1 year {year}")
        records[year] = record
    book.close()
    return records


def fit_models(train, test):
    actual = np.array([r.seed_set for r in test])
    training_rates = [r.seed_set for r in train]
    scores, forecasts = {}, {}
    for name, variables in MODELS.items():
        def design(records):
            return np.array([[1, *(getattr(r, field) for field in variables)]
                             for r in records], dtype=float)
        x = design(train)
        beta, _, rank, _ = np.linalg.lstsq(x, training_rates, rcond=None)
        if rank != x.shape[1]:
            raise ValueError(f"Rank-deficient training design for {name}")
        raw = design(test) @ beta
        predictions = np.clip(raw, 0.0, 1.0)
        errors = 100 * (predictions - actual)
        scores[name] = {
            "mae_percentage_points": round(float(np.mean(abs(errors))), 6),
            "mean_prediction_minus_observation_pp": round(float(np.mean(errors)), 6),
            "years_clipped_to_unit_interval": int(np.count_nonzero(raw != predictions)),
        }
        forecasts[name] = predictions
    rows = []
    for i, r in enumerate(test):
        rows.append({"year": r.year, "flowering_day": r.flowering, "bee_delay_days": r.delay,
                     "natural_seed_set": r.seed_set,
                     "predictions": {k: round(float(v[i]), 9) for k, v in forecasts.items()}})
    # Positive means that measuring bee timing lowered the error.
    plant_error = np.abs(forecasts["flowering"] - actual)
    joint_error = np.abs(forecasts["flowering_and_bee_delay"] - actual)
    gain = 100 * (plant_error - joint_error)
    return {
        "scores": scores,
        "test_years": rows,
        "mae_gain_from_adding_bee_delay_pp": round(float(np.mean(gain)), 6),
        "individual_years_with_lower_absolute_error": int(np.sum(gain > 1e-10)),
        "delete_one_test_year_mae_gain_pp": {
            str(r.year): round(float(np.mean(np.delete(gain, i))), 6) for i, r in enumerate(test)
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("esa_table", type=Path)
    parser.add_argument("dryad_zip", type=Path)
    args = parser.parse_args()
    early, later = paper_table(args.esa_table), extended_table(args.dryad_zip)
    if sorted(early) != list(range(1999, 2013)) or sorted(later) != list(range(1999, 2018)):
        raise ValueError("Unexpected year coverage")
    discrepancies = {}
    for year, first in early.items():
        last = later[year]
        changes = {key: [getattr(first, key), getattr(last, key)]
                   for key in ("snowmelt", "flowering", "bee", "delay", "seed_set")
                   if getattr(first, key) != getattr(last, key)}
        if changes:
            discrepancies[year] = changes
    train = [early[y] for y in sorted(early) if early[y].seed_set is not None]
    revised_train = [later[r.year] for r in train]
    test = [later[y] for y in sorted(later) if y > max(early)]
    if any(r.seed_set is None for r in revised_train + test):
        raise ValueError("Unexpected missing seed-set rate")
    report = {
        "source_comparison": {
            "overlapping_years": len(early),
            "discrepancies_2013_table_then_2019_sheet": discrepancies,
            "rate_missing_in_both": [y for y in early if early[y].seed_set is None and later[y].seed_set is None],
        },
        "training_years": [r.year for r in train],
        "natural_seed_set_train_and_test_means": [round(mean(r.seed_set for r in g), 6) for g in (train, test)],
        "original_table_training": fit_models(train, test),
        "later_vintage_training_sensitivity": fit_models(revised_train, test),
    }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
