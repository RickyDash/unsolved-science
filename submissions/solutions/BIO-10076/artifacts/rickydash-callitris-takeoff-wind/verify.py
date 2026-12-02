"""Independently decode the original spreadsheet and reconstruct the numerical record."""
import argparse
import json
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd

BOOK = "EData_PublicationsSeed_dispersalDataSeed_release_Callitris.xlsx"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
COLUMNS = ["source_row", "date", "season", "location", "height_m", "wind_ms", "distance_cm"]
LEVELS = ["season", "location", "height", "group_date"]
MODELS = ["individual_m", "peer_m", "inclusive_m", "calibrated_m", "spring_reference_m"]


def spreadsheet(path):
    rows = []
    with ZipFile(path) as book:
        sheets = ET.fromstring(book.read("xl/workbook.xml")).findall(f".//{NS}sheet")
        assert len(sheets) == 1 and sheets[0].get("name") == "daytime seed release"
        strings = ["".join(t.text or "" for t in s.iter(NS + "t"))
                   for s in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        for row in ET.fromstring(book.read("xl/worksheets/sheet1.xml")).iter(NS + "row"):
            cells = {}
            for cell in row.iter(NS + "c"):
                value = cell.findtext(NS + "v")
                if value is not None:
                    column = cell.get("r").rstrip("0123456789")
                    cells[column] = strings[int(value)] if cell.get("t") == "s" else float(value)
            if not cells:
                continue
            assert set(cells) == set("ABCDEF")
            if row.get("r") == "1":
                assert [cells[c].strip() for c in "ABCDEF"] == [
                    "Date", "Season", "Site", "Release height (m)", "Wind speed (m/s)", "Flight dist. (cm)"]
                continue
            date = datetime.strptime(cells["A"], "%d.%m.%y").date().isoformat()
            rows.append((int(row.get("r")), date, cells["B"], int(cells["C"]), int(cells["D"]),
                         cells["E"], cells["F"]))
    return pd.DataFrame(rows, columns=COLUMNS)


def mean_over_design(frame, measures, equal_seed):
    """Average up through releases, dates, heights, locations, and seasons."""
    if equal_seed:
        return measures.mean()
    values = measures.set_index(pd.MultiIndex.from_frame(frame[LEVELS]))
    for depth in range(len(LEVELS), 0, -1):
        values = values.groupby(level=list(range(depth))).mean()
    return values.mean()


def variance_terms(frame, equal_seed):
    change = frame["individual_m"] - frame["peer_m"]
    terms = pd.DataFrame({"cross": change * (frame.landing - frame.peer_m), "square": change**2})
    moment = mean_over_design(frame, terms, equal_seed)
    return moment.cross / moment.square, moment.square


def build(raw, *, fall=3., minimum=2, band=False, pool=False, equal_seed=False):
    f = raw.rename(columns={"source_row": "row", "wind_ms": "wind", "height_m": "height"}).copy()
    if band:
        f = f[f.wind.between(8/3.6, 25/3.6)].copy()
    retained = len(f)
    f["landing"] = f.pop("distance_cm") / 100
    f["group_date"] = "all" if pool else f.date
    reference = f[f.season == "spring"].groupby(["location", "height"]).wind.mean()
    f = f.join(reference.rename("reference"), on=["location", "height"])
    blocks = f.groupby(LEVELS).wind
    f["n"] = blocks.transform("size")
    # Explicitly average the other readings; no sum-minus-self calculation.
    def others(winds):
        a = winds.to_numpy()
        return np.array([np.delete(a, i).mean() for i in range(len(a))])
    f = f[f.n >= minimum].copy()
    f["peer_wind_ms"] = f.groupby(LEVELS).wind.transform(others)
    f["individual_m"] = f.wind * f.height / fall
    f["peer_m"] = f.peer_wind_ms * f.height / fall
    f["inclusive_m"] = f.groupby(LEVELS).wind.transform("mean") * f.height / fall
    f["spring_reference_m"] = f.pop("reference") * f.height / fall
    f["update_m"] = f.individual_m - f.peer_m
    pilot, _ = variance_terms(f[f.season == "spring"], equal_seed)
    f["calibrated_m"] = f.peer_m + pilot * f.update_m
    return f, pilot, retained


def summarize(frame, equal_seed):
    measures = {}
    for model in MODELS:
        residual = frame[model] - frame.landing
        measures[model + "_present"] = residual.notna().astype(float)
        measures[model + "_squared"] = residual.pow(2).fillna(0)
        measures[model + "_absolute"] = residual.abs().fillna(0)
        measures[model + "_signed"] = residual.fillna(0)
    totals = mean_over_design(frame, pd.DataFrame(measures), equal_seed)
    errors = {}
    for model in MODELS:
        coverage = totals[model + "_present"]
        if coverage == 0:
            errors[model] = None
            continue
        mse = totals[model + "_squared"] / coverage
        errors[model] = dict(n=int(frame[model].notna().sum()), mse_m2=mse, rmse_m=np.sqrt(mse),
                             mae_m=totals[model + "_absolute"] / coverage,
                             bias_m=totals[model + "_signed"] / coverage)
    fixed, local = errors["individual_m"], errors["peer_m"]
    beta, square = variance_terms(frame, equal_seed)
    gain = ((frame.peer_m-frame.landing)**2 - (frame.individual_m-frame.landing)**2)
    group_gain = gain.groupby([frame[k] for k in LEVELS]).sum()
    return dict(n=len(frame), locations=sorted(frame.location.unique()), dates=sorted(frame.date.unique()),
                groups=len(group_gain), groups_improving=(group_gain>1e-11).sum(), groups_tied=(abs(group_gain)<=1e-11).sum(),
                errors=errors, rmse_difference_m=fixed["rmse_m"]-local["rmse_m"],
                relative_rmse_improvement=1-fixed["rmse_m"]/local["rmse_m"],
                mse_saved_m2=local["mse_m2"]-fixed["mse_m2"], diagnostic_beta=beta, update_energy_m2=square)


def check(expected, actual, path="scores"):
    if isinstance(expected, dict):
        assert expected.keys() == actual.keys(), path
        for k, value in expected.items():
            check(value, actual[k], f"{path}.{k}")
    elif isinstance(expected, list):
        assert expected == list(actual), path
    elif isinstance(expected, float):
        np.testing.assert_allclose(actual, expected, atol=1e-9, rtol=0, err_msg=path)
    else:
        assert expected == actual, (path, expected, actual)


def frame_check(expected, actual, key):
    left = expected.sort_values(key).reset_index(drop=True)
    right = actual[left.columns].sort_values(key).reset_index(drop=True)
    pd.testing.assert_frame_equal(left, right, check_dtype=False, check_exact=False, rtol=0, atol=1e-9)


def verify(sources, inputs, results):
    raw = spreadsheet(sources / BOOK)
    assert raw.source_row.is_unique and len(raw) == 1080
    frame_check(pd.read_csv(inputs / "releases.csv"), raw, "source_row")
    sites = pd.read_csv(sources / "Sampling_locations.csv", header=None, usecols=[0,1,2])
    assert set(sites[0]) == {f"Site {i}" for i in raw.location}
    assert sites[[1,2]].drop_duplicates().shape[0] == 6
    assert sites[1].between(135, 137).all() and sites[2].between(-35,-32).all()
    scores = json.loads((results / "scores.json").read_text())
    variants = {"primary":{}, "method_wind_band":{"band":True}, "at_least_five":{"minimum":5},
                "fall_2_4_ms":{"fall":2.4}, "fall_3_6_ms":{"fall":3.6}, "pooled_dates":{"pool":True},
                "equal_release":{"equal_seed":True}}
    assert set(variants) == {"primary", *scores["variants"]}
    for name, options in variants.items():
        f, pilot, count = build(raw, **options)
        panels = {"later":f[f.season!="spring"]}
        panels.update(dict(tuple(f.groupby("season"))))
        output = dict(retained_source_rows=count, rows_without_group=count-len(f), spring_beta=pilot,
                      panels={p:summarize(df, options.get("equal_seed",False)) for p,df in panels.items()})
        check(scores["primary"] if name=="primary" else scores["variants"][name], output, name)
        if name != "primary":
            continue
        frame_check(pd.read_csv(results / "predictions.csv"), f, "row")
        blocks = []
        for (season,site,height,day), block in f.groupby(LEVELS):
            a = ((block.individual_m-block.landing)**2).mean()
            b = ((block.peer_m-block.landing)**2).mean()
            blocks.append(dict(season=season,location=site,height_m=height,date=day,n=len(block),
                               mean_wind_ms=block.wind.mean(),mean_observed_m=block.landing.mean(),
                               individual_rmse_m=np.sqrt(a),peer_rmse_m=np.sqrt(b),squared_loss_saved_m2=b-a))
        frame_check(pd.read_csv(results / "groups.csv"), pd.DataFrame(blocks), ["date","location","height_m"])
    assert set(scores["omit_location"]) == {str(p) for p in raw.location.unique()}
    assert set(scores["omit_later_date"]) == set(raw.loc[raw.season!="spring","date"])
    for place, expected in scores["omit_location"].items():
        f, beta, _ = build(raw[raw.location!=int(place)])
        check(expected, {"spring_beta":beta, "later":summarize(f[f.season!="spring"], False)}, place)
    for day, expected in scores["omit_later_date"].items():
        f, _, _ = build(raw[raw.date!=day])
        check(expected, summarize(f[f.season!="spring"], False), day)
    print("Verified 1080 source rows, six locations, 1079 paired predictions, 84 group summaries,")
    print("four panels in seven analysis settings, six omitted locations and 14 omitted dates.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("sources","inputs","results"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    verify(args.sources, args.inputs, args.results)
