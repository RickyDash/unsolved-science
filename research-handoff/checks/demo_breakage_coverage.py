"""Verify coverage of a later broken-stem mortality test in the DEMO archive, release 11.

Usage: python demo_breakage_coverage.py /tmp/demo-field-files
Original records: Halpern (2023), https://doi.org/10.6073/pasta/8000b8ff82cdb5fbec3596461a95379f
License: CC BY 4.0. Requires Python 3 and access to the three referenced CSVs or a populated cache.
"""
import argparse
import csv
import hashlib
import json
import sqlite3
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "https://andrewsforest.oregonstate.edu/sites/default/files/lter/fsdbdata/cache/"
TABLES = (
    ("height", "TP10815_v4.csv", "31cbd6b64bc5cbab721b20707124ecc9cda791393492b0379edb100458415986", ("DBH","TOPHT")),
    ("stem", "TP10813_v4.csv", "62cb71f7f4a5ec35729f71ed3587520135890b683bdd8b3d54358ed8f5572cb8", ("STATUS",)),
    ("death", "TP10821_v4.csv", "c6aa9081c089574ec720b669bfe3c7a25af055838a3a2e3eff85320d788ad095", ("POSITION",)),
)
KEY = ("YEAR","TREEID","TREESPP","BLOCK","TRT","PLOT")


def load(connection, folder):
    folder.mkdir(parents=True,exist_ok=True)
    for table, name, digest, fields in TABLES:
        path = folder/name
        if not path.exists():
            request = Request(BASE+name,headers={"User-Agent":"DEMO field evidence replay"})
            with urlopen(request, timeout=60) as reply:
                data = reply.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Archive content changed for {name}")
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Checksum mismatch for {name}")
        cols = KEY + fields
        connection.execute(f"CREATE TABLE {table} ({', '.join(cols)}, UNIQUE(YEAR,TREEID))")
        with path.open(newline="",encoding="utf-8-sig") as f:
            data = (tuple(r[c] for c in cols) for r in csv.DictReader(f)
                    if r["TREESPP"]=="PSME" and r["YEAR"] in {"2003","2009","2016"})
            connection.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in cols)})", data)


def counts(connection, start, finish):
    sql = """
        WITH initial AS (
            SELECT h.* FROM height h JOIN stem b USING(YEAR,TREEID,TREESPP,BLOCK,TRT,PLOT)
            WHERE h.YEAR=? AND b.STATUS IN ('1','2')
              AND CAST(h.DBH AS REAL)>0 AND CAST(h.TOPHT AS REAL)>0
        ), fates AS (
            SELECT i.TREEID,i.BLOCK,CASE
                WHEN (s.TREEID IS NOT NULL AND (s.BLOCK<>i.BLOCK OR s.TRT<>i.TRT OR s.PLOT<>i.PLOT))
                  OR (d.TREEID IS NOT NULL AND (d.BLOCK<>i.BLOCK OR d.TRT<>i.TRT OR d.PLOT<>i.PLOT))
                  OR (d.TREEID IS NOT NULL AND s.STATUS IN ('1','2')) THEN 'unknown'
                WHEN d.POSITION='2' THEN 'broken dead'
                WHEN d.POSITION='1' THEN 'standing dead'
                WHEN d.POSITION='3' THEN 'crushed dead'
                WHEN d.POSITION='4' THEN 'uprooted dead'
                WHEN s.STATUS IN ('1','2') THEN 'alive'
                ELSE 'unknown' END AS fate
            FROM initial i
            LEFT JOIN stem s ON s.TREEID=i.TREEID AND s.YEAR=?
            LEFT JOIN death d ON d.TREEID=i.TREEID AND d.YEAR=?
        )
        SELECT BLOCK,fate,count(*) FROM fates GROUP BY BLOCK,fate ORDER BY BLOCK,fate
    """
    total, cases = {}, {}
    for block,fate,n in connection.execute(sql,(str(start),str(finish),str(finish))):
        total[fate] = total.get(fate,0)+n
        if fate=="broken dead":
            cases[block]=n
    return {"roster":sum(total.values()),"fates":total,"broken_by_block":cases}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache",type=Path)
    args=parser.parse_args()
    with sqlite3.connect(":memory:") as db:
        load(db,args.cache)
        later=counts(db,2009,2016)
        earlier=counts(db,2003,2009)
    assert later["roster"]==1117 and later["fates"]["unknown"]==183 and later["broken_by_block"]=={"7":1}
    assert earlier["roster"]==1144 and earlier["fates"]["broken dead"]==7 and len(earlier["broken_by_block"])==5
    print(json.dumps({"2009–2016":later,"2003–2009":earlier},ensure_ascii=False,indent=2))
