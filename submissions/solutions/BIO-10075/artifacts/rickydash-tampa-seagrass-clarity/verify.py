"""Independently reconstruct the geographic and field joins in SQLite and score with rational arithmetic."""
import argparse
from collections import defaultdict
import csv
from datetime import date
from fractions import Fraction as F
import json
import math
from pathlib import Path
import sqlite3
import warnings

import pandas as pd
import pyreadr
import rdata

TAXA = ("Halodule","Halophila","Ruppia","Syringodium","Thalassia")
FACTORS = {"HB":1.61,"OTB":1.49,"MTB":1.49,"LTB":1.84}


def read_csv(path):
    with path.open(encoding="utf-8",newline="") as handle:
        return list(csv.DictReader(handle))


def mean(xs):
    seq = list(xs)
    return sum(seq,F(0))/len(seq)


def almost(a, b, tol=1e-8):
    if a is None or b is None:
        assert a is None and b is None,(a,b)
    else:
        assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=tol),(a,b)


def prepare(db, sources, inputs):
    db.execute("create table cover(t text,d text,m integer,taxon text,v real)")
    def coverage():
        with (sources/"trantab.csv").open(encoding="utf-8",newline="") as f:
            for r in csv.DictReader(f):
                if r["var"] != "Abundance":
                    continue
                dt = date.fromisoformat(r["Date"])
                if not (2001<=dt.year<=2026 and 6<=dt.month<=11):
                    continue
                m = float(r["Site"])
                if m<0 or m%25:
                    continue
                v = r["aveval"]
                yield r["Transect"],dt.isoformat(),int(m),r["Savspecies"],None if v in ("","NA","NaN") else float(v)
    db.executemany("insert into cover values(?,?,?,?,?)",coverage())
    db.execute("create table plants(taxon text primary key)")
    db.executemany("insert into plants values(?)",[(x,) for x in TAXA])
    db.executescript("""
    create table marks as
    select t,d,m,case when max(case when taxon in (select taxon from plants) and v>0 then 1 else 0 end)=1
      then 'present' when max(case when taxon in (select taxon from plants) and v is null then 1 else 0 end)=1
      or count(v)=0 then 'unknown' else 'absent' end as status from cover group by t,d,m;
    create unique index mark_id on marks(t,d,m);
    create table events as
    with counts as (select t,d,cast(substr(d,1,4) as integer) y,sum(status!='unknown') n from marks group by t,d),
      ranked as (select *,row_number() over(partition by t,y order by n desc,d) seq from counts)
    select t,y,d from ranked where seq=1;
    create unique index event_id on events(t,y);
    """)
    csv_marks = [(r["transect"],r["date"],int(r["mark_m"]),r["status"]) for r in read_csv(inputs/"field-marks.csv")]
    actual_marks = [tuple(row) for row in db.execute("select t,d,m,status from marks order by t,d,m")]
    assert actual_marks == sorted(csv_marks), "Cross-release raw field observations differ from the extracted marks"

    w = pyreadr.read_r(str(sources/"epcdata.RData"))["epcdata"]
    db.execute("create table observations(segment,station,y,m,secchi,bottom)")
    w = w[w.yr.between(2001,2025)]
    db.executemany("insert into observations values(?,?,?,?,?,?)",
       ((r.bay_segment,int(r.epchc_station),int(r.yr),int(r.mo),None if pd.isna(r.sd_m) else float(r.sd_m),
         int(not pd.isna(r.sd_q) and r.sd_q==">")) for r in w.itertuples(index=False)))
    db.executescript("""
    create table months as select segment,station,y,m,count(*) n,count(secchi) valid,sum(bottom) flagged,avg(secchi) s
       from observations group by segment,station,y,m;
    create table years as select segment,station,y,count(*) months,count(distinct cast((m-1)/3 as integer)) q,avg(s) s
       from months where s is not null group by segment,station,y;
    """)
    exported = {(r["segment"],int(r["station"]),int(r["year"]),int(r["month"])):r for r in read_csv(inputs/"water-months.csv")}
    assert len(exported) == db.execute("select count(*) from months").fetchone()[0]
    for reg,st,y,m,n,k,flags,s in db.execute("select * from months"):
        ref = exported[reg,st,y,m]
        assert (n,k,flags)==tuple(int(ref[c]) for c in ("n_samples","n_valid","n_bottom_flag"))
        almost(s,float(ref["mean_secchi_m"]) if ref["mean_secchi_m"] else None)

    stations = pyreadr.read_r(str(sources/"stations.RData"))["stations"]
    targets = pyreadr.read_r(str(sources/"targets.RData"))["targets"]
    db.execute("create table thresholds(segment text,cal real,th real)")
    for r in targets.itertuples(index=False):
        if r.bay_segment in FACTORS:
            db.execute("insert into thresholds values(?,?,?)",(r.bay_segment,FACTORS[r.bay_segment],float(r.la_target)))
    db.execute("create table pairs(t text,segment text,station integer,km real)")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        points = rdata.read_rda(sources/"trnpts.RData")["trnpts"]
    origin_ids = set()
    for r in points.itertuples(index=False):
        if pd.isna(r.ID) or r.ID != "START":
            continue
        tr,reg = str(r.TRAN_ID),str(r.bay_segment)
        assert tr not in origin_ids
        origin_ids.add(tr)
        if reg not in FACTORS:
            continue
        lon,lat = map(math.radians,r.geometry)
        almost(math.degrees(lon),r.LONG_DD,2e-6)
        almost(math.degrees(lat),r.LAT_DD,2e-6)
        distances = []
        for s in stations[stations.bay_segment==reg].itertuples(index=False):
            phi,lam = map(math.radians,(s.Latitude,s.Longitude))
            dot = math.sin(phi)*math.sin(lat)+math.cos(phi)*math.cos(lat)*math.cos(lam-lon)
            angle = math.acos(min(1,max(-1,dot)))
            distances.append((6371.0088*angle,int(s.epchc_station)))
        km,station = min(distances)
        db.execute("insert into pairs values(?,?,?,?)",(tr,reg,station,km))
    return len(actual_marks),len(exported)


