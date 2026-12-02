"""Independently reconstruct every belt and score using pandas from the release or excerpts."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pandas as pd

TAXA=["PICO","PIEN","PIPO","PSME"]


def load_inputs(path, release):
    if release:
        with ZipFile(release) as z:
            out=[]
            for filename in ("Sitedata_FINAL.csv","Transectdata_FINAL.csv"):
                name,=[k for k in z.namelist() if k.endswith("/"+filename)]
                with z.open(name) as f:
                    out.append(pd.read_csv(f))
            return out
    return pd.read_csv(path/"sites.csv"), pd.read_csv(path/"transects.csv")


def rebuild(site,tree):
    idx=["Spring_Name","Transect_ID"]
    obs=tree.pivot_table(index=idx,columns="Species",values="Count",aggfunc="sum",fill_value=0)
    bins=tree.pivot_table(index=idx,columns="Distance_range_m",values="Count",aggfunc="sum",fill_value=0)
    # Area for each 10 m segment occurs once for each species or stem row.
    footprint=tree[[*idx,"Distance_range_m","Area_m2"]].drop_duplicates()
    assert footprint.groupby(idx).size().eq(4).all()
    area=footprint.groupby(idx).Area_m2.sum()
    dist=tree[[*idx,"Average_dist_to_live_tree","Transect_width_m"]].drop_duplicates()
    assert not dist.duplicated(idx).any()
    table=obs.join(bins.add_prefix("n_")).join(area.rename("area_m2"))
    table=table.reset_index().merge(dist,on=idx,validate="one_to_one").merge(site,on="Spring_Name",validate="many_to_one")
    table=table.rename(columns={"Spring_Name":"spring","Transect_ID":"belt","Transect_width_m":"width_m",
        "Average_dist_to_live_tree":"distance_m","Fire_Year":"fire_year","Fire_Names":"fire_names",
        "Severity_sequence":"fire_sequence","sev_1988":"severity_1988","sev_2000":"severity_2000","sev_2006":"severity_2006",
        "Years_Since_Fire":"years_since_label"})
    table["stems"]=table[TAXA].sum(axis=1)
    table["occupied"]=table.stems.gt(0).astype(int)
    table["density_ha"]=table.stems*10000/table.area_m2
    table["field_high"]=table.Burn_Severity.eq("High")
    table["non2000_year"]=table.field_high & table.fire_year.isin([1988,2006])
    table["primary"]=table.non2000_year & table.severity_2000.isna() & ~table.fire_names.str.contains("Diamond",case=False)
    return table


def safe_mean(vals):
    return np.mean(vals) if len(vals) else np.nan


def compare(a,b,path=""):
    if isinstance(b,dict):
        assert set(a)==set(b),f"Fields at {path}: {set(a)^set(b)}"
        for k in b:
            compare(a[k],b[k],path+"/"+k)
    elif b is None:
        assert pd.isna(a),path
    else:
        np.testing.assert_allclose(a,b,rtol=0,atol=1e-9,err_msg=path)


def score(df,th=95,fill=False):
    t=df.copy() if fill else df.dropna(subset=["distance_m"]).copy()
    actual=t.occupied.to_numpy(dtype=bool)
    hit=t.distance_m.fillna(500).le(th).to_numpy()
    far=t.loc[~hit]
    tp,tn,fp,fn=(np.count_nonzero(x) for x in (hit & actual,~hit & ~actual,hit & ~actual,~hit & actual))
    sen=hit[actual].mean() if actual.any() else np.nan
    spe=(~hit[~actual]).mean() if (~actual).any() else np.nan
    acc=safe_mean(hit==actual)
    base=safe_mean(actual)
    t["match"]=(hit==actual).astype(float)
    spring_presence=t.groupby("spring").occupied.mean()
    majority_by_site={s:spring_presence.drop(s).mean()>=.5 for s in spring_presence.index}
    loo=(t.spring.map(majority_by_site)==t.occupied).mean() if len(spring_presence)>1 else np.nan
    means=t.assign(near=hit).pivot_table(index="spring",columns="near",values="density_ha",aggfunc="mean")
    means=means.reindex(columns=[False,True])
    paired=(means.iloc[:,1]-means.iloc[:,0]).dropna().to_dict()
    groups={}
    for group,subset in [("near",t.loc[hit]),("far",far)]:
        groups[group]={"belts":len(subset),"occupied":subset.occupied.sum(),"density_mean_ha":subset.density_ha.mean(),
                     "density_median_ha":subset.density_ha.median(),"min_area_m2":subset.area_m2.min(),
                     "max_area_m2":subset.area_m2.max(),"occupied_excluding_lodgepole":subset[["PIEN","PIPO","PSME"]].sum(axis=1).gt(0).sum()}
    outer=far.n_30_40.gt(0)
    inner=far.n_0_10.gt(0)
    return dict(belts=len(t),springs=t.spring.nunique(),**groups,
            matrix=dict(true_present=tp,false_present=fp,false_empty=fn,true_empty=tn),
            far_occupied_fraction=far.occupied.mean(),accuracy=acc,sensitivity=sen,specificity=spe,
            balanced_accuracy=(sen+spe)/2,always_present_accuracy=base,leave_spring_out_majority_accuracy=loo,
            accuracy_minus_always_present=acc-base,accuracy_minus_heldout_majority=acc-loo,
            spring_weighted_accuracy=t.groupby("spring").match.mean().mean(),
            spring_weighted_far_occupancy=far.groupby("spring").occupied.mean().mean(),
            springs_with_far=far.spring.nunique(),n_imputed=t.distance_m.isna().sum(),
            paired_segment_occupancy={"both":(inner&outer).sum(),"margin_only":(inner&~outer).sum(),
                "outer_only":(~inner&outer).sum(),"neither":(~inner&~outer).sum()},
            matched_spring_density_difference=paired,mean_matched_density_difference=safe_mean(list(paired.values())))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,default=Path("input"))
    p.add_argument("--release",type=Path,help="Use the full original ZIP instead of the column extracts")
    p.add_argument("--results",type=Path,default=Path("results"))
    args=p.parse_args()
    sites,trees=load_inputs(args.input,args.release)
    table=rebuild(sites,trees)
    provided=pd.read_csv(args.results/"belts.csv").set_index(["spring","belt"]).sort_index()
    computed=table.set_index(["spring","belt"]).sort_index().loc[:,provided.columns]
    pd.testing.assert_frame_equal(computed,provided,check_dtype=False,rtol=0,atol=1e-9)
    report=json.loads((args.results/"results.json").read_text())
    main_data=table.loc[table.primary]
    all_high=table.loc[table.field_high]
    mode=main_data.dropna(subset=["distance_m"]).width_m.mode().min()
    rec={"cases":{
        "primary":score(main_data),
        "year_labels_with_ambiguous_site":score(table[table.non2000_year]),
        "all_high_measured":score(all_high),
        "all_high_with_no_visible_tree_as_far":score(all_high,fill=True),
        "all_high_below_500":score(all_high[all_high.distance_m.lt(500)]),
        "kemp_area_range":score(main_data[main_data.area_m2.between(60,600)]),
        "primary_modal_width":score(main_data[main_data.width_m.eq(mode)]),
        "threshold_75":score(main_data,75),"threshold_115":score(main_data,115)},
        "modal_width_m":mode,"source_reconciliation":{"all_springs":sites.Spring_Name.nunique(),
        "all_belts":len(table),"field_high_springs":all_high.spring.nunique(),"field_high_belts":len(all_high),
        "field_high_stems_by_species":all_high[TAXA].sum().to_dict()},
        "fire_labels":{str(y):score(g) for y,g in main_data.groupby("fire_year")},
        "omit_one_spring":{s:score(main_data.loc[main_data.spring!=s]) for s in main_data.spring.unique()}}
    compare(rec,report)
    print(f"Reproduced {len(table)} belts, all 9 scoring scenarios, both fire-year groups and all {main_data.spring.nunique()} spring omissions (absolute tolerance 1e-9).")


if __name__=="__main__":
    main()
