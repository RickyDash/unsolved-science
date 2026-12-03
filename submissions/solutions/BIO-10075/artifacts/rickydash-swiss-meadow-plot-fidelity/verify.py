"""Read the workbook XML, reconstruct spatial histories in SQL, and check every published fate."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import json
from math import isclose, lcm
from pathlib import Path
import re
import sqlite3
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
H, P, C = "Hay Transfer Harrow", "Hay Transfer Plough", "Control"
FATES = ("origin_only", "neighbor_only", "both", "neither")


def column_number(ref):
    n = 0
    for letter in re.match(r"[A-Z]+", ref)[0]:
        n = 26 * n + ord(letter) - ord("A") + 1
    return n - 1


def insert_source(db, path):
    db.execute("""CREATE TABLE visits(site,meadow,arm,yr INTEGER,q INTEGER,x INTEGER,y INTEGER,
                                       taxon,genus,cover REAL)""")
    with ZipFile(path) as book:
        shared = ["".join(t.text or "" for t in si.iter(NS+"t"))
                  for si in ET.fromstring(book.read("xl/sharedStrings.xml")).findall(NS+"si")]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
    header = None
    for row in sheet.iter(NS+"row"):
        values = {}
        for cell in row.findall(NS+"c"):
            value = cell.findtext(NS+"v")
            if value is None:
                continue
            if cell.get("t") == "s":
                value = shared[int(value)]
            values[column_number(cell.get("r"))] = value
        if header is None:
            header = values
            taxa = {k:name for k,name in header.items() if k >= 8}
            assert len(set(taxa.values())) == len(taxa)
            continue
        meadow, q, site, arm, x, y, year = (values[k] for k in range(7))
        if arm not in (H, P, C):
            continue
        assert set(header) == set(values)
        db.executemany("INSERT INTO visits VALUES (?,?,?,?,?,?,?,?,?,?)",
                       ((site,meadow,arm,int(year),int(q),int(x),int(y),taxon,taxon.split()[0],float(values[k]))
                        for k,taxon in taxa.items()))
    db.execute("CREATE UNIQUE INDEX cells_key ON visits(meadow,yr,taxon,q)")
    db.execute("""CREATE TABLE genera AS SELECT site,meadow,arm,yr,q,x,y,genus AS taxon,
                  MAX(cover) AS cover FROM visits GROUP BY meadow,yr,q,genus""")
    db.execute("CREATE UNIQUE INDEX genus_key ON genera(meadow,yr,taxon,q)")
    return len(taxa)


def history(db, table, year, minimum, by_label, shared_taxa):
    own = "c.q=a.q" if by_label else "c.x=a.x AND c.y=a.y"
    other = "d.q=b.q" if by_label else "d.x=b.x AND d.y=b.y"
    sql = f"""
    WITH hits AS (
      SELECT a.site,a.meadow,a.arm,a.taxon,a.x,a.y,a.cover,c.cover>0 AS same,d.cover>0 AS other
      FROM {table} a JOIN {table} b ON b.meadow=a.meadow AND b.yr=2018 AND b.taxon=a.taxon AND b.q!=a.q
      JOIN {table} c ON c.meadow=a.meadow AND c.yr=? AND c.taxon=a.taxon AND {own}
      JOIN {table} d ON d.meadow=a.meadow AND d.yr=? AND d.taxon=a.taxon AND {other}
      WHERE a.yr=2018 AND a.cover>0 AND a.cover>=? AND b.cover=0
    )
    SELECT site,meadow,arm,taxon,x,y,cover,same,other FROM hits
    """
    if shared_taxa:
        sql += """ WHERE arm != 'Control' AND (site,taxon) IN
              (SELECT site,taxon FROM hits WHERE arm != 'Control'
               GROUP BY site,taxon HAVING COUNT(DISTINCT arm)=2)"""
    return list(db.execute(sql, (year, year, minimum)))


def permutation_tail(pairs):
    unit = lcm(*(v.denominator for v in pairs))
    nums = [int(v * unit) for v in pairs]
    threshold = abs(sum(nums))
    if threshold == 0:
        return 2**len(nums), 2**len(nums)

    def partial(part):
        choices = [0]
        for v in part:
            choices = [old-v for old in choices] + [old+v for old in choices]
        return choices

    mid = len(nums) // 2
    left, right = partial(nums[:mid]), sorted(partial(nums[mid:]))
    extremes = sum(bisect_right(right, -threshold-x) + len(right)-bisect_left(right,threshold-x)
                   for x in left)
    return extremes, len(left)*len(right)


def read_rows(file):
    with file.open(newline="") as handle:
        return list(csv.DictReader(handle))


def close(known, value):
    assert isclose(float(known),float(value),rel_tol=0,abs_tol=1e-11), (known,value)


def verify(workbook, out):
    db = sqlite3.connect(":memory:")
    nlabels = insert_source(db, workbook)
    scores = json.loads((out/"scores.json").read_text())
    plots = list(db.execute("SELECT DISTINCT site,meadow,arm FROM visits"))
    sites = sorted({s for s, _, _ in plots})
    ids = {(s,a):m for s,m,a in plots}
    assert (nlabels,len(ids),len(sites)) == (scores["source_taxon_labels"],scores["meadows"],scores["selected_sites"])
    flipped = db.execute("""WITH p AS (SELECT DISTINCT meadow,q,yr,x,y FROM visits)
        SELECT DISTINCT b.meadow,f.yr FROM p b JOIN p f ON b.meadow=f.meadow AND b.q=f.q
        WHERE b.yr=2018 AND (b.x!=f.x OR b.y!=f.y) ORDER BY b.meadow,f.yr""").fetchall()
    assert [{"meadow":m,"year":int(y)} for m,y in flipped] == scores["plot_label_reversals"]
    source_fates=read_rows(out/"taxon_fates.csv")
    fate_lookup={(r["panel"],r["site"],r["arm"],r["taxon"]):r for r in source_fates}
    source_meadows=read_rows(out/"meadows.csv")
    meadow_lookup={(r["panel"],r["site"],r["arm"]):r for r in source_meadows}
    source_pairs=read_rows(out/"site_differences.csv")
    pair_lookup={(r["panel"],r["site"]):r for r in source_pairs}
    seen_fates=set()
    seen_meadows=set()
    seen_pairs=set()
    summary_counts = []
    variants = {
        "four_year":("visits",2023,0,False,False),
        "two_year":("visits",2021,0,False,False),
        "baseline_at_least_one_percent":("visits",2023,1,False,False),
        "genus":("genera",2023,0,False,False),
        "numeric_plot_labels":("visits",2023,0,True,False),
        "shared_baseline_taxa":("visits",2023,0,False,True),
    }
    assert set(variants)==set(scores["panels"])
    for panel, spec in variants.items():
        aggregate=defaultdict(Counter)
        for site,meadow,arm,taxon,x,y,baseline,same,other in history(db,*spec):
            key=panel,site,arm,taxon
            assert key not in seen_fates
            seen_fates.add(key)
            f=fate_lookup[key]
            fate={(0,0):"neither",(1,0):"origin_only",(0,1):"neighbor_only",(1,1):"both"}[same,other]
            assert (meadow,x,y,baseline,same,other,fate)==(
                f["meadow"],int(f["origin_x"]),int(f["origin_y"]),float(f["baseline_cover"]),
                int(f["origin_present"]),int(f["neighbor_present"]),f["fate"])
            aggregate[site,arm][fate]+=1
        group=scores["panels"][panel]
        valid=[]
        omitted=[]
        arm_scores=defaultdict(list)
        arm_totals=defaultdict(Counter)
        arms=(H,P) if spec[-1] else (H,P,C)
        for site in sites:
            values={}
            for arm in arms:
                key=panel,site,arm
                seen_meadows.add(key)
                row=meadow_lookup[key]
                counts=aggregate[site,arm]
                n=sum(counts.values())
                assert row["meadow"]==ids[site,arm] and int(row["baseline_taxa"])==n
                assert all(int(row[k])==counts[k] for k in FATES)
                if n:
                    values[arm]=Fraction(100*(counts["origin_only"]-counts["neighbor_only"]),n)
                    close(row["own_minus_neighbor_pp"],values[arm])
                else:
                    assert row["own_minus_neighbor_pp"]==""
            if H not in values or P not in values:
                omitted.append(site)
                continue
            delta=values[H]-values[P]
            valid.append(delta)
            seen_pairs.add((panel,site))
            close(pair_lookup[panel,site]["harrow_minus_plough_pp"],delta)
            for arm in values:
                arm_scores[arm].append(values[arm])
                arm_totals[arm].update(aggregate[site,arm])
        assert len(valid)==group["sites"] and omitted==group["sites_omitted"]
        for arm in arms:
            close(group["equal_site_arm_score_pp"][arm],sum(arm_scores[arm])/len(arm_scores[arm]))
            assert all(group["taxon_fates"][arm][k]==arm_totals[arm][k] for k in FATES)
        total=sum(valid)
        n=len(valid)
        close(group["harrow_minus_plough_pp"],total/n)
        close(group["leave_one_min_pp"],(total-max(valid))/(n-1))
        close(group["leave_one_max_pp"],(total-min(valid))/(n-1))
        assert [sum(v>0 for v in valid),sum(v<0 for v in valid),sum(v==0 for v in valid)]==[
            group["positive_sites"],group["negative_sites"],group["tied_sites"]]
        tail,perms=permutation_tail(valid)
        assert (tail,perms)==(group["exact_extreme_assignments"],group["assignments"])
        close(group["two_sided_p"],Fraction(tail,perms))
        summary_counts.append(perms)
    assert len(source_fates)==len(fate_lookup)==len(seen_fates)
    assert len(source_meadows)==len(meadow_lookup)==len(seen_meadows)
    assert len(source_pairs)==len(pair_lookup)==len(seen_pairs)
    db.close()
    return {"individual_taxon_fate_rows_checked":len(seen_fates),"meadow_panel_rows_checked":len(seen_meadows),
            "site_contrasts_checked":len(seen_pairs),"analysis_panels_checked":len(variants),
            "within_site_assignments_checked_across_panels":sum(summary_counts),
            "coordinate_reversal_censuses_checked":len(flipped)}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook",type=Path)
    parser.add_argument("results",type=Path)
    args=parser.parse_args()
    report=verify(args.workbook,args.results)
    output=json.dumps(report,indent=2)+"\n"
    (args.results/"independent.json").write_text(output)
    print(output,end="")
