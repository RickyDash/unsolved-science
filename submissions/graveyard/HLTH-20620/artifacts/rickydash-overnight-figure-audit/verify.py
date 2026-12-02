"""Independent PDF stream decoding, row selection and arithmetic checks."""

import argparse
import hashlib
import itertools
import json
import math
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pymupdf
from scipy.optimize import linear_sum_assignment

import analyze


STREAM_HASHES = {
    9: '9940dbaff82d7a255d7f58ce696b767e18e45ae1a9533539b2e38da50f0a126b',
    11: '317522fbcb21302319b67fc534e674206751bec7e55dff87419667d9989b284c',
}


def independent_reading(image, panel):
    # Recover the horizontal calibration with exact rational least squares.
    xt = [F(x) for x in panel['x_ticks']]
    t = list(range(0,50*len(xt),50))
    avg_t, avg_x = F(sum(t),len(t)), sum(xt)/len(xt)
    slope = sum((s-avg_t)*(x-avg_x) for s,x in zip(t,xt))/sum((s-avg_t)**2 for s in t)
    offset = avg_x - slope*avg_t
    y0,y1 = panel['y_ticks']
    for x in xt:
        assert min(image[684,math.floor(x):math.ceil(x)+1].mean(axis=1)) < 205
    for y in (y0,y1):
        assert image[y,134].mean() < 205

    R,G,B = np.moveaxis(image.astype(np.int32),-1,0)
    masks = [(R-G >= 45) & (R-B >= 40), (B-R >= 28) & (B-G >= 20)]
    def components_at(x):
        bands = []
        for side,mask in enumerate(masks):
            points = np.where(mask[y0-12:y1,x])[0].tolist()
            parts = [[v+y0-12 for _,v in group] for _,group in
                     itertools.groupby(enumerate(points),lambda pair:pair[1]-pair[0])]
            if len(parts) != 2 or min(parts[1]) - max(parts[0]) <= 6:
                return []
            bands.extend((min(p),max(p),side) for p in parts)
        bands.sort()
        if any(a[2] != b[2] and b[0] - a[1] <= 3 for a,b in zip(bands,bands[1:])):
            return []
        return bands

    result = []
    for minute in range(5,1+int((panel['x_end']-offset)/slope),5):
        x = round(offset+minute*slope)
        if not (x+2 < panel['inset'][0] or x-2 > panel['inset'][1]):
            continue
        bands = [components_at(xx) for xx in range(x-2,x+3)]
        colors = [tuple(side for _,_,side in b) for b in bands]
        if not colors[0] or len(set(colors)) != 1:
            continue
        row = dict(elapsed_minutes=minute, red=[], blue=[])
        for i,which in enumerate(colors[0]):
            high_y = min(b[i][0] for b in bands)-2
            low_y = max(b[i][1] for b in bands)+2
            def convert(y):
                return 140 - F(100*(y-y0),y1-y0)
            row[('red','blue')[which]].append([math.floor(100*convert(low_y))/100,
                                               math.ceil(100*convert(high_y))/100])
        result.append(row)
    return result


def assignment(a, b):
    costs = abs(np.asarray(a)[:,None] - np.asarray(b))
    i,j = linear_sum_assignment(costs)
    mean = costs[i,j].mean()
    for threshold in np.unique(costs):
        penalty = (costs > threshold).astype(int)
        i,j = linear_sum_assignment(penalty)
        if not penalty[i,j].any():
            return mean,threshold
    raise AssertionError('No matching')


def check_dual(rows, certificate):
    intervals = [(tuple(round(x*200) for x in r),tuple(round(x*200) for x in b))
                 for row in rows for r,b in zip(row['red'],row['blue'])]
    mid_r = [sum(r)//2 for r,b in intervals]
    mid_b = [sum(b)//2 for r,b in intervals]
    knots = sorted(set(mid_r + mid_b + [x for r,b in intervals for x in (*r,*b)]))
    f = {knots[0]:0}
    for i,j in zip(knots,knots[1:]):
        balance = sum(v <= i for v in mid_b) - sum(v <= i for v in mid_r)
        slope = int(np.sign(balance)) if balance else certificate['tie_slope']
        f[j] = f[i] + slope*(j-i)
        assert abs(f[j]-f[i]) <= j-i
    q = round(certificate['lower']*10000)
    for v, key in [(q,'integer_margin'),(q+1,'next_margin')]:
        total = sum(min(10000*(f[x]-f[y])-v*abs(x-y)
                        for x in knots if r[0] <= x <= r[1]
                        for y in knots if b[0] <= y <= b[1]) for r,b in intervals)
        assert total == certificate[key]
    assert certificate['integer_margin'] >= 0


def check_panel(rows, primary):
    r = [[sum(a)/2 for a in row['red']] for row in rows]
    b = [[sum(a)/2 for a in row['blue']] for row in rows]
    paired = np.mean([assignment(a,c)[0] for a,c in zip(r,b)])
    unpaired,bottleneck = assignment(np.ravel(r),np.ravel(b))
    report = primary['results']
    for key,value in [('contemporaneous_mean_mg_dL',paired),('reassigned_mean_mg_dL',unpaired),
                      ('reassigned_maximum_mg_dL',bottleneck),('fraction',unpaired/paired)]:
        assert abs(report[key]['midpoint']-value) <= 0.000051
    check_dual(rows,report['dual_fraction_certificate'])
    # Fill one unmeasured slot per retained slot with the opposite side's pair.
    # Identical values fill any remaining slots. This preserves all retained
    # readings and makes the two side multisets exactly identical.
    remaining = primary['counts']['on_axis'] - 2*len(rows)
    assert remaining >= 0 and paired > 0
    a = np.r_[np.ravel(r),np.ravel(b),np.full(2*remaining,90)]
    c = np.r_[np.ravel(b),np.ravel(r),np.full(2*remaining,90)]
    assert sorted(a) == sorted(c)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf',type=Path)
    parser.add_argument('--results',type=Path,default=Path(__file__).with_name('results.json'))
    args = parser.parse_args()
    data = analyze.source(args.pdf)
    saved = json.loads(args.results.read_text())
    with pymupdf.open(stream=data,filetype='pdf') as doc:
        for name,panel in analyze.PANELS.items():
            idx = panel['object_id']
            data = doc.xref_stream(idx)
            assert hashlib.sha256(data).hexdigest() == STREAM_HASHES[idx]
            rows = independent_reading(np.frombuffer(data,np.uint8).reshape(818,1087,3),panel)
            primary = saved['panels'][name]['variants']['primary']
            assert rows == primary['readings_mg_dL']
            check_panel(rows, primary)
            print(f'{name}: verified {len(rows)} four-trace epochs, assignment costs, integer dual bound, and zero-cost completion')
