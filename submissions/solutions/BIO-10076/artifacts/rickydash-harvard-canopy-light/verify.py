"""Rebuild the sensor-by-spring table with pandas from the full releases or compact source extracts."""
import argparse
import itertools
import json
from pathlib import Path
import numpy as np
import pandas as pd

PLOTS = sorted(["c3", "b2", "c2", "e3", "f3", "f2"])
YEARS = range(2015, 2024)
CONFIG = {
    "primary": (.75, 0, 2, 95,180,"on"),
    "gcc50": (.50, 0, 2, 95,180,"on"),
    "gcc90": (.90, 0, 2, 95,180,"on"),
    "two_days_earlier": (.75,-2,2,95,180,"on"),
    "two_days_later": (.75,2,2,95,180,"on"),
    "nine_day_light": (.75,0,4,95,180,"on"),
    "alternate_light_references": (.75,0,2,90,185,"on"),
    "half_past_light": (.75,0,2,95,180,"half"),
    "hour_average_light": (.75,0,2,95,180,"both"),
}


def read(folder, kind, stamp, fields):
    full = folder / (kind + ".csv")
    file = full if full.is_file() else folder / (kind + ".csv.gz")
    df = pd.read_csv(file, comment="#", usecols=[stamp,*fields], parse_dates=[stamp]).set_index(stamp)
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)
    sub = df.loc[df.index.year.isin(YEARS) & (df.index.dayofyear>=88) & (df.index.dayofyear<=212)]
    assert sub.index.is_unique
    return sub


def camera(folder):
    data = read(folder, "camera","date",["image_count","gcc_90","snow_flag","outlierflag_gcc_90"])
    marked = lambda c: data[c].fillna(0).astype(str).str.lower().isin({"yes","true","y","1","1.0"})
    values = data["gcc_90"].where((data.image_count>=3) & ~marked("snow_flag") & ~marked("outlierflag_gcc_90"))
    dates = {}
    for year in YEARS:
        days = pd.date_range(f"{year}-01-01",periods=212)
        filt = values.reindex(days).rolling(3,center=True,min_periods=2).median().set_axis(days.dayofyear)
        base = filt.loc[95:109].dropna()
        rise = filt.loc[115:170].dropna()
        for level in [.5,.75,.9]:
            dates[(year,level)] = None
            if len(base)<8 or len(rise)<28:
                continue
            amp = np.quantile(rise,.95)-base.median()
            if amp<.02:
                continue
            above = filt >= base.median() + level*amp
            crossing = (above & above.shift(-1,fill_value=False)).loc[110:165]
            if crossing.any():
                dates[(year,level)] = int(crossing.idxmax())
    return dates


def measured(folder):
    top = read(folder,"above","datetime",["par.29"]).iloc[:,0]
    low = read(folder,"under","datetime",["par_"+s+"_ave" for s in PLOTS])
    low.columns=[c[4:6] for c in low.columns]
    top = top.loc[(top.index.minute==0)&(top.index.hour>=9)&(top.index.hour<=15)]
    top = top.where(top.between(50,2400))
    low = low.where((low>=0)&(low<=2400))
    first = low.reindex(top.index)
    second = low.reindex(top.index + pd.Timedelta(minutes=30)).set_axis(top.index)
    out = {}
    for key,x in {"on":first,"half":second,"both":(first+second)/2}.items():
        repeat = pd.DataFrame({p: top for p in PLOTS})
        numer = x.where(repeat.notna()).groupby(x.index.normalize()).sum(min_count=6)
        denom = repeat.where(x.notna()).groupby(x.index.normalize()).sum(min_count=6)
        out[key] = numer/denom
    return out


def calc(dates, ratios):
    rows=[]
    for name,(fraction,offset,radius,base,summer,align) in CONFIG.items():
        for year in YEARS:
            ticks = pd.date_range(f"{year}-01-01",periods=212)
            vals = ratios[align].reindex(ticks).set_axis(ticks.dayofyear)
            before=vals.loc[base:base+14]
            after=vals.loc[summer:summer+24]
            starts=before.median().where(before.count()>=8)
            ends=after.median().where(after.count()>=13)
            moving=vals.rolling(5,min_periods=3,center=True).median()
            smooth=vals.rolling(2*radius+1,min_periods=radius+1,center=True).median()
            cam=dates[year,fraction]
            for site in PLOTS:
                d = None if cam is None else cam + offset
                a,b = starts[site],ends[site]
                g=smooth.loc[d,site] if d is not None else np.nan
                r,shade,lag=np.nan,np.nan,np.nan
                if d is None:
                    reason="camera coverage or threshold"
                elif pd.isna(a) or pd.isna(b):
                    reason="light reference coverage"
                elif a-b<=.05:
                    reason="light decline <= 0.05"
                elif pd.isna(g):
                    reason="event light coverage"
                else:
                    reason="eligible"
                    r=(g-b)/(a-b)
                    below=((moving[site]-b)/(a-b)<=.1).loc[110:179]
                    run=below & below.shift(-1,fill_value=False) & below.shift(-2,fill_value=False)
                    if run.any():
                        shade=int(run.idxmax())
                        lag=shade-d
                rows.append(dict(scenario=name,year=year,plot=site,camera_doy=d,spring_T=a,event_T=g,
                                 summer_T=b,remaining=r,light90_doy=shade,lag_days=lag,status=reason))
    return pd.DataFrame(rows)


