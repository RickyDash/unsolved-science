"""Independently reconstruct the paired field records and summaries in SQLite."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import sqlite3

import numpy as np


def load_source(db, snapshot, manifest, raw_dir):
    content = gzip.decompress(snapshot.read_bytes())
    assert hashlib.sha256(content).hexdigest() == manifest['csv_sha256']
    rows = list(csv.DictReader(io.StringIO(content.decode())))
    if raw_dir:
        snapshots = {int(r['observation_id']): r for r in rows}
        raw_ids = set()
        for source in manifest['requests']:
            data = gzip.decompress((raw_dir / f"{source['year']}.json.gz").read_bytes())
            assert hashlib.sha256(data).hexdigest() == source['raw_sha256']
            annual = json.loads(data)
            assert len(annual) == source['observations']
            for r in annual:
                assert (r['species_id'], r['phenophase_id']) == (35, 205)
                key = r['observation_id']
                assert key not in raw_ids
                raw_ids.add(key)
                assert all(snapshots[key][col] == ('' if r[col] is None else str(r[col]))
                           for col in manifest['columns'])
        assert raw_ids == snapshots.keys()
    db.execute('CREATE TABLE raw (observation INTEGER PRIMARY KEY, station INTEGER, '
               'plant INTEGER, day TEXT, status INTEGER, source TEXT)')
    db.executemany('INSERT INTO raw VALUES (:observation_id,:site_id,:individual_id,'
                   ':observation_date,:phenophase_status,:dataset_id)', rows)
    assert db.execute('SELECT COUNT(*) FROM raw').fetchone()[0] == manifest['rows']


BUILD = """
CREATE TABLE days AS
 SELECT station site, CAST(substr(day,1,4) AS INTEGER) year, plant, day,
        max(status=0) neg, max(status=1) pos, count(*) n
 FROM raw WHERE source IN ('','-9999','3','10') GROUP BY station,year,plant,day;
CREATE INDEX daily ON days(site, year, plant, day);
CREATE TABLE brackets AS
 WITH firsts AS (
   SELECT site,year,plant,min(day) FILTER (WHERE pos=1) first_yes,
          sum(pos AND neg) conflict_dates, sum(pos OR neg) definite_dates
   FROM days GROUP BY site,year,plant
 ), lr AS (
   SELECT f.*, (SELECT max(d.day) FROM days d WHERE d.site=f.site AND d.year=f.year
                AND d.plant=f.plant AND d.neg AND d.day<f.first_yes) last_no
   FROM firsts f
 ) SELECT *, CASE WHEN conflict_dates>0 THEN 'conflicting_status'
                   WHEN first_yes IS NULL THEN 'no_positive'
                   WHEN last_no IS NULL THEN 'no_preceding_negative' ELSE 'bracketed' END reason
   FROM lr;
CREATE TABLE pair_candidates AS
 SELECT l.site,l.year,l.plant a,r.plant b, l.last_no last_no_a,l.first_yes yes_a,
        r.last_no last_no_b,r.first_yes yes_b,
        CAST(julianday(l.first_yes)-julianday(l.last_no) AS INTEGER) width_a,
        CAST(julianday(r.first_yes)-julianday(r.last_no) AS INTEGER) width_b,
        NOT EXISTS (SELECT day FROM days d WHERE d.site=l.site AND d.year=l.year
            AND d.plant IN (l.plant,r.plant) AND (pos OR neg) AND
            day BETWEEN min(l.last_no,r.last_no) AND max(l.first_yes,r.first_yes)
            GROUP BY day HAVING count(*)<>2) matched,
        CASE WHEN l.first_yes<r.last_no THEN 'a' WHEN r.first_yes<l.last_no THEN 'b'
             ELSE 'unresolved' END ord,
        CASE WHEN l.first_yes<=r.last_no THEN 'a' WHEN r.first_yes<=l.last_no THEN 'b'
             ELSE 'unresolved' END inc,
        CAST(max(0,julianday(r.last_no)-julianday(l.first_yes),
                   julianday(l.last_no)-julianday(r.first_yes)) AS INTEGER) gap
 FROM brackets l JOIN brackets r ON l.site=r.site AND l.year=r.year AND l.plant<r.plant
 WHERE l.reason='bracketed' AND r.reason='bracketed';
CREATE TABLE panels (panel TEXT PRIMARY KEY, width INTEGER, needs_match INTEGER);
INSERT INTO panels VALUES ('matched_7d',7,1),('matched_3d',3,1),('matched_14d',14,1),('any_schedule_7d',7,0);
CREATE TABLE eligible AS SELECT p.panel,c.* FROM pair_candidates c JOIN panels p
 ON max(width_a,width_b)<=p.width AND (matched OR NOT p.needs_match);
CREATE TABLE comparisons AS
 SELECT t.panel,t.site,t.year,t.a,t.b,p.ord previous_order,t.ord target_order,
        CASE WHEN p.ord='unresolved' THEN 'unresolved_training'
             WHEN t.ord='unresolved' THEN 'unresolved_target'
             WHEN p.ord=t.ord THEN 'confirm' ELSE 'reverse' END result
 FROM eligible t JOIN eligible p ON t.panel=p.panel AND t.site=p.site AND t.a=p.a
                                 AND t.b=p.b AND t.year=p.year+1;
