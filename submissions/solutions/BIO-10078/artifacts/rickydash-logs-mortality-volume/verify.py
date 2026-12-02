"""Independent PDF-coordinate and pandas replay, including the reports' English-unit tables."""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import fitz
import pandas as pd

NUMBER = re.compile(r"[-+]?(?:\d[\d,]*(?:\.\d*)?|\.\d+)")
ACRE_HA = 0.40468564224

def read_panels(page, require_yield):
    words = page.get_text("words")
    years = [w for w in words if re.fullmatch(r"(?:19|20)\d{2}", w[4]) and w[1]>645]
    seen = {"inventory":{}, "yield":{}}
    for anchor in sorted(years,key=lambda w:w[0]):
        center = (anchor[0]+anchor[2])/2
        line = [w for w in words if abs((w[0]+w[2])/2-center)<2 and NUMBER.fullmatch(w[4])]
        line.sort(key=lambda w:-(w[1]+w[3]))
        nums = [float(w[4].replace(",","")) for w in line]
        if not nums or nums[0] != int(anchor[4]):
            continue
        panel = "inventory" if len(nums)==22 else "yield"
        if panel=="yield" and not require_yield:
            continue
        if panel=="yield" and not 16<=len(nums)<=19:
            raise ValueError((page.number+1,anchor[4],len(nums),nums))
        dest = seen[panel]
        if nums[0] in dest:
            raise ValueError(("Duplicate row",page.number,anchor[4],panel))
        dest[nums[0]] = nums
    if require_yield and sorted(seen["inventory"]) != sorted(seen["yield"]):
        raise ValueError(("Census dates and yield dates differ",page.number+1,seen["inventory"].keys(),seen["yield"].keys()))
    return seen


def extract_reports(folder, specs, imperial):
    out = []
    for info in specs:
        data = (folder/info["name"]).read_bytes()
        if hashlib.sha256(data).hexdigest()!=info["sha256"]:
            raise ValueError(info["name"])
        with fitz.open(stream=data,filetype="pdf") as doc:
            for arm in range(1,10):
                pn = info["first_metric_page"] + 2*(arm-1)-int(imperial)
                parsed = read_panels(doc[pn-1], require_yield=not imperial)
                for yr, fields in parsed["inventory"].items():
                    yields = parsed["yield"].get(yr)
                    net, gross = (yields[2], yields[3]) if yields else (None, None)
                    out.append(dict(site=info["site"],arm=arm,year=int(yr),age=int(fields[1]),
                                    n_ha=fields[4]/ACRE_HA if imperial else fields[4],
                                    qmd_cm=fields[5]*2.54 if imperial else fields[5],
                                    dead_m3_ha=fields[20]*.028316846592/ACRE_HA if imperial else fields[20],
                                    net_volume=net,gross_volume=gross))
    return pd.DataFrame(out).sort_values(["site","arm","year"]).reset_index(drop=True)


def intervals(df):
    df = df.copy()
    by = df.groupby(["site","arm"])
    df["s"] = 100*df.n_ha/1470*(df.qmd_cm/25)**1.605
    df["s"] = df.groupby(["site","arm"]).s.shift()
    df["first_age"] = by.age.shift()
    df["gap"]=by.year.diff()
    df["actual"]=df.dead_m3_ha/df.gap
    df["previous"]=df.groupby(["site","arm"]).actual.shift()
    df["linear"]=df.s*.008
    df["full"]=df.linear+.004*(df.s-52.1).clip(lower=0)**2
    df["zero"]=0.
    if df.gross_volume.notna().any():
        df["from_yield"] = df.groupby(["site","arm"]).gross_volume.diff()-df.groupby(["site","arm"]).net_volume.diff()
    return df[df.gap.notna()].copy()


