"""Read surveyed heights and plotted dry-mass means from Burns's pinned thesis."""

import argparse
import csv
import hashlib
import re
import subprocess
from pathlib import Path
from statistics import mean

import fitz

PDF_SHA = "1bd3bf58f53662457ee24e6cf2e3ed1dd63272408d9a8b9b162e0fc0af665edf"
# Physical PDF page, printed figure, receiving site, origin.
PANELS = [
    (60, 15, "Phillips", "Phillips"),
    (63, 16, "Indiantown", "Indiantown"),
    (65, 17, "Indiantown", "Phillips"),
    (67, 18, "Phillips", "Indiantown"),
]


def save_csv(path, records):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def survey(pdf):
    text = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True)
    pattern = re.compile(
        r"^\s*(-?\d+)\s+(Phil{1,2}ips Creek|Indiantown)\s+(Left|Right)\s*-\s*Tube\s+(-?\d+)([ADF])\s+(.+?)\s*$",
        re.M,
    )
    rows = []
    for match in pattern.finditer(text):
        level, site, organ, tube, position, values = match.groups()
        assert tube == level
        row = int(level)
        items = values.split()
        n = 2 if row in (-1, 0, 3, 5) else 3
        assert len(items) == n
        height, *floods = map(float, items)
        rows.append(
            dict(
                site="Indiantown" if site == "Indiantown" else "Phillips",
                organ=organ,
                row=row,
                position=position,
                z_reported_m=height,
                flood_2012_pct="" if row <= 0 else floods[0],
                flood_2013_pct="" if row in (3, 5) else floods[-1],
            )
        )
    assert (
        len(rows)
        == len({(r["site"], r["organ"], r["row"], r["position"]) for r in rows})
        == 96
    )
    return sorted(rows, key=lambda r: (r["site"], r["organ"], r["row"], r["position"]))


def figure_means(pdf, rows):
    out = []
    with fitz.open(pdf) as document:
        for number, figure, site, origin in PANELS:
            page = document[number - 1]
            shapes = page.get_drawings()
            vertical = sorted(
                [
                    s
                    for s in shapes
                    if s["type"] == "s"
                    and s["rect"].width < 0.01
                    and s["rect"].height > 200
                ],
                key=lambda s: s["rect"].y0,
            )
            horizontal = sorted(
                [
                    s
                    for s in shapes
                    if s["type"] == "s"
                    and s["rect"].width > 350
                    and s["rect"].height < 0.01
                ],
                key=lambda s: s["rect"].y0,
            )
            assert len(vertical) == len(horizontal) == 2
            for index, (v, h) in enumerate(zip(vertical, horizontal)):
                year = 2012 + index
                x0, y0, x1, _ = h["rect"]
                top = v["rect"].y0
                assert abs(y0 - v["rect"].y1) < 0.01 and abs(x0 - v["rect"].x0) < 0.01
                words = page.get_text("words")
                xlabels = [
                    w
                    for w in words
                    if w[4].isdigit()
                    and abs((w[1] + w[3]) / 2 - y0 - 13) < 2
                    and x0 - 6 < (w[0] + w[2]) / 2 < x1 + 6
                ]
                ylabels = [
                    w
                    for w in words
                    if w[4].isdigit()
                    and x0 - 38 < w[2] < x0
                    and top - 2 < (w[1] + w[3]) / 2 < y0 + 2
                ]
                xmax, ymax = (
                    max(int(w[4]) for w in xlabels),
                    max(int(w[4]) for w in ylabels),
                )
                assert (xmax, ymax) == (70, [800, 1200][index])
                # The PDF draws individual error bars immediately after drawing the two axes.
                # Their first two segments meet at the mean, including the clipped Figure 18a row.
                bars = sorted(
                    [s for s in shapes if h["seqno"] < s["seqno"] < h["seqno"] + 7],
                    key=lambda s: s["items"][0][1].x,
                )
                assert len(bars) == 6
                measured = {}
                for row in range(-1, 7):
                    subset = [r for r in rows if r["site"] == site and r["row"] == row]
                    percents = {r[f"flood_{year}_pct"] for r in subset}
                    assert len(subset) == 6 and len(percents) == 1
                    flood = percents.pop()
                    if flood != "":
                        measured[flood] = (row, subset)
                assert len(measured) == 6
                for shape, flood in zip(bars, sorted(measured)):
                    items = shape["items"]
                    first, second = items[:2]
                    assert first[0] == second[0] == "l" and first[2] == second[1]
                    assert (
                        first[1].x == first[2].x == second[2].x
                        and first[1].y > first[2].y > second[2].y
                    )
                    x, y = first[2]
                    x_read = xmax * (x - x0) / (x1 - x0)
                    assert abs(x_read - flood) < 0.035
                    mass = ymax * (y0 - y) / (y0 - top)
                    row, subset = measured[flood]
                    heights = {
                        organ: mean(
                            r["z_reported_m"] for r in subset if r["organ"] == organ
                        )
                        for organ in ("Left", "Right")
                    }
                    clipped = y < top
                    assert clipped == (figure == 18 and year == 2012 and row == 3)
                    out.append(
                        dict(
                            figure=figure,
                            site=site,
                            origin=origin,
                            year=year,
                            row=row,
                            flood_pct=flood,
                            flood_vector_pct=round(x_read, 5),
                            z_left_m=round(heights["Left"], 6),
                            z_right_m=round(heights["Right"], 6),
                            z_reported_m=round(mean(heights.values()), 6),
                            mass_g_m2=round(mass, 5),
                            off_scale=int(clipped),
                        )
                    )
    assert len(out) == 48 and sum(r["off_scale"] for r in out) == 1
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    assert hashlib.sha256(args.pdf.read_bytes()).hexdigest() == PDF_SHA
    args.out.mkdir(parents=True, exist_ok=True)
    pipes = survey(args.pdf)
    save_csv(args.out / "survey.csv", pipes)
    save_csv(args.out / "row-means.csv", figure_means(args.pdf, pipes))


if __name__ == "__main__":
    main()