"""


def exported(out, name):
    with (out / name).open(newline='') as f:
        return list(csv.DictReader(f))


def assert_records(db, table, columns, saved):
    # Alias or arrange SQL columns to match one row of the published table.
    query = f'SELECT {",".join(columns)} FROM {table}'
    reference = Counter(tuple('' if v is None else str(v) for v in row)
                        for row in db.execute(query))
    assert reference == Counter(saved), f'{table}: row multiset differs'


def site_means(db, table, metric, restriction, name):
    query = (f'SELECT site,avg(y) FROM (SELECT site,year,avg({metric}) y FROM {table} '
             f'WHERE panel=? AND {restriction} GROUP BY site,year) GROUP BY site ORDER BY site')
    return dict(db.execute(query, (name,)))


def average(values):
    return float(np.mean(list(values))) if values else None


def near(actual, expected):
    if actual is None or expected is None:
        assert actual is expected
    else:
        assert np.allclose(actual, expected, rtol=0, atol=1e-12), (actual, expected)


def verify(db, out):
    db.executescript(BUILD)
    plants = exported(out, 'plant-years.csv')
    cols = ['site','year','plant','reason','last_no','first_yes','definite_dates','conflict_dates']
    assert_records(db, 'brackets', cols, (tuple(r[c] for c in cols) for r in plants))
    pairs = exported(out, 'pairs.csv')
    cols = ['site','year','a','b','last_no_a','yes_a','last_no_b','yes_b','width_a','width_b','matched']
    assert_records(db, 'eligible', ['panel', *cols, 'ord','inc','gap'],
                   ((panel, *(r[c] for c in cols), r['order'], r['including_touch'], r['min_date_gap'])
                    for r in pairs for panel in r['panels'].split('|')))
    trans = exported(out, 'recurrence.csv')
    cols = ['panel','site','year','a','b','previous_order','target_order','result']
    assert_records(db, 'comparisons', cols, (tuple(r[c] for c in cols) for r in trans))

    results = json.loads((out / 'summary.json').read_text())
    audit = results['audit']
    assert audit['source_counts'] == dict(db.execute('SELECT source,count(*) FROM raw GROUP BY source'))
    assert audit['status_counts'] == {str(k): v for k, v in db.execute('SELECT status,count(*) FROM raw GROUP BY status')}
    assert audit['plant_years'] == len(plants)
    assert audit['plant_year_reasons'] == dict(db.execute('SELECT reason,count(*) FROM brackets GROUP BY reason'))
    assert (audit['same_plant_day_multiple_rows'], audit['same_plant_day_conflicting_status']) == db.execute(
        'SELECT sum(n>1),sum(pos AND neg) FROM days').fetchone()
    station_table = defaultdict(dict)
    for row in exported(out, 'stations.csv'):
        group = station_table[row['panel']]
        assert int(row['site']) not in group
        group[int(row['site'])] = float(row['resolution'])

    for name, summary in results['panels'].items():
        params = (name,)
        group = [r for r in pairs if name in r['panels'].split('|')]
        counts = (len(group), len({(r['site'],r['a'],r['b']) for r in group}),
                  len({r[k] for r in group for k in ('a','b')}), len({r['site'] for r in group}),
                  len({(r['site'],r['year']) for r in group}), sum(r['order']!='unresolved' for r in group),
                  sum(r['order']!=r['including_touch'] for r in group))
        assert counts == tuple(summary[k] for k in ('pair_years','pairs','plants','sites','site_years','ordered','touching_additional'))
        sites = site_means(db,'eligible',"ord<>'unresolved'",'1',name)
        assert sites.keys() == station_table[name].keys()
        for site, value in sites.items():
            near(value,station_table[name][site])
        near(average(sites.values()),summary['resolution_site_balanced'])
        near(average(site_means(db,'eligible',"inc<>'unresolved'",'1',name).values()),summary['including_touch_site_balanced'])
        near(average(site_means(db,'eligible','gap','1',name).values()),summary['mean_min_date_gap_site_balanced'])
        assert db.execute('SELECT max(gap) FROM eligible WHERE panel=?',params).fetchone()[0] == summary['largest_min_date_gap']
        if len(sites)>1:
            arr=np.asarray(list(sites.values()))
            leave=[np.delete(arr,i).mean() for i in range(len(arr))]
            near([min(leave),max(leave)],summary['resolution_leave_one_site_range'])
        if len(sites)>=10:
            indices=np.random.default_rng(20261202).integers(len(arr),size=(20_000,len(arr)))
            near(np.percentile(arr[indices].mean(axis=1),[2.5,97.5]), summary['resolution_bootstrap_95'])
        totals=dict(db.execute('SELECT result,count(*) FROM comparisons WHERE panel=? GROUP BY result',params))
        assert totals == summary['transition_counts'] and sum(totals.values()) == summary['transitions']
        count, nsites=db.execute("SELECT count(*),count(DISTINCT site) FROM comparisons WHERE panel=? AND result<>'unresolved_training'",params).fetchone()
        assert (count, nsites) == (summary['predictable'],summary['predictable_sites'])
        for metric, ref in zip(("result='confirm'", "result<>'reverse'"),summary['recurrence_site_balanced_bounds']):
            near(average(site_means(db,'comparisons',metric,"result<>'unresolved_training'",name).values()),ref)
        near(average(site_means(db,'comparisons',"result='confirm'","result IN ('confirm','reverse')",name).values()),summary['conditional_concordance_site_balanced'])
    print(f'PASS: independent SQL reconstructed {len(plants)} plant-years, {len(pairs)} unique pair-years, '
          f'{len(trans)} panel-specific consecutive-year pairs, all site means, bounds and intervals.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('results', type=Path)
    parser.add_argument('--raw-dir', type=Path)
    args = parser.parse_args()
    with sqlite3.connect(':memory:') as con:
        load_source(con, args.snapshot, json.loads(args.manifest.read_text()), args.raw_dir)
        verify(con, args.results)
