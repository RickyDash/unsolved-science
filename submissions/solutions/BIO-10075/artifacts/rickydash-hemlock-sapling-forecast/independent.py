"""Independently pair the plotted line vertices with HF106 counts and audit every score."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pdfplumber


def trace(pdf_path):
    with pdfplumber.open(pdf_path) as doc:
        page = doc.pages[0 if len(doc.pages) == 1 else 10]
        assert "Logged plot 2" in page.extract_text() and "Logged plot 4" in page.extract_text()
        # The black-birch key on the printed legend is the salmon line.
        key, = [line for line in page.lines if 214 < line["x0"] < 216
                and 396 < line["top"] < 397 and 6 < line["x1"] - line["x0"] < 9]
        color = key["stroking_color"]
        result = {}
        for plot, left, right in [(2, 171, 318), (4, 318, 467)]:
            for label, ymin, ymax in [("field", 89, 230), ("model", 230, 367)]:
                segment, = [c for c in page.curves if not c["fill"] and c["stroking_color"] == color
                            and left < c["x0"] < c["x1"] < right and c["x1"] - c["x0"] > 35
                            and ymin < c["top"] < c["bottom"] < ymax]
                grid = [l for l in page.lines if 0.56 < l["linewidth"] < 0.58
                        and left < l["x0"] and l["x1"] < right
                        and ymin < l["top"] and l["bottom"] < ymax]
                horiz = sorted({l["top"] for l in grid if l["x1"] - l["x0"] > 130}, reverse=True)
                vert = sorted({l["x0"] for l in grid if l["bottom"] - l["top"] > 100})
                assert len(horiz) == 5 and len(vert) == 4
                x_slope, x_intercept = np.polyfit([5, 10, 15, 20], vert, 1)
                y_slope, y_intercept = np.polyfit(horiz, [0, 2500, 5000, 7500, 10000], 1)
                # The PDF uses a collinear cubic segment where the series is flat.
                vertices = np.array([op[-1] for op in segment["path"] if op[0] in ("m", "l", "c")])
                assert np.all(np.diff(vertices[:, 0]) > 0)
                steps = range(1, 21) if label == "model" else (4, 6, 8, 10)
                for step in steps:
                    x = x_slope * step + x_intercept
                    nearest = np.argmin(abs(vertices[:, 0] - x))
                    # Identify a drawn annual vertex before interpolating across a flat segment.
                    y = (vertices[nearest, 1] if abs(vertices[nearest, 0] - x) < 0.02
                         else np.interp(x, vertices[:, 0], vertices[:, 1]))
                    result[plot, label, step] = max(0.0, y_slope * y + y_intercept)
    return result


def validate(pdf, field_file, results):
    fig = trace(pdf)
    printed = pd.read_csv(results / "figure.csv").set_index(["plot", "series", "step"])
    differences = [abs(v - printed.at[k, "density"]) for k, v in fig.items()]
    assert len(fig) == len(printed) == 48 and max(differences) < 2.0
    raw = pd.read_csv(field_file)
    assert not raw.duplicated(["plot", "year", "species"]).any()
    table = raw.pivot(index=["plot", "year"], columns="species", values="total")
    field = table["BELE"].unstack(level="year")
    years = [2015, 2017, 2019, 2021, 2023]
    index = pd.MultiIndex.from_product([[2, 4], years], names=["plot", "year"])
    rows = pd.DataFrame(index=index)
    rows["n"] = [field.at[p, yr] for p, yr in index]
    rows["observed"] = rows["n"] * (10000 / (30 * 30))
    rows["model"] = [fig[p, "model", yr - 2003] for p, yr in index]
    rows["rank"] = table.rank(ascending=False, method="min", axis=1).loc[index, "BELE"]
    rows["ties"] = table.loc[index].eq(rows["n"], axis=0).sum(axis=1)
    for yr in (2013, 2015):
        rows[f"persistence_{yr}"] = [field.at[p, yr] / 0.09 for p, _ in index]
    main = pd.read_csv(results / "plot-years.csv").set_index(["plot", "year"])
    assert np.array_equal(main.black_birch_stems, rows.n)
    assert np.array_equal(main.total_saplings, table.loc[index].sum(axis=1))
    assert np.array_equal(main.observed_rank, rows["rank"])
    assert np.array_equal(main.tied_at_rank, rows.ties)
    for k in ("observed", "persistence_2013", "persistence_2015"):
        np.testing.assert_allclose(main[k], rows[k], rtol=0, atol=1e-8)

    stored = json.loads((results / "scores.json").read_text())
    locations = raw[(raw["species"] == "BELE") & raw["plot"].isin([2, 4])
                    & raw["year"].isin([2017, 2019, 2021, 2023])]
    assert len(locations) == 8
    for r in locations.itertuples():
        record = stored["fence_location_by_core_year"][f"{r.plot}-{r.year}"]
        assert [record[k] for k in ("inside", "outside", "unlocated")] == [r.in_fence, r.out_fence, r.no_info]
    years_field = rows.index.get_level_values("year")
    later = rows.loc[years_field >= 2017]
    dates = later.index.get_level_values("year")
    common = later.loc[dates < 2023]
    groups = [(later, stored["primary"]), (later.xs(2), stored["by_plot"]["2"]),
              (later.xs(4), stored["by_plot"]["4"]),
              (later.loc[dates > 2019], stored["beyond_2019_synthesis"]),
              (rows.loc[years_field == 2015], stored["prepublication_2015"]),
              (common, stored["shift_common_persistence"])]
    for grp, entry in groups:
        err = grp.model - grp.observed
        scores = {k: np.mean(np.abs(grp[k] - grp.observed))
                  for k in ("model", "persistence_2013", "persistence_2015")}
        for k, value in scores.items():
            assert abs(value - entry["mae_" + k]) < 2
        for y in (2013, 2015):
            assert abs(scores[f"persistence_{y}"] - scores["model"] - entry[f"gain_vs_{y}"]) < 2
        assert abs(err.mean() - entry["mean_signed_error"]) < 2
        assert np.allclose([err.abs().min(), err.abs().max()], entry["individual_abs_error_range"],
                           rtol=0, atol=2)
        assert len(grp) == entry["n"]
        assert int(((grp["rank"] == 1) & (grp.ties == 1)).sum()) == entry["ranked_first_alone"]
    for shift in (-1, 0, 1):
        expected = [abs(fig[p, "model", y - 2003 + shift] - common.at[(p, y), "observed"])
                    for p, y in common.index]
        assert abs(np.mean(expected) - stored["shift_mae"][str(shift)]) < 2
    error = abs(later.model - later.observed)
    assert np.allclose([np.maximum(error - 5, 0).mean(), (error + 5).mean()],
                       stored["digitizing_mae_bounds"], rtol=0, atol=2)
    calibration = [abs(val - field.at[p, step + 2003] / 0.09)
                   for (p, label, step), val in fig.items() if label == "field"]
    assert len(calibration) == 8 and max(calibration) < 2
    return {"figure_points_checked": len(fig), "historical_counts_checked": len(calibration),
            "plot_years_checked": len(rows), "score_groups_checked": len(groups),
            "maximum_marker_vs_line_difference": round(max(differences), 6),
            "maximum_historical_reconstruction_error": round(max(calibration), 6),
            "independent_primary_mae": round(error.mean(), 6),
            "independent_gain_vs_2013": round((later.persistence_2013 - later.observed).abs().mean()
                                              - error.mean(), 6),
            "independent_gain_vs_2015": round((later.persistence_2015 - later.observed).abs().mean()
                                              - error.mean(), 6)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("field_csv", type=Path)
    p.add_argument("results", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    a.output.write_text(json.dumps(validate(a.pdf, a.field_csv, a.results), indent=2) + "\n")
