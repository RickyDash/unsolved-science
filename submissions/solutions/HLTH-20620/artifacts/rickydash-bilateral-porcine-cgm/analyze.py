"""A timestamp-paired, same-model glucose-monitor agreement analysis."""
import argparse
from collections import Counter
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from itertools import permutations
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import fmean, median
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from openpyxl import load_workbook

SOURCE = 'https://zenodo.org/records/4995630/files/raw_data.zip?download=1'
ARCHIVE_SHA256 = 'a348a9c108896f62c06809ac2c4a4ccc9160bf0acdce532e038ca05966f684bf'


def read_archive(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError('Unexpected raw archive SHA-256')
    recordings = {}
    audit = Counter()
    with ZipFile(BytesIO(raw)) as archive:
        for name in sorted(archive.namelist()):
            animal = int(Path(name).stem.split('_')[1])
            book = load_workbook(BytesIO(archive.read(name)), read_only=True, data_only=True)
            sides = {}
            for side in ('L', 'R'):
                matches = [ws for ws in book if ws.title.strip().endswith('SC '+side)]
                if len(matches) != 1:
                    raise ValueError(f'Expected one SC {side} sheet in {name}')
                blocks = {}
                rows = iter(matches[0].values)
                header = next(rows)
                columns = [i for i,h in enumerate(header) if str(h).strip().lower() == 'raw_data glucose mg/dl']
                for i in columns:
                    assert [str(h).strip().lower() for h in header[i+1:i+4]] == [
                        'time', 'glucose_ch', 'order of glucose infusion']
                for row in rows:
                    for i in columns:
                        glucose, stamp, challenge, order = row[i:i+4]
                        if glucose is None and stamp is None:
                            continue
                        if not isinstance(glucose,(int, float)) or not isfinite(glucose) or not isinstance(order,int):
                            raise ValueError(f'Incomplete record in {name}')
                        when = int(datetime.strptime(stamp.strip().strip("'"), '%d-%b-%Y %H:%M:%S %z').timestamp())
                        key = order, ' '.join(challenge.lower().split())
                        record = blocks.setdefault(key, {})
                        if when in record:
                            audit['duplicate_timestamps'] += 1
                            assert record[when] == glucose
                        record[when] = glucose
                        audit['source_readings'] += 1
                        audit['source_readings_outside_40_500'] += int(not 40 <= glucose <= 500)
                sides[side] = blocks
            book.close()
            common = sorted(sides['L'].keys() & sides['R'].keys())
            assert len(common) == len(set(k[0] for k in common))
            audit['bilateral_blocks'] += len(common)
            audit['one_sided_blocks'] += len(sides['L'].keys() ^ sides['R'].keys())
            recordings[animal] = [(order, sides['L'][order,name], sides['R'][order,name]) for order,name in common]
    assert len(recordings) == 12
    return recordings, audit


def sample_minutes(stream, phase):
    picked = {}
    for time, value in stream.items():
        minute = (time-phase)//60
        center = minute*60 + phase + 30
        candidate = (abs(time-center), time, value)
        if minute not in picked or candidate[:2] < picked[minute][:2]:
            picked[minute] = candidate
    return picked


def pair_block(left, right, phase, gap, trim):
    left = sample_minutes(left, phase)
    right = sample_minutes(right, phase)
    pairs = []
    for minute in sorted(left.keys() & right.keys()):
        _, t, x = left[minute]
        _, u, y = right[minute]
        if abs(t-u) <= gap and (not trim or 40 <= x <= 500 and 40 <= y <= 500):
            pairs.append((x,y,abs(t-u)))
    return pairs


def cdf_cost(left, right):
    # Integral of the absolute difference of the two empirical CDFs.
    jump = Counter(left)
    jump.subtract(right)
    count, area = 0, 0.0
    last = min(jump)
    for x in sorted(jump):
        area += (x-last) * abs(count)
        count += jump[x]
        last = x
    assert count == 0
    return area/len(left)


def metrics(pairs, offset=0.0):
    left = [x+offset for x,_,_ in pairs]
    right = [y for _,y,_ in pairs]
    matched = fmean(abs(a-b) for a,b in zip(left,right))
    floor = fmean(abs(a-b) for a,b in zip(sorted(left),sorted(right)))
    mean_gap = abs(fmean(left)-fmean(right))
    assert isclose(floor,cdf_cost(left,right),rel_tol=1e-10,abs_tol=1e-9)
    assert mean_gap <= floor+1e-9 and floor <= matched+1e-9
    return matched, floor, mean_gap


def pooled(values):
    # Each component of one animal receives equal block weights.
    return [fmean(col) for col in zip(*values)]


def describe(animals):
    matched, floor, mean_gap = pooled([pooled([metrics(p) for _,p in blocks]) for blocks in animals.values()])
    recorded = [pair for blocks in animals.values() for _,pairs in blocks for pair in pairs]
    return {'animals':len(animals),'blocks':sum(map(len,animals.values())),'paired_minutes':len(recorded),
            'synchronous_mg_dL':matched,'permutation_floor_mg_dL':floor,
            'absolute_mean_difference_mg_dL':mean_gap,'floor_fraction':floor/matched,
            'median_time_separation_s':median(dt for _,_,dt in recorded),
            'max_time_separation_s':max(dt for _,_,dt in recorded),
            'pairs_outside_40_500':sum(not(40<=x<=500 and 40<=y<=500) for x,y,_ in recorded)}


def eligible(recordings, phase=0, gap=25, minimum=30, trim=False):
    out = {}
    for animal,blocks in recordings.items():
        selected = []
        for order,left,right in blocks:
            pairs = pair_block(left,right,phase,gap,trim)
            if len(pairs) >= minimum:
                selected.append((order,pairs))
        if selected:
            out[animal] = selected
    return out


def finite_tests():
    left = [Fraction(1,2), Fraction(2), Fraction(2), Fraction(6)]
    right = [Fraction(8), Fraction(1,4), Fraction(4), Fraction(1,4)]
    best = min(sum(abs(a-b) for a,b in zip(left,q)) for q in permutations(right))/len(left)
    assert best == sum(abs(a-b) for a,b in zip(sorted(left),sorted(right)))/len(left)
    assert isclose(cdf_cost(left,right),float(best))
    example = {0:10, 29:21, 31:22, 60:30}
    assert sample_minutes(example,0)[0][1] == 29
    assert pair_block({0:5}, {29:5}, 0,25,False) == []
    assert pair_block({60:3}, {59:2}, 0,25,False) == []
    assert pair_block({60:3}, {59:2}, 15,25,False) == [(3,2,1)]
    assert pair_block({31:501}, {32:90}, 0,25,True) == []


def analyze(path):
    finite_tests()
    recordings,audit = read_archive(path)
    primary = eligible(recordings)
    report = describe(primary)
    blocks = [p for series in primary.values() for _,p in series]
    report['one_direction_blocks_left_high_low'] = [sum(all(x >= y for x,y,_ in p) for p in blocks),
                                                  sum(all(x <= y for x,y,_ in p) for p in blocks)]
    deletion = [describe({a:v for a,v in primary.items() if a!=omit})['floor_fraction'] for omit in primary]
    report['leave_one_animal_out_fraction_range'] = [min(deletion),max(deletion)]
    variants = {'gap_10s':{'gap':10}, 'minimum_60_minutes':{'minimum':60}, 'both_40_to_500':{'trim':True},
                **{f'phase_{phase}s':{'phase':phase} for phase in (15,30,45)}}
    held = {a:blocks for a,blocks in primary.items() if len(blocks)>=2}
    before,after = [],[]
    for blocks in held.values():
        offset = median(y-x for x,y,_ in blocks[0][1])
        before.append(pooled([metrics(p) for _,p in blocks[1:]]))
        after.append(pooled([metrics(p,offset) for _,p in blocks[1:]]))
    held_report = {'animals':len(held),'later_blocks':sum(len(v)-1 for v in held.values()),
                   'later_minutes':sum(len(p) for v in held.values() for _,p in v[1:])}
    for label,group in (('before',before),('after',after)):
        m,f,_ = pooled(group)
        held_report[label] = {'synchronous_mg_dL':m, 'permutation_floor_mg_dL':f,'floor_fraction':f/m}
    return {'source_archive_sha256':ARCHIVE_SHA256,'audit':dict(sorted({'duplicate_timestamps':0,**audit}.items())),
            'primary':report,'sensitivities':{k:describe(eligible(recordings,**args)) for k,args in variants.items()},
            'first_block_offset_on_later_blocks':held_report}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to execute the checks.')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='Read a previously downloaded source zip')
    parser.add_argument('--output', type=Path, required=True)
    args=parser.parse_args()
    with TemporaryDirectory() as directory:
        source = args.input or Path(directory)/'source.zip'
        if args.input is None:
            subprocess.run(['curl','-fsSL','--retry','2','--max-time','60',SOURCE,'-o',str(source)],check=True)
        result=analyze(source)
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
