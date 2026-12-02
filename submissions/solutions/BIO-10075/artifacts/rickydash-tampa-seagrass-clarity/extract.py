"""Reduce field occurrences and independent EPCHC samples to transferable tables."""
import argparse
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
import rdata

ROOTED = {"Halodule","Halophila","Ruppia","Syringodium","Thalassia"}
CONSTANT = {"OTB":1.49,"HB":1.61,"MTB":1.49,"LTB":1.84}


def read_frame(path, name):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        return rdata.read_rda(path/(name+".RData"))[name]


def write(df, target, order):
    df.sort_values(order).to_csv(target, index=False, float_format="%.12g", lineterminator="\n")


def extract(source, out):
    out.mkdir(parents=True, exist_ok=True)
    raw = read_frame(source,"transect")
    r = raw[raw["var"].eq("Abundance")].copy()
    days = pd.to_datetime(r["Date"], unit="D", origin="unix")
    r["date"] = days.dt.strftime("%Y-%m-%d")
    r["mark_m"] = pd.to_numeric(r["Site"], errors="raise")
    r = r[days.dt.year.between(2001,2026) & days.dt.month.between(6,11) &
          r["mark_m"].ge(0) & r["mark_m"].mod(25).eq(0)].copy()
    r["mark_m"] = r["mark_m"].astype(int)
    if not r["aveval"].dropna().between(0,5).all():
        raise ValueError("A Braun-Blanquet score lies outside the expected scale")
    rooted = r["Savspecies"].isin(ROOTED)
    r["positive"] = rooted & r["aveval"].gt(0)
    r["uncertain"] = rooted & r["aveval"].isna()
    r["assessed"] = r["aveval"].notna()
    r = r.rename(columns={"Transect":"transect"})
    keys = ["transect","date","mark_m"]
    marks = r.groupby(keys, observed=True)[["positive","uncertain","assessed"]].any().reset_index()
    marks["status"] = np.select([marks["positive"], marks["uncertain"] | ~marks["assessed"]],
                                ["present","unknown"],default="absent")
    if marks.empty or not set(marks["status"]).issuperset({"present","absent"}):
        raise ValueError("No qualifying occupied and unoccupied marks")
    write(marks[keys+["status"]],out/"field-marks.csv",keys)
    water = read_frame(source,"epcdata")
    water = water[water["yr"].between(2001,2025) & water["bay_segment"].isin(CONSTANT)].copy()
    water["flagged"] = water["sd_q"].eq(">").fillna(False).astype(int)
    wkeys = ["bay_segment","epchc_station","yr","mo"]
    rows = water.groupby(wkeys, observed=True).agg(
        n_samples=("sd_m","size"), n_valid=("sd_m","count"), n_bottom_flag=("flagged","sum"),
        mean_secchi_m=("sd_m","mean")).reset_index()
    rows = rows.rename(columns={"bay_segment":"segment","epchc_station":"station","yr":"year","mo":"month"})
    for name in ("station","year","month"):
        rows[name] = rows[name].astype(int)
    write(rows,out/"water-months.csv",["station","year","month"])
    stations = read_frame(source,"stations").rename(columns={"epchc_station":"station","Latitude":"lat","Longitude":"lon","bay_segment":"segment"})
    stations["station"] = stations["station"].astype(int)
    write(stations[["station","segment","lat","lon"]],out/"stations.csv",["station"])
    points = read_frame(source,"trnpts").rename(columns={"TRAN_ID":"transect","LAT_DD":"lat","LONG_DD":"lon","bay_segment":"segment"})
    points = points[points["ID"].eq("START")]
    if points["transect"].duplicated().any() or stations["station"].duplicated().any():
        raise ValueError("Repeated geographic identifiers")
    write(points[["transect","segment","lat","lon"]],out/"transects.csv",["transect"])
    targets = read_frame(source,"targets").rename(columns={"bay_segment":"segment","la_target":"target_per_m"})
    targets = targets[targets["segment"].isin(CONSTANT)].copy()
    targets["secchi_constant"] = targets["segment"].map(CONSTANT)
    write(targets[["segment","target_per_m","secchi_constant"]],out/"targets.csv",["segment"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("out",type=Path)
    args = p.parse_args()
    extract(args.source,args.out)
