"""Score Case et al. Figure 4 against winter sapling censuses in HF106."""
import argparse
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

import pymupdf


PLOTS = (2, 4)
PRIMARY_YEARS = (2017, 2019, 2021, 2023)
CORE_HA = 0.09


def read_figure(path):
    """Use the fill of the legend marker and the major grid on the printed page."""
    with pymupdf.open(path) as pdf:
        page = pdf[0] if len(pdf) == 1 else pdf[10]
        paths = page.get_drawings()
        label, = [r for r in page.search_for("Black birch") if 380 < r.y0 < 410]
        legend = [d for d in paths if d["type"] == "fs"
                  and 0 < label.x0 - d["rect"].x1 < 6
                  and label.y0 <= (d["rect"].y0 + d["rect"].y1) / 2 <= label.y1]
        assert len(legend) == 1
        color = legend[0]["fill"]
        major = [d["rect"] for d in paths if d["type"] == "s"
                 and d["color"] and abs(d["color"][0] - 0.922) < 0.003
                 and 0.55 < d["width"] < 0.59]
        points = []
        for plot, xmin, xmax in ((2, 170, 318), (4, 318, 467)):
            for kind, top, bottom in (("field", 90, 230), ("model", 230, 367)):
                xgrid = sorted(r.x0 for r in major if xmin < r.x0 < xmax
                               and r.width < 0.01 and top < r.y0 and r.y1 < bottom
                               and r.height > 100)
                ygrid = sorted((r.y0 for r in major if xmin < r.x0 and r.x1 < xmax
                                and r.width > 130 and r.height < 0.01
                                and top < r.y0 < bottom), reverse=True)
                assert len(xgrid) == 4 and len(ygrid) == 5
                for d in paths:
                    if d["type"] != "fs" or d["fill"] != color:
                        continue
                    rect = d["rect"]
                    x, y = (rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2
                    if not (xmin < x < xmax and top < y < bottom):
                        continue
                    step = 5 + 15 * (x - xgrid[0]) / (xgrid[-1] - xgrid[0])
                    assert abs(step - round(step)) < 0.002
                    density = (ygrid[0] - y) * 10000 / (ygrid[0] - ygrid[-1])
                    points.append({"plot": plot, "series": kind, "step": round(step),
                                   "density": round(max(0.0, density), 3)})
        assert len(points) == 48
        return sorted(points, key=lambda row: (row["plot"], row["series"], row["step"]))


def read_counts(path):
    censuses = defaultdict(dict)
    fence_locations = {}
    with gzip.open(path, "rt", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            key = (int(row["plot"]), int(row["year"]))
            if key[0] not in PLOTS:
                continue
            code = row["species"]
            assert code not in censuses[key] and code != "BELE.BEAL"
            n = int(row["total"])
            assert n >= 0
            censuses[key][code] = n
            if code == "BELE" and key[1] in PRIMARY_YEARS:
                counts = [int(row[k]) for k in ("in_fence", "out_fence", "no_info")]
                assert min(counts) >= 0 and sum(counts) == n
                fence_locations[key] = counts
    return censuses, fence_locations


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def score(input_dir, output_dir):
    points = read_figure(input_dir / "case-figure4.pdf")
    census, fence = read_counts(input_dir / "saplings.csv.gz")
    curve = {(p["plot"], p["step"]): p["density"] for p in points if p["series"] == "model"}
    historical = [p for p in points if p["series"] == "field"]
    assert {(p["plot"], p["step"]) for p in historical} == {
        (plot, step) for plot in PLOTS for step in (4, 6, 8, 10)}
    max_alignment_error = max(abs(p["density"] - census[p["plot"], 2003 + p["step"]]["BELE"] / CORE_HA)
                              for p in historical)
    assert max_alignment_error < 2, "Published observations do not align with the permanent cores"
    rows = []
    for plot in PLOTS:
        for year in (2015, *PRIMARY_YEARS):
            counts = census[plot, year]
            n = counts["BELE"]
            field = n / CORE_HA
            model = curve[plot, year - 2003]
            prior13 = census[plot, 2013]["BELE"] / CORE_HA
            prior15 = census[plot, 2015]["BELE"] / CORE_HA
            rows.append({"plot": plot, "year": year, "step": year - 2003,
                         "black_birch_stems": n, "total_saplings": sum(counts.values()),
                         "observed_rank": 1 + sum(v > n for v in counts.values()),
                         "tied_at_rank": sum(v == n for v in counts.values()),
                         "observed": field, "model": model, "persistence_2013": prior13,
                         "persistence_2015": prior15, "signed_error": model - field,
                         "absolute_error": abs(model - field)})

    def summarize(subset):
        out = {"n": len(subset), "ranked_first_alone": sum(r["observed_rank"] == r["tied_at_rank"] == 1
                                                            for r in subset)}
        for k in ("model", "persistence_2013", "persistence_2015"):
            out["mae_" + k] = mean(abs(r[k] - r["observed"]) for r in subset)
        out["mean_signed_error"] = mean(r["signed_error"] for r in subset)
        out["gain_vs_2013"] = out["mae_persistence_2013"] - out["mae_model"]
        out["gain_vs_2015"] = out["mae_persistence_2015"] - out["mae_model"]
        out["individual_abs_error_range"] = [min(r["absolute_error"] for r in subset),
                                               max(r["absolute_error"] for r in subset)]
        return out

    primary = [r for r in rows if r["year"] in PRIMARY_YEARS]
    shared = [r for r in primary if 1 <= r["step"] - 1 and r["step"] + 1 <= 20]
    shifts = {}
    for shift in (-1, 0, 1):
        shifts[str(shift)] = mean(abs(curve[r["plot"], r["step"] + shift] - r["observed"])
                                  for r in shared)
    bounds = [mean(max(0, r["absolute_error"] - 5) for r in primary),
              mean(r["absolute_error"] + 5 for r in primary)]
    summary = {"historical_markers": len(historical), "max_alignment_error": max_alignment_error,
               "fence_location_by_core_year": {f"{p}-{y}": dict(zip(("inside", "outside", "unlocated"), v))
                                               for (p, y), v in sorted(fence.items())},
               "primary": summarize(primary),
               "by_plot": {str(p): summarize([r for r in primary if r["plot"] == p]) for p in PLOTS},
               "beyond_2019_synthesis": summarize([r for r in primary if r["year"] > 2019]),
               "prepublication_2015": summarize([r for r in rows if r["year"] == 2015]),
               "shift_common_dates": sorted({r["year"] for r in shared}), "shift_mae": shifts,
               "shift_common_persistence": summarize(shared), "digitizing_mae_bounds": bounds}
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "figure.csv", points)
    write_csv(output_dir / "plot-years.csv", rows)
    (output_dir / "scores.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("input_dir", type=Path)
    args.add_argument("output_dir", type=Path)
    parsed = args.parse_args()
    score(parsed.input_dir, parsed.output_dir)
