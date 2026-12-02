"""Extract species-site summaries from versioned AusTraits data and Waikato Table 1."""
import argparse
import csv
import math
import re
import subprocess
from pathlib import Path
from xml.etree import ElementTree

AU_SITES = {
    "Ku-Ring-Gai Chase National Park": "Sydney",
    "Round Hill Nature Reserve woodland": "Woodland",
    "Round Hill Nature Reserve mallee": "Mallee",
}
FIELDS = [
    "region", "site", "taxon", "habit", "twig_mm2", "leaf_mm2",
    "diameter_mm", "diameter_sd_mm", "individuals",
]
NZ_ROW = re.compile(
    r"\b(Coprosma|Melicytus|Pittosporum|Sophora) ([a-z]+) (.*?)\s+"
    r"([A-Z]{3}[a-z]+)\s+([123])\s+(D|ND)\s+\d+\s*±\s*\d+\s+"
    r"(\d+\.\d+)\s*±\s*(\d+\.\d+)\s+(\d+)\s*±\s*(\d+)\s*$"
)


def check_fig_coefficient(xml_path):
    root = ElementTree.parse(xml_path)
    table = next(t for t in root.findall(".//table-wrap") if t.findtext("label") == "Table 2")
    found = []
    predictor = None
    for row in table.findall(".//tbody/tr"):
        cells = ["".join(c.itertext()).strip() for c in row.findall("td")]
        if not any(cells):
            continue
        predictor = cells[1] or predictor
        if (cells[0], predictor) == ("ILA", "SA"):
            found.append(float(cells[3]))
    if found != [0.939]:
        raise ValueError(f"Unexpected individual-lamina/whole-stem exponent {found}")


def australian_rows(path):
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            yield {
                "region": "Australia", "site": AU_SITES[row["site"]],
                "taxon": row["species_name"], "twig_mm2": float(row["twig A"]),
                "leaf_mm2": float(row["ind lf A"]),
            }


def waikato_rows(path):
    text = subprocess.check_output(
        ["pdftotext", "-layout", "-f", "3", "-l", "3", str(path), "-"], text=True
    )
    for line in text.splitlines():
        match = NZ_ROW.search(line)
        if not match:
            continue
        genus, species, authority, _, n, habit, diameter, diameter_sd, area, _ = match.groups()
        taxon = f"{genus} {species}"
        subspecies = re.search(r"subsp\. ([a-z]+)", authority)
        if subspecies:
            taxon += " subsp. " + subspecies[1]
        diameter = float(diameter)
        yield {
            "region": "New Zealand", "site": "Waikato", "taxon": taxon,
            "habit": habit, "twig_mm2": math.pi * diameter**2 / 4,
            "leaf_mm2": int(area) / (2 if genus == "Coprosma" else 1),
            "diameter_mm": diameter, "diameter_sd_mm": float(diameter_sd),
            "individuals": int(n),
        }


def extract(folder, output):
    check_fig_coefficient(folder / "ficus-main.xml")
    rows = list(australian_rows(folder / "aus-data.csv")) + list(waikato_rows(folder / "waikato.pdf"))
    counts = {site: sum(row["site"] == site for row in rows) for site in ("Sydney", "Woodland", "Mallee", "Waikato")}
    if list(counts.values()) != [33, 11, 14, 24]:
        raise ValueError(f"Incomplete extraction {counts}")
    if len({(row["site"], row["taxon"]) for row in rows}) != len(rows):
        raise ValueError("Repeated taxon within a site")
    if any(min(row["twig_mm2"], row["leaf_mm2"]) <= 0 or row["taxon"].startswith("Ficus ") for row in rows):
        raise ValueError("Nonpositive area or source-genus overlap")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda row: (row["region"], row["site"], row["taxon"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_directory", type=Path)
    parser.add_argument("output_csv", type=Path)
    args = parser.parse_args()
    extract(args.raw_directory, args.output_csv)
