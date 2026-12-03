"""Independent checks from formatted NPS tables, a prefix-sum heat model and ACIS."""
import argparse
import csv
import gzip
import io
import json
from calendar import isleap
from pathlib import Path

import numpy as np
import pandas as pd

STAGES = ("green", "visible", "extension", "peduncle", "puffy")
CUMULATIVE = [24.7, 64.1, 86.3, 120.0, 159.6, 170.4]  # Maust et al. Table 2, column 3.


def field_file(path):
    df, = pd.read_html(io.BytesIO(gzip.decompress(path.read_bytes())), flavor="lxml")
    if list(df.columns) == list(range(7)):
        df.columns = df.iloc[0]
        df = df.iloc[1:].copy()
    assert len(df.columns) == 7 and str(df.columns[0]).lower() == "year"
    df.columns = ["year", *STAGES, "peak"]
    df["year"] = df["year"].astype(int)
    df = df.set_index("year").sort_index()
    for stage in df:
        labels = df[stage].str.replace(r"[^A-Za-z 0-9]", "", regex=True)
        df[stage] = pd.to_datetime(df.index.astype(str) + " " + labels, format="%Y %b %d")
    return df


def read_weather(folder):
    raw = pd.read_csv(folder / "ghcn-daily.csv.gz", dtype={"DATE": str, "Q_FLAG": str})
    assert raw.ID.eq("USW00013743").all()
    raw = raw.loc[raw.Q_FLAG.isna()].copy()
    raw["day"] = pd.to_datetime(raw.DATE, format="%Y%m%d")
    g = raw.pivot(index="day", columns="ELEMENT", values="DATA_VALUE").sort_index()
    assert len(g) == 2766 and g.notna().all().all()
    archive = json.loads(gzip.decompress((folder / "acis.json.gz").read_bytes()))
    assert "USW00013743 6" in archive["meta"]["sids"]
    a = pd.DataFrame(archive["data"], columns=["day", "TMAX", "TMIN"])
    a["day"] = pd.to_datetime(a["day"])
    a = a.set_index("day").loc[g.index, ["TMAX", "TMIN"]].astype(float)
    f_temp = g[["TMAX", "TMIN"]] * 0.18 + 32
    distance = (a - f_temp).abs()
    assert float(distance.max().max()) < 0.5
    official = g[["TMAX", "TMIN"]].mean(axis=1) / 10
    converted = (a.mean(axis=1) - 32) * 5 / 9
    return official, converted, float(distance.max().max())


def reconstruct(train, current, temp):
    targets = np.rint(20 * (CUMULATIVE[-1] - np.asarray(CUMULATIVE[:-1]))).astype(int) / 20
    starts = {y: pd.Timestamp(y, 2, 1) for y in current.index}
    arrays = {y: temp.loc[str(y)].to_numpy() for y in current.index}
    integrals = {y: np.r_[0., np.maximum(values - 2.8, 0).cumsum()] for y, values in arrays.items()}

    def index(y, start):
        calendar_day = min(start.day, 28) if start.month == 2 and not isleap(y) else start.day
        d = pd.Timestamp(y, start.month, calendar_day)
        return (d - starts[y]).days

    def prefix(y, stage, inclusive):
        start = index(y, train.at[y, stage])
        end = index(y, train.at[y, "peak"])
        return integrals[y][end+1] - integrals[y][start + (0 if inclusive else 1)]

    def predict(start, target, y, inclusive=False):
        idx = index(y, start)
        base = idx if inclusive else idx + 1
        # Machined floating-point degree sums can sit just below a tabulated tenth.
        k = int(np.searchsorted(integrals[y], integrals[y][base] + target - 1e-9))
        assert base < k < len(integrals[y])
        return k - 1 - idx

    training, roster = {}, []
    for stage, foreign in zip(STAGES, targets):
        cal = float(np.median((train.peak - train[stage]).dt.days))
        local = float(np.median([prefix(y, stage, False) for y in train.index]))
        local_inc = float(np.median([prefix(y, stage, True) for y in train.index]))
        training[stage] = [foreign, cal, local, local_inc]
        for y in range(2017, 2027):
            s = current.at[y, stage]
            observed = (current.at[y, "peak"] - s).days
            def weekly(year):
                j = index(year, current.at[y, "green"])
                return arrays[year][j+1:j+8].mean()
            week, reference = weekly(y), np.median([weekly(yr) for yr in train.index])
            roster.append({"year":y,"stage":stage,"start":s.strftime("%Y-%m-%d"),
                "peak":current.at[y,"peak"].strftime("%Y-%m-%d"),"observed_lead":observed,
                "field_heat_sum":integrals[y][index(y,current.at[y,"peak"])+1]-integrals[y][index(y,s)+1],
                "green_week_c":week,"green_week_reference_c":reference,"cool_week":week<reference,
                "calendar":cal,"seattle_weather":predict(s,foreign,y),"local_weather":predict(s,local,y),
                "seattle_analog":np.median([predict(s,foreign,d) for d in train.index]),
                "local_analog":np.median([predict(s,local,d) for d in train.index]),
                "seattle_include_start":predict(s,foreign,y,True),"local_include_start":predict(s,local_inc,y,True)})
    return pd.DataFrame(roster).set_index(["year","stage"]).sort_index(), training