def independent_scores(panel, methods):
    if panel.empty:
        return None
    ans = {}
    for model in methods:
        scores=pd.DataFrame({"absolute":(panel[model]-panel.actual).abs(),"squared":(panel[model]-panel.actual)**2,
                             "bias":panel[model]-panel.actual,"mean":panel[model],"observed":panel.actual,
                             "site":panel.site,"arm":panel.arm})
        average=scores.groupby(["site","arm"]).mean().groupby("site").mean().mean()
        ans[model]={"mae":average.absolute,"rmse":math.sqrt(average.squared),"bias":average.bias,"mean":average["mean"]}
    return ans


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdfs",type=Path)
    p.add_argument("history",type=Path)
    p.add_argument("results",type=Path)
    p.add_argument("audit",type=Path)
    args=p.parse_args()
    specs=json.loads(Path(__file__).with_name("sources.json").read_text())
    metric=extract_reports(args.pdfs,specs,False)
    english=extract_reports(args.pdfs,specs,True)
    source=pd.read_csv(args.history).sort_values(["site","arm","year"]).reset_index(drop=True)
    columns=["site","arm","year","age","n_ha","qmd_cm","dead_m3_ha"]
    pd.testing.assert_frame_equal(metric[columns],source[columns],check_dtype=False,atol=1e-10,rtol=0)
    mi=intervals(metric)
    en=intervals(english)
    ma=mi.gap.between(3,5)&mi.s.gt(52.1)&mi.s.le(75)
    ea=en.gap.between(3,5)&en.s.gt(52.1)&en.s.le(75)
    saved=pd.read_csv(args.results/"forecasts.csv").sort_values(["site","arm","end"]).reset_index(drop=True)
    if list(mi[["site","arm","year"]].itertuples(index=False,name=None)) != list(saved[["site","arm","end"]].itertuples(index=False,name=None)):
        raise ValueError("Forecast keys differ")
    for col,src in {"observed":"actual","previous":"previous","linear":"linear","full":"full","sdipct":"s","years":"gap"}.items():
        pd.testing.assert_series_equal(saved[col],mi[src].reset_index(drop=True),check_names=False,check_dtype=False,atol=1e-9,rtol=1e-10)
    summaries=json.loads((args.results/"scores.json").read_text())
    at=mi[ma]
    panels={"primary":at,"exact_four_years":at[at.gap.eq(4)],"two_to_seven_years":mi[mi.gap.between(2,7)&mi.s.gt(52.1)&mi.s.le(75)],
            "young":at[at.first_age.between(16,30)],"managed":at[at.arm.ne(9)],"unthinned":at[at.arm.eq(9)],
            "all_above":mi[mi.gap.between(3,5)&mi.s.gt(52.1)],"extrapolated_above75":mi[mi.gap.between(3,5)&mi.s.gt(75)],
            "ten_to_75":mi[mi.gap.between(3,5)&mi.s.between(10,75)]}
    def check(panel, saved, models):
        got=independent_scores(panel, models)
        if got is None or saved is None:
            if got!=saved:raise ValueError("Empty panel mismatch")
            return
        if len(panel)!=saved["intervals"]:raise ValueError("N mismatch")
        for model,stats in got.items():
            for key,v in stats.items():
                if not math.isclose(v,saved["models"][model][key],rel_tol=1e-9,abs_tol=1e-9):
                    raise ValueError((model,key,v,saved["models"][model][key]))
    models=("full","linear","zero")
    for k,panel in panels.items():check(panel,summaries["panels"][k],models)
    for site in mi.site.unique():
        check(at[at.site.eq(site)],summaries["primary_by_site"][site],models)
        check(at[at.site.ne(site)],summaries["exclude_one_site"][site],models)
    check(at[at.previous.notna()],summaries["history_matched"],(*models,"previous"))
    errors=(metric[["n_ha","qmd_cm","dead_m3_ha"]]-english[["n_ha","qmd_cm","dead_m3_ha"]]).abs()
    # Independent rounding of both printed unit tables sets one half-unit allowance on each side.
    limits={"n_ha":.5+.5/ACRE_HA,"qmd_cm":.05+.05*2.54,"dead_m3_ha":.05+.5*.028316846592/ACRE_HA}
    flags=errors.gt(pd.Series(limits)+1e-7)
    exceptions=[]
    for i in flags.index[flags.any(axis=1)]:
        for col in flags.columns[flags.loc[i]]:
            exceptions.append({"site":metric.at[i,"site"],"arm":int(metric.at[i,"arm"]),"year":int(metric.at[i,"year"]),
                               "variable":col,"metric":float(metric.at[i,col]),"converted_English":float(english.at[i,col])})
    same=(ma.to_numpy()==ea.to_numpy())
    yield_diff=(mi.dead_m3_ha-mi.from_yield).abs()
    audit={"metric_censuses":len(metric),"English_censuses":len(english),"checked_forecasts":len(mi),
           "primary_membership_disagreements":int((~same).sum()),"converted_English_primary_intervals":int(ea.sum()),
           "converted_English_primary":independent_scores(en[ea],models),
           "metric_max_abs_cumulative_yield_difference_m3_ha":float(yield_diff.max()),
           "yield_differences_over_0.25_m3_ha":mi.loc[yield_diff.gt(.250001),["site","arm","year","dead_m3_ha","from_yield"]].to_dict("records"),
           "English_print_rounding_limits":limits,"English_metric_exceptions":exceptions}
    # Additional diagnostic prompted by disagreements between two printed unit tables.
    # Keep the published metric stocking predictor fixed and vary the outcome source.
    ar=at[["site","arm","gap","actual","linear","full","zero","from_yield"]].copy()
    ar["signed_yield_rate"]=ar.from_yield/ar.gap
    ar["english_rate"]=en.loc[at.index,"actual"]
    alternatives=ar[["actual","signed_yield_rate","english_rate"]]
    ar["lowest_reported"]=alternatives.min(axis=1).clip(lower=0)
    ar["highest_reported"]=alternatives.max(axis=1)
    labels=("signed_yield_rate","english_rate","lowest_reported","highest_reported")
    audit["alternative_primary_targets"]={
        label:independent_scores(ar.assign(actual=ar[label]),models) for label in labels}
    audit["target_only_gain_range_m3_ha_year"]=[
        audit["alternative_primary_targets"][label]["linear"]["mae"]-audit["alternative_primary_targets"][label]["full"]["mae"]
        for label in ("lowest_reported","highest_reported")]
    audit["primary_rows_over_yield_rounding_tolerance"]=int(yield_diff.loc[at.index].gt(.250001).sum())
    audit["primary_rows_over_unit_mortality_rounding_tolerance"]=int(flags.loc[at.index,"dead_m3_ha"].sum())
    args.audit.write_text(json.dumps(audit,indent=2,allow_nan=False)+"\n")
    print(f"Checked {len(metric)} field rows, {len(mi)} forecasts, {len(panels)} panels and all site deletions.")

if __name__=="__main__":
    main()
