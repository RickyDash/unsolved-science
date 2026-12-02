"""Rebuild primary results from raw XLSX XML and a SQLite ranking join."""
import argparse
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ARCHIVE_HASH = 'a348a9c108896f62c06809ac2c4a4ccc9160bf0acdce532e038ca05966f684bf'
URL = 'https://zenodo.org/records/4995630/files/raw_data.zip?download=1'


def records(data):
    with ZipFile(BytesIO(data)) as archive:
        for filename in archive.namelist():
            animal = int(re.search(r'Pig_(\d+)\.xlsx$', filename)[1])
            with ZipFile(BytesIO(archive.read(filename))) as book:
                shared = [''.join(n.text or '' for n in s.iterfind('.//{*}t'))
                          for s in ET.fromstring(book.read('xl/sharedStrings.xml'))]
                targets = {r.get('Id'): r.get('Target') for r in
                           ET.fromstring(book.read('xl/_rels/workbook.xml.rels'))}
                sheets = ET.fromstring(book.read('xl/workbook.xml')).findall('.//{*}sheet')
                for sheet in sheets:
                    match = re.search(r'SC ([LR])$',sheet.get('name').strip())
                    if not match:
                        continue
                    rel = next(x for k,x in sheet.attrib.items() if k.endswith('}id'))
                    target = targets[rel]
                    xmlname = target.lstrip('/') if target.startswith('/') else 'xl/'+target
                    rows = ET.fromstring(book.read(xmlname)).findall('.//{*}row')
                    for row in rows[1:]:
                        # In each SC sheet, the 'time' column follows the sensor value,
                        # and challenge order is two columns after the recorded time.
                        cells = {}
                        for cell in row.findall('{*}c'):
                            v=cell.findtext('{*}v')
                            if v is None:
                                continue
                            letters = re.match('[A-Z]+',cell.get('r'))[0]
                            index = 0
                            for letter in letters:
                                index = 26*index+ord(letter)-64
                            cells[index] = shared[int(v)] if cell.get('t')=='s' else float(v)
                        for col, date in cells.items():
                            if not isinstance(date,str) or not re.search(r'\d\d:\d\d:\d\d [+-]\d{4}',date):
                                continue
                            t = round(datetime.strptime(date.strip().strip("'"),'%d-%b-%Y %H:%M:%S %z').timestamp())
                            yield animal, int(cells[col+2]), match[1], t, cells[col-1]


def check(archive, reference):
    raw=archive.read_bytes()
    assert sha256(raw).hexdigest()==ARCHIVE_HASH
    con=sqlite3.connect(':memory:')
    con.execute('create table sample(a integer,b integer,s text,t integer,x real, primary key(a,b,s,t))')
    con.executemany('insert into sample values(?,?,?,?,?)', records(raw))
    con.executescript("""
        CREATE VIEW ranked AS
        SELECT *, t/60 AS minute, ROW_NUMBER() OVER(
            PARTITION BY a,b,s,t/60 ORDER BY ABS(t%60-30),t) AS choice FROM sample;
        CREATE TEMP TABLE pair AS SELECT l.a,l.b,l.minute,l.x AS x,r.x AS y
            FROM ranked l JOIN ranked r ON l.a=r.a AND l.b=r.b AND l.minute=r.minute
            WHERE l.s='L' AND r.s='R' AND l.choice=1 AND r.choice=1 AND ABS(l.t-r.t)<=25;
        CREATE TEMP VIEW block AS SELECT a,b,COUNT(*) AS n,AVG(ABS(x-y)) AS matched,
            ABS(AVG(x-y)) AS mean_gap,MIN(x-y) AS min_diff, MAX(x-y) AS max_diff
            FROM pair GROUP BY a,b HAVING COUNT(*)>=30;
        CREATE TEMP VIEW xrank AS SELECT a,b,x,
            ROW_NUMBER() OVER(PARTITION BY a,b ORDER BY x,minute) AS pos FROM pair;
        CREATE TEMP VIEW yrank AS SELECT a,b,y,
            ROW_NUMBER() OVER(PARTITION BY a,b ORDER BY y,minute) AS pos FROM pair;
        CREATE TEMP VIEW optimal AS SELECT a,b,AVG(ABS(x-y)) AS floor
            FROM xrank JOIN yrank USING(a,b,pos) GROUP BY a,b;
        CREATE TEMP VIEW animal AS SELECT a,COUNT(*) AS blocks,SUM(n) AS minutes,
            AVG(matched) AS matched,AVG(floor) AS floor,AVG(mean_gap) AS mean_gap
            FROM block JOIN optimal USING(a,b) GROUP BY a;
    """)
    fields=['animals','blocks','paired_minutes','synchronous_mg_dL','permutation_floor_mg_dL',
            'absolute_mean_difference_mg_dL','floor_fraction']
    row=con.execute('SELECT COUNT(*),SUM(blocks),SUM(minutes),AVG(matched),AVG(floor),AVG(mean_gap),'
                    'AVG(floor)/AVG(matched) FROM animal').fetchone()
    for k,v in zip(fields,row):
        assert math.isclose(v,reference['primary'][k],rel_tol=1e-10,abs_tol=1e-9), (k,v,reference['primary'][k])
    directional=con.execute('SELECT SUM(min_diff>=0),SUM(max_diff<=0) FROM block').fetchone()
    assert list(directional)==reference['primary']['one_direction_blocks_left_high_low']
    assert con.execute('SELECT COUNT(*) FROM sample').fetchone()[0]==reference['audit']['source_readings']
    con.close()
    print('Raw XML and SQL reproduce the 7 primary endpoints, directional checks and source row count.')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run without -O to execute the checks.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path)
    parser.add_argument('--results',type=Path,default=Path('results.json'))
    args=parser.parse_args()
    with TemporaryDirectory() as tmp:
        archive=args.input or Path(tmp)/'raw.zip'
        if args.input is None:
            subprocess.run(['curl','-fsSL','--retry','2','--max-time','60',URL,'-o',str(archive)],check=True)
        check(archive,json.loads(args.results.read_text()))