def verify(folder, result_folder):
    train, current = field_file(folder/"nps-legacy.html.gz"), field_file(folder/"nps-current.html.gz")
    assert train.equals(current.loc[train.index])
    temperatures, acis, max_f = read_weather(folder)
    data, rules = reconstruct(train, current, temperatures)
    alt, _ = reconstruct(train, current, acis)
    with (folder / "seattle-table2.csv").open() as f:
        printed = list(csv.DictReader(f))
    np.testing.assert_allclose(np.cumsum([float(r["mean_degree_days"]) for r in printed]), CUMULATIVE)
    main = pd.read_csv(result_folder / "field-hindcasts.csv").set_index(["year","stage"]).sort_index()
    assert main.index.equals(data.index) and len(main) == 50
    pd.testing.assert_frame_equal(main[data.columns], data, check_dtype=False, atol=1e-8, rtol=0)
    summary = json.loads((result_folder / "scores.json").read_bytes())
    for stage, values in rules.items():
        np.testing.assert_allclose([summary["training"][stage][key] for key in
            ("seattle_threshold","local_days","local_threshold","local_threshold_include_start")], values, atol=1e-8)
    years = data.index.get_level_values("year")
    methods = ["calendar","seattle_weather","local_weather","seattle_analog","local_analog",
               "seattle_include_start","local_include_start"]
    groups = {"2018_2026":years>=2018,"including_2017":years>=2017,"2017_freeze":years==2017,
              "2026_postpublication":years==2026,"cool_after_green":(years>=2018)&data.cool_week,
              "other_after_green":(years>=2018)&~data.cool_week}
    metric_count = 0
    for name, mask in groups.items():
        for stage in STAGES:
            frame = data.loc[mask & (data.index.get_level_values("stage")==stage)]
            stored = summary["groups"][name][stage]
            assert len(frame) == stored["years"]
            if len(frame):
                errors = frame[methods].sub(frame.observed_lead, axis=0)
                np.testing.assert_allclose(errors.abs().mean(), [stored[m]["mae"] for m in methods])
                np.testing.assert_allclose(errors.mean(), [stored[m]["bias"] for m in methods])
                metric_count += 2 * len(methods)
    green = data.xs("green",level="stage").loc[2018:]
    g = abs(green.calendar-green.observed_lead) - abs(green.seattle_weather-green.observed_lead)
    deletions = [(g.sum()-v)/(len(g)-1) for v in g]
    np.testing.assert_allclose([min(deletions),max(deletions)],summary["green_delete_one_gain_range"])
    np.testing.assert_allclose(g.to_numpy(), [summary["green_annual_gain"][str(y)] for y in g.index])
    comparison = alt.xs("green",level="stage").loc[2018:]
    return {"historical_stage_cells_matched":train.size,"field_comparisons_verified":len(data),
            "method_durations_verified":len(data)*len(methods),"stage_summary_metrics_verified":metric_count,
            "alternate_station_extremes_compared":2*len(temperatures),"max_acis_difference_fahrenheit":round(max_f,8),
            "primary_green_mae":float(abs(green.seattle_weather-green.observed_lead).mean()),
            "issue_time_green_mae":float(abs(green.seattle_analog-green.observed_lead).mean()),
            "acis_green_mae":float(abs(comparison.seattle_weather-comparison.observed_lead).mean()),
            "acis_changed_seattle_dates_all_stages":int((data.seattle_weather!=alt.seattle_weather).sum())}


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for s in ("inputs","results","output"): p.add_argument(s,type=Path)
    a=p.parse_args()
    a.output.write_text(json.dumps(verify(a.inputs,a.results),indent=2,allow_nan=False)+"\n")
