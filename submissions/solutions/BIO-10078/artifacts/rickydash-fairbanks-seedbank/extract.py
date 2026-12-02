"""Extract factual table cells from the source PDFs with Poppler pdftotext."""

from argparse import ArgumentParser
import csv
from hashlib import sha256
from pathlib import Path
import re
import subprocess

from fetch import FILES


def table(pdf, page, kind):
    if sha256(pdf.read_bytes()).hexdigest() != FILES[pdf.name][1]:
        raise ValueError(f"Unexpected PDF version: {pdf.name}")
    text = subprocess.check_output(
        ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(pdf), "-"], text=True
    )
    # The coefficient table occupies the left column. The two viability tables span the page.
    lines = [line[:70] if kind == "coef" else line for line in text.splitlines()]
    start = next(i for i, line in enumerate(lines) if line.startswith("American dragonhead"))
    entries = {}
    species = ""
    for line in lines[start:]:
        match = re.match(r"^([^0-9]*?)(2\s+[+1]\s+15|15|2)\s{2,}([0-9].*)$", line)
        if not match:
            continue
        label, depth, values = match.groups()
        species = label.strip().replace("’", "'") or species
        depth = "pooled" if len(depth.split()) == 3 else depth
        numeric = values.split()
        if kind == "coef":
            b, r, decline = map(float, numeric[:3])
            assert abs(100 * (1 - r) - decline) < 1e-8
            vals = {"B": b, "R": r}
        elif kind == "early":
            vals = {"original_19_7": float(numeric[0])}
        else:
            assert numeric[1] in ("6", "±") and numeric[4] in ("6", "±")
            vals = {
                "retabulated_19_7": float(numeric[0]),
                "observed_24_7": float(numeric[3]),
                "se_24_7": float(numeric[5]),
            }
        key = (species, depth)
        if key in entries:
            raise ValueError(f"Duplicate table key: {key}")
        entries[key] = vals
        if key == ("Wild oat", "15"):
            break
    assert len(entries) == 21 and len({n for n, _ in entries}) == 17
    return entries


def extract(source, output):
    coef = table(source / "alaska19.pdf", 6, "coef")
    early = table(source / "alaska19.pdf", 3, "early")
    late = table(source / "alaska24.pdf", 6, "late")
    assert coef.keys() == early.keys() == late.keys()
    rows = [
        {
            "species": s,
            "depth_cm": d,
            "planned_packets": 8 if d == "pooled" else 4,
            **c,
            **early[(s, d)],
            **late[(s, d)],
        }
        for (s, d), c in coef.items()
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    extract(args.source, args.out)
