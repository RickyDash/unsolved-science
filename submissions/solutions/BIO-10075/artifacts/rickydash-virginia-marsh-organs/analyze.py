"""Compare the two fixed elevation curves and a first-year mean on the 2013 harvests."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean


def read_json(path):
    return json.loads(path.read_text())


def save(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def read_rows(path):
    with path.open() as stream:
        out = list(csv.DictReader(stream))
    for r in out:
        for k in ("figure", "year", "row", "off_scale"):
            r[k] = int(r[k])
        for k in ("z_reported_m", "z_left_m", "z_right_m", "mass_g_m2"):
            r[k] = float(r[k])
    return out


def shape(z, low, high):
    if z <= low or z >= high:
        return 0.0
    return 4 * (z - low) * (high - z) / (high - low) ** 2


def amplitude(train, feature):
    denominator = sum(feature(r) ** 2 for r in train)
    if denominator <= 0:
        raise ValueError("Growth curve has no support among calibration rows")
    return max(0, sum(feature(r) * r["mass_g_m2"] for r in train) / denominator)


def metrics(rows):
    errors = [r["forecast_g_m2"] - r["observed_g_m2"] for r in rows]
    return {
        "n": len(errors),
        "rmse": math.sqrt(mean(e * e for e in errors)),
        "mae": mean(abs(e) for e in errors),
        "bias": mean(errors),
    }


def equal_group_metrics(group_results):
    return {
        "n": sum(r["n"] for r in group_results),
        "rmse": math.sqrt(mean(r["rmse"] ** 2 for r in group_results)),
        "mae": mean(r["mae"] for r in group_results),
        "bias": mean(r["bias"] for r in group_results),
    }


def single_case(rows, model, datums, annual_msl, case):
    delta = datums["NAVD88"] - datums["MSL"] if case != "caption_msl" else 0.0
    shift = {
        y: -msl if case == "annual_gauge_msl" else delta
        for y, msl in annual_msl.items()
    }
    col = {"left_organ": "z_left_m", "right_organ": "z_right_m"}.get(
        case, "z_reported_m"
    )
    low = model["lower_m_MSL"]
    high = model["Wachapreague_total_MMMHW_m"] + model["upper_allowance_m"]
    mhw = datums["MHW"] - datums["MSL"]
    if case == "half_mean_range":
        mhw = model["Wachapreague_total_mean_range_m"] / 2
    features = {
        "monthly_max": lambda r: shape(r[col] + shift[r["year"]], low, high),
        "mean_high": lambda r: shape(r[col] + shift[r["year"]], low, mhw),
        "year_one_mean": lambda r: 1.0,
    }
    predictions, peaks, amplitudes = [], [], []
    pairs = sorted({(r["site"], r["origin"]) for r in rows})
    assert len(pairs) == 4
    for site, origin in pairs:
        group = [r for r in rows if (r["site"], r["origin"]) == (site, origin)]
        train = [
            r
            for r in group
            if r["year"] == 2012 and not (case == "omit_off_scale" and r["off_scale"])
        ]
        test = [r for r in group if r["year"] == 2013]
        assert len(test) == 6
        for name, feature in features.items():
            scale = amplitude(train, feature)
            amplitudes.append(
                dict(
                    site=site,
                    origin=origin,
                    model=name,
                    n_train=len(train),
                    scale_g_m2=scale,
                )
            )
            for r in test:
                predictions.append(
                    dict(
                        site=site,
                        origin=origin,
                        row=r["row"],
                        model=name,
                        shared_with_2012=int(r["row"] > 0),
                        observed_g_m2=r["mass_g_m2"],
                        forecast_g_m2=feature(r) * scale,
                    )
                )
            if name == "year_one_mean":
                continue
            for year, period in [(2012, train), (2013, test)]:
                best = max(feature(r) for r in period)
                choices = [
                    r for r in period if math.isclose(feature(r), best, abs_tol=1e-12)
                ]
                observed = max(r["mass_g_m2"] for r in period)
                maxima = [r for r in period if r["mass_g_m2"] == observed]
                peaks.append(
                    dict(
                        year=year,
                        site=site,
                        origin=origin,
                        model=name,
                        predicted_rows=[r["row"] for r in choices],
                        observed_rows=[r["row"] for r in maxima],
                        correct=all(r in maxima for r in choices),
                        missed_biomass_g_m2=observed
                        - mean(r["mass_g_m2"] for r in choices),
                    )
                )
    strata = {
        "all": lambda r: True,
        "shared_heights": lambda r: r["shared_with_2012"],
        "new_heights": lambda r: not r["shared_with_2012"],
    }
    scores = {}
    groups = {}
    for name in features:
        scores[name] = {}
        for label, keep in strata.items():
            values = []
            for site, origin in pairs:
                selected = [
                    r
                    for r in predictions
                    if r["model"] == name
                    and r["site"] == site
                    and r["origin"] == origin
                    and keep(r)
                ]
                metric = metrics(selected)
                values.append(metric)
                if label == "all":
                    groups.setdefault(f"{site} organ, {origin} origin", {})[name] = (
                        metric
                    )
            scores[name][label] = equal_group_metrics(values)
    return (
        {
            "datum_addition_by_year_m": shift,
            "lower_m_msl": low,
            "monthly_upper_m_msl": high,
            "mean_upper_m_msl": mhw,
            "scores": scores,
            "group_scores": groups,
            "amplitudes": amplitudes,
            "peak_rows": peaks,
        },
        predictions,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = read_rows(args.input / "row-means.csv")
    datums = {
        r["name"]: r["value"]
        for r in read_json(args.input / "noaa-datums.json")["datums"]
    }
    model = read_json(args.input / "model.json")
    args.output.mkdir(parents=True, exist_ok=True)
    monthly = read_json(args.input / "noaa-monthly.json")["data"]
    annual_msl = {}
    for y in (2012, 2013):
        months = [r for r in monthly if int(r["year"]) == y and r["inferred"] == "0"]
        assert len({r["month"] for r in months}) == len(months) == 12
        annual_msl[y] = mean(float(r["MSL"]) for r in months)
    detail = []
    study = {}
    for case in (
        "primary",
        "caption_msl",
        "left_organ",
        "right_organ",
        "half_mean_range",
        "annual_gauge_msl",
        "omit_off_scale",
    ):
        info, predictions = single_case(rows, model, datums, annual_msl, case)
        study[case] = info
        detail.extend(dict(case=case, **r) for r in predictions)
    with (args.output / "forecasts.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(detail[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(detail)
    save(args.output / "scores.json", study)


if __name__ == "__main__":
    main()