def paired(series):
    x=series.dropna().to_numpy()
    i,j=np.triu_indices(len(x),1)
    return np.median(np.abs(x[i]-x[j])) if len(i) else np.nan


def audit(data, report):
    e=data.dropna(subset=["remaining"])
    annual=e.groupby("year").remaining.median()
    by_year=e.groupby("year").remaining.apply(paired)
    by_site=e.groupby("plot").remaining.apply(paired)
    annual_lag=e.groupby("year").lag_days.median()
    metrics={"eligible":len(e),"years":len(annual),"plots":e["plot"].nunique(),
             "median_annual_remaining":annual.median(),"min_annual_remaining":annual.min(),"max_annual_remaining":annual.max(),
             "near_summer_count":(e.remaining<=.10).sum(),"lag_count":e.lag_days.notna().sum(),
             "median_annual_lag_days":annual_lag.median(),"within_year_pair_difference":by_year.median(),
             "within_plot_pair_difference":by_site.median()}
    for k,v in metrics.items():
        np.testing.assert_allclose(v,report[k],atol=1e-10,rtol=0,err_msg=k)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,default=Path("input"))
    p.add_argument("--results",type=Path,default=Path("results"))
    args=p.parse_args()
    attempt=calc(camera(args.source),measured(args.source))
    reference=pd.read_csv(args.results/"sensor_year.csv")
    ix=["scenario","year","plot"]
    pd.testing.assert_frame_equal(attempt.set_index(ix).sort_index(),reference.set_index(ix).sort_index(),
                                  check_dtype=False,rtol=0,atol=1e-10)
    stats=json.loads((args.results/"results.json").read_text())
    for k,g in attempt.groupby("scenario"):
        audit(g,stats["comparisons"][k])
    prim=attempt[attempt.scenario=="primary"]
    eligible=prim.dropna(subset=["remaining"]).assign(event_minus_summer=lambda t:t["event_T"]-t["summer_T"])
    detail=stats["primary_diagnostics"]
    for key,num in detail["annual_median_transmission"].items():
        np.testing.assert_allclose(eligible.groupby("year")[key].median().median(),num,rtol=0,atol=1e-10)
    for tol,num in detail["counts_at_tolerances"].items():
        assert (eligible.remaining<=float(tol)).sum() == num
    np.testing.assert_allclose([eligible.remaining.min(),eligible.remaining.max()],
                               [detail["minimum_remaining"],detail["maximum_remaining"]],rtol=0,atol=1e-10)
    annual=eligible.groupby("year").remaining.median()
    for yr,num in detail["leave_one_year_out"].items():
        np.testing.assert_allclose(annual.drop(int(yr)).median(),num,rtol=0,atol=1e-10)
    availability=prim.pivot(index="year",columns="plot",values="remaining").notna()
    panels=[]
    for k in range(2,len(PLOTS)+1):
        for ps in itertools.combinations(PLOTS,k):
            yr=availability.loc[:,list(ps)].all(axis=1)
            panel=yr[yr].index.tolist()
            if len(panel)>=3:
                panels.append((len(panel)*k,len(panel),ps,panel))
    selected=stats["primary_balanced_panel"]
    _,_,sites,years=sorted(panels,key=lambda a:(-a[0],-a[1],a[2]))[0]
    assert tuple(selected["selected_plots"]) == sites and selected["selected_years"]==years
    audit(prim.loc[prim["plot"].isin(sites)&prim["year"].isin(years)],selected["results"])
    print(f"Independent pandas reconstruction matched {len(attempt)} rows, all nine scenario summaries and the complete repeated-position panel (absolute tolerance 1e-10).")


if __name__=="__main__":
    main()
