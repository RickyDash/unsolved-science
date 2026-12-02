"""Read the archived daytime releases and convert dates to an unambiguous format."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from openpyxl import load_workbook

WORKBOOK = "EData_PublicationsSeed_dispersalDataSeed_release_Callitris.xlsx"
FIELDS = ["source_row", "date", "season", "location", "height_m", "wind_ms", "distance_cm"]


def number(value):
    x = Decimal(str(value))
    if not x.is_finite():
        raise ValueError("Nonfinite field measurement")
    return format(x, "f")


def extract(source, out):
    book = load_workbook(source / WORKBOOK, read_only=True, data_only=True)
    sheet = book["daytime seed release"]
    rows = iter(sheet.values)
    header = [str(value).strip() for value in next(rows)]
    assert header == ["Date", "Season", "Site", "Release height (m)", "Wind speed (m/s)", "Flight dist. (cm)"]
    out.mkdir(parents=True, exist_ok=True)
    with (out / "releases.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FIELDS)
        for source_row, values in enumerate(rows, 2):
            if all(v is None for v in values):
                continue
            if any(v is None for v in values):
                raise ValueError(f"Partly filled observation at row {source_row}")
            day, season, location, height, wind, cm = values
            day = datetime.strptime(str(day), "%d.%m.%y").date()
            assert season in ("spring","summer","autumn") and int(location) in range(1,7)
            assert int(height) in (1,2,3) and wind >= 0 and cm >= 0
            writer.writerow([source_row, day, season, int(location), int(height), number(wind), number(cm)])
    book.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.sources, args.output)