def select_rows(db, years, gap=50, radius=5, months=8, need_bare=False):
    sql = """
    with outs as (select e.t,e.y,e.d,max(a.m) as outm from events e join marks a on a.t=e.t and a.d=e.d
         where a.status='present' and e.y between ? and ? group by e.t,e.y,e.d),
    b as (select o.*,o.outm-? inm,p.segment,p.station,p.km,
         exists(select 1 from marks b where b.t=o.t and b.d=o.d and b.m in (o.outm+25,o.outm+50) and b.status='absent') as bare
         from outs o join pairs p on p.t=o.t),
    panel as (select b.*,fy.d nextday,cast(julianday(fy.d)-julianday(b.d) as integer) diff,
         w.months,w.q,w.s,h.cal/w.s kd,h.th,case when h.cal/w.s<h.th then 'attained' else 'failed' end state
         from b join marks i on i.t=b.t and i.d=b.d and i.m=b.inm and i.status='present'
         join years w on w.y=b.y and w.station=b.station and w.segment=b.segment
         join thresholds h on h.segment=b.segment left join events fy on fy.t=b.t and fy.y=b.y+1)
    select p.*,case o.status when 'absent' then 1 when 'present' then 0 end lo,
                case i.status when 'absent' then 1 when 'present' then 0 end li
         from panel p left join marks o on o.t=p.t and o.d=p.nextday and o.m=p.outm and p.diff between 270 and 460
         left join marks i on i.t=p.t and i.d=p.nextday and i.m=p.inm and p.diff between 270 and 460
    where p.km<=? and p.q=4 and p.months>=? and (not ? or p.bare) order by p.t,p.y
    """
    return [dict(z) for z in db.execute(sql,(*years,gap,radius,months,int(need_bare)))]


def compare_rows(rows, table):
    records = read_csv(table)
    assert len(rows) == len(records)
    for r,p in zip(rows,records,strict=True):
        assert (r["t"],r["y"],r["d"],r["segment"],r["station"],r["outm"],r["inm"],r["nextday"] or "",r["state"]) == (
            p["transect"],int(p["baseline_year"]),p["baseline_date"],p["segment"],int(p["station"]),
            int(p["outer_mark_m"]),int(p["inner_mark_m"]),p["next_survey"],p["water_class"])
        for k,c in (("lo","outer_loss"),("li","inner_loss"),("diff","revisit_days")):
            assert r[k]==(int(p[c]) if p[c] else None)
        assert r["months"]==int(p["months"]) and r["q"]==int(p["quarters"])
        assert bool(r["bare"])==(p["confirmed_bare_seaward"]=="True")
        for k,c in (("km","distance_km"),("kd","attenuation_per_m"),("s","mean_secchi_m"),("th","target_per_m")):
            almost(r[k],p[c],1e-7)


def site_groups(rows):
    allsites = defaultdict(lambda:defaultdict(list))
    for r in rows:
        allsites[r["t"]][r["state"]].append(r)
    return {k:v for k,v in allsites.items() if len(v)==2}


def site_rates(cases):
    out = {}
    for tr,groups in site_groups([r for r in cases if None not in (r["lo"],r["li"])]).items():
        out[tr]={c:(mean(r["lo"] for r in v),mean(r["li"] for r in v),len(v)) for c,v in groups.items()}
    return out


