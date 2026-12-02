"""Extract the printed metric treatment histories using Poppler pdftotext."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from pathlib import Path

def extract(folder):
    records = []
    for info in json.loads(Path(__file__).with_name("sources.json").read_text()):
        pdf = folder / info["name"]
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError(f"Unexpected report version: {pdf}")
        pages = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True).split("\f")
        for arm in range(1, 10):
            number = info["first_table"] + arm - 1
            page_num = info["first_metric_page"] + 2*(arm-1)
            page = pages[page_num-1]
            if not re.search(rf"Table\s+{number}b\b", page, re.I) or "Mortality" not in page or "CVTS" not in page:
                raise ValueError(f"Missing metric table {number}b on page {page_num}")
            seen = set()
            for line in page.splitlines():
                cols = line.replace(",", "").split()
                if not cols or not re.fullmatch(r"(19|20)\d{2}", cols[0]):
                    continue
                year = int(cols[0])
                if year in seen:  # The next panel restarts the years for cumulative yield.
                    break
                if len(cols) != 22 or (seen and year <= max(seen)):
                    raise ValueError((info["site"], arm, year, cols))
                seen.add(year)
                records.append({"site": info["site"], "arm": arm, "pdf_page": page_num, "table": str(number)+"b",
                                "year": year, "age": int(cols[1]), "n_ha": float(cols[4]), "qmd_cm": float(cols[5]),
                                "basal_area_m2_ha": float(cols[6]), "standing_m3_ha": float(cols[7]),
                                "removed_m3_ha": float(cols[12]), "dead_n_ha": float(cols[17]),
                                "dead_m3_ha": float(cols[20])})
            if len(seen) < 2:
                raise ValueError(f"Incomplete history for {info['site']} arm {arm}")
    return records

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdfs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = extract(args.pdfs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
