"""Extract the auditable July and August water totals and copy the October field observations."""
import argparse
import csv
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path


def extract(sources, output):
    output.mkdir(parents=True, exist_ok=True)
    observations = (sources / "Sphagnum_community_composition.csv").read_bytes()
    (output / "cover.csv").write_bytes(observations.replace(b"\r\n", b"\n"))
    totals = defaultdict(lambda: [0, 0])
    seen_dates = set()
    with (sources / "WEW_Daily_WT_Updated_20250408.csv").open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = {}
        for field in reader.fieldnames:
            if field.startswith("WTelev") or field.startswith("WTNorm"):
                datum = "absolute" if field.startswith("WTelev") else "hollow"
                columns[field] = (int(field[6:].lstrip("_")), datum)
        assert len(columns) == 24 and len(set(columns.values())) == 24
        for row in reader:
            year, doy = int(row["Year"]), int(row["DOY"])
            day = date(year, 1, 1) + timedelta(days=doy - 1)
            assert day.year == year and day not in seen_dates
            seen_dates.add(day)
            if day.month not in (7, 8):
                continue
            for field, (plot, datum) in columns.items():
                total = totals[plot, year, day.month, datum]
                value = Decimal(row[field])
                if value == -9999:
                    continue
                mm = value * 1000
                assert mm == int(mm)
                total[0] += 1
                total[1] += int(mm)
    with (output / "water-months.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["plot", "year", "month", "datum", "valid_days", "sum_mm"])
        for key, (count, total) in sorted(totals.items()):
            writer.writerow([*key, count, total])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.sources, args.output)