def contrast(rates, outer_only=False):
    if not rates:
        return None
    pairs = []
    for g in rates.values():
        f,a=g["failed"],g["attained"]
        pairs.append(f[0]-a[0] if outer_only else (f[0]-f[1])-(a[0]-a[1]))
    return 100*mean(pairs)


def check_summary(rows, stats):
    rates=site_rates(rows)
    complete=[r for r in rows if None not in (r["lo"],r["li"])]
    informative=[r for r in complete if r["t"] in rates]
    checks = {"eligible":len(rows),"outer_known":sum(r["lo"] is not None for r in rows),
              "inner_known":sum(r["li"] is not None for r in rows),"both_known":len(complete),
              "eligible_transects":len({r["t"] for r in rows}),"informative_transects":len(rates),
              "informative_stations":len({r["station"] for r in informative}),"informative_years":len({r["y"] for r in informative}),
              "informative_complete_pairs":len(informative)}
    for k,v in checks.items():
        assert v==stats[k],(k,v,stats[k])
    almost(contrast(rates),stats["equal_transect_contrast_pp"])
    almost(contrast(rates,True),stats["outer_only_contrast_pp"])
    for c,g in stats.get("loss_by_class",{}).items():
        z=[r for r in informative if r["state"]==c]
        assert len(z)==g["pairs"]
        almost(mean(v[c][0] for v in rates.values())*100,g["outer_loss_pct"])
        almost(mean(v[c][1] for v in rates.values())*100,g["inner_loss_pct"])
        for label,pair in (("both_retained",(0,0)),("both_lost",(1,1)),("outer_only_losses",(1,0)),("inner_only_losses",(0,1))):
            assert sum((r["lo"],r["li"])==pair for r in z)==g[label]
    groups=site_groups(rows)
    assert len(groups)==stats["missing_outcome_bounds"]["transects"]
    for maximum in (False,True):
        sd=[]
        for tr,g in groups.items():
            subtotal=F(0)
            for c,z in g.items():
                sign=1 if c=="failed" else -1
                differences=[]
                for row in z:
                    possibles=[o-i for o in ([0,1] if row["lo"] is None else [row["lo"]])
                                for i in ([0,1] if row["li"] is None else [row["li"]])]
                    differences.append((max if maximum else min)(sign*v for v in possibles))
                subtotal+=mean(differences)
            sd.append(subtotal)
        if sd: almost(100*mean(sd),stats["missing_outcome_bounds"]["bounds_pp"][int(maximum)])
    return rates


def verify_period(db, folder, years):
    s=json.loads((folder/"scores.json").read_text())
    primary=select_rows(db,years)
    compare_rows(primary,folder/"registered-pairs.csv")
    rates=check_summary(primary,s["primary"])
    details=read_csv(folder/"transect-effects.csv")
    assert {r["transect"] for r in details}==set(rates)
    for item in details:
        tr=item["transect"]
        almost(contrast({tr:rates[tr]}),item["difference_pp"])
        for state,(o,i,n) in rates[tr].items():
            almost(o,item[state+"_outer"]);almost(i,item[state+"_inner"]);assert n==int(item[state+"_n"])
    for tag,kwargs in (("station_within_3km",{"radius":3}),("all_12_water_months",{"months":12}),
                       ("landward_100m",{"gap":100}),("bare_mark_beyond_outer",{"need_bare":True})):
        check_summary(select_rows(db,years,**kwargs),s[tag])
    for tag,k in (("omit_water_station","station"),("omit_baseline_year","y")):
        assert set(s[tag])=={str(r[k]) for r in primary}
        for val,report in s[tag].items():
            reduced=site_rates([r for r in primary if r[k]!=int(val)])
            assert len(reduced)==report["transects"]
            almost(contrast(reduced),report["contrast_pp"])
    print(f"{years[0]}–{years[1]}: verified {len(primary)} registered pairs, "
          f"{len(rates)} complete-case contrasts and all prespecified sensitivity and omission results.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources",type=Path)
    parser.add_argument("--input",type=Path,default=Path("input"))
    parser.add_argument("--modern",type=Path,default=Path("results"))
    parser.add_argument("--earlier",type=Path,default=Path("results-earlier"))
    args=parser.parse_args()
    with sqlite3.connect(":memory:") as db:
        db.row_factory=sqlite3.Row
        n,w=prepare(db,args.sources,args.input)
        print(f"Verified {n} field marks from the independently distributed CSV and {w} water station-month records.")
        verify_period(db,args.modern,(2016,2025))
        verify_period(db,args.earlier,(2001,2014))
