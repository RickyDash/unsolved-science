"""Read four resolved strokes from two published human CGM figures."""

import argparse
import hashlib
import io
import json
import math
import urllib.request
from pathlib import Path

import numpy as np
from pypdf import PdfReader


URL = 'https://europepmc.org/articles/PMC3879750?pdf=render'
PDF_SHA = '76bdae4c0a9d7e05674e292c38bc0afdd5b794090251c5634143e7c3419aa5d9'

# Tick centers are in pixels of the source 1087 by 818 rasters. The x values
# correspond to successive 50-minute ticks, including zero. The two y values
# correspond to 140 and 40 mg/dL. Insets are excluded at every height.
PANELS = {
    'figure_2': dict(object_id=9, x_ticks=[129,238.5,348.5,458.5,568,678,788,898,1007.5],
                     y_ticks=(48,505), inset=(480,665), x_end=1040, subject=2, night=1),
    'figure_3': dict(object_id=11, x_ticks=[127,222,317.5,412.5,508,603,698,793.5,888.5,984],
                     y_ticks=(46,504), inset=(190,372), x_end=1041, subject=3, night=2),
}


def source(path):
    if path is None:
        request = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != PDF_SHA:
        raise ValueError('Source PDF digest differs from the recorded primary source')
    return data


def rasters(data):
    images = PdfReader(io.BytesIO(data)).pages[2].images
    result = {}
    for image in images:
        key = image.indirect_reference.idnum
        if key in (9,11):
            raster = np.asarray(image.image.convert('RGB'), dtype=np.int16)
            assert raster.shape == (818,1087,3)
            result[key] = raster
    assert set(result) == {9,11}
    return result


def runs(mask):
    edges = np.diff(np.r_[False, mask, False].astype(np.int8))
    return list(zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1))


def strokes(red, blue, x, first_y, last_y):
    components = []
    for color, mask in [('red',red),('blue',blue)]:
        parts = runs(mask[first_y:last_y+1,x])
        if len(parts) != 2 or parts[1][0] - parts[0][1] - 1 < 6:
            return None
        components.extend((int(a+first_y),int(b+first_y),color) for a,b in parts)
    components.sort()
    for left,right in zip(components,components[1:]):
        if left[2] != right[2] and right[0] - left[1] - 1 < 3:
            return None
    return components


def read_panel(raster, panel, *, radius=2, padding=2, thresholds=(45,40,28,20)):
    r,g,b = np.moveaxis(raster, -1, 0)
    red = (r-g >= thresholds[0]) & (r-b >= thresholds[1])
    blue = (b-r >= thresholds[2]) & (b-g >= thresholds[3])
    ticks = panel['x_ticks']
    sx, ox = np.polyfit(np.arange(len(ticks))*50, ticks, 1)
    assert max(abs(ox + sx*i*50 - x) for i,x in enumerate(ticks)) < 0.6
    y_hi, y_lo = panel['y_ticks']
    def glucose(y):
        return 140 - (y-y_hi)*100/(y_lo-y_hi)

    rows = []
    counts = dict(on_axis=0, inset=0, eligible_for_reading=0, ambiguous=0, kept=0)
    final = int((panel['x_end']-ox)/sx)
    for minute in range(5,final+1,5):
        counts['on_axis'] += 1
        x = round(ox + sx*minute)
        if x+radius >= panel['inset'][0] and x-radius <= panel['inset'][1]:
            counts['inset'] += 1
            continue
        counts['eligible_for_reading'] += 1
        columns = [strokes(red,blue,i,y_hi-12,y_lo-1) for i in range(x-radius,x+radius+1)]
        if any(c is None for c in columns):
            counts['ambiguous'] += 1
            continue
        order = [stroke[2] for stroke in columns[0]]
        if any([s[2] for s in col] != order for col in columns[1:]):
            counts['ambiguous'] += 1
            continue
        row = dict(elapsed_minutes=minute, red=[], blue=[])
        for i,color in enumerate(order):
            first = min(col[i][0] for col in columns) - padding
            last = max(col[i][1] for col in columns) + padding
            # Round outwards to hundredths to preserve enclosures in the CSV/JSON.
            row[color].append([math.floor(glucose(last)*100)/100,
                               math.ceil(glucose(first)*100)/100])
        rows.append(row)
        counts['kept'] += 1
    return rows, counts


def rank_gaps(a,b):
    # Sorting the lower and upper endpoints gives bounds on every rank.
    a, b = np.asarray(a), np.asarray(b)
    al, ah = np.sort(a,axis=0).T
    bl, bh = np.sort(b,axis=0).T
    mid = abs(np.sort(a.mean(axis=1)) - np.sort(b.mean(axis=1)))
    low = np.maximum.reduce([al-bh, bl-ah, np.zeros(len(a))])
    high = np.maximum(ah-bl,bh-al)
    return np.stack([low,mid,high],axis=1)


def dual_fraction(rows):
    """Uniform W/D lower bound in units of 1/10000 using 1-Lipschitz witnesses."""
    # Work in 1/200 mg/dL. Every reported endpoint and midpoint is integral.
    pairs = [(tuple(round(200*x) for x in r), tuple(round(200*x) for x in b))
             for row in rows for r,b in zip(row['red'],row['blue'])]
    mids = [(sum(r)//2,sum(b)//2) for r,b in pairs]
    knots = sorted({v for pair in mids for v in pair} | {v for pair in pairs for side in pair for v in side})
    proofs = []
    for tie in [-1,0,1]:
        potential = {knots[0]:0}
        for x,y in zip(knots,knots[1:]):
            balance = sum((r >= y) - (b >= y) for r,b in mids)
            slope = (1 if balance > 0 else -1) if balance else tie
            potential[y] = potential[x] + slope*(y-x)
        domains = [([x for x in knots if r[0] <= x <= r[1]],
                    [x for x in knots if b[0] <= x <= b[1]]) for r,b in pairs]
        def margin(q):
            # The negative absolute value is the minimum of two affine costs.
            # For either sign, minimizing over the independent r and b boxes
            # separates; the extrema lie at knots or interval endpoints.
            total = 0
            for red,blue in domains:
                total += min(min(10000*potential[x] - sign*q*x for x in red)
                             - max(10000*potential[y] - sign*q*y for y in blue)
                             for sign in (-1,1))
            return total
        if margin(0) < 0:
            continue
        low,high = 0,10001
        while high-low > 1:
            middle = (low+high)//2
            if margin(middle) >= 0:
                low = middle
            else:
                high = middle
        proofs.append(dict(lower=low/10000, tie_slope=tie,
                           integer_margin=margin(low), next_margin=margin(low+1)))
    return max(proofs,key=lambda proof:proof['lower']) if proofs else None


def summarize(rows):
    if not rows:
        return None
    contemporary = np.vstack([rank_gaps(row['red'],row['blue']) for row in rows]).mean(axis=0)
    full = rank_gaps([s for row in rows for s in row['red']], [s for row in rows for s in row['blue']])
    optimal = full.mean(axis=0)
    fraction = [optimal[0]/contemporary[2], optimal[1]/contemporary[1],
                min(1,optimal[2]/contemporary[0]) if contemporary[0] else 1]
    def report(a):
        # Display bounds outwards; use the unrounded values for the fractions.
        return dict(lower=math.floor(a[0]*10000)/10000, midpoint=round(float(a[1]),4),
                    upper=math.ceil(a[2]*10000)/10000)
    return dict(contemporaneous_mean_mg_dL=report(contemporary),
                reassigned_mean_mg_dL=report(optimal), fraction=report(fraction),
                dual_fraction_certificate=dual_fraction(rows),
                reassigned_maximum_mg_dL=report(full.max(axis=0)))


def analyze(data):
    images = rasters(data)
    output = {'source_sha256': PDF_SHA, 'panels': {}}
    variants = {'primary': {}, 'five_pixel_padding': {'padding':5},
                'seven_columns': {'radius':3}, 'lower_color_thresholds': {'thresholds':(32,30,20,15)},
                'higher_color_thresholds': {'thresholds':(60,55,38,28)}}
    for name,panel in PANELS.items():
        records = {}
        for variant,options in variants.items():
            rows,counts = read_panel(images[panel['object_id']],panel,**options)
            records[variant] = dict(counts=counts, results=summarize(rows))
            if variant == 'primary':
                records[variant]['readings_mg_dL'] = rows
        output['panels'][name] = dict(subject=panel['subject'], night=panel['night'], variants=records)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf', type=Path, help='Local copy of the primary-source PDF')
    args = parser.parse_args()
    print(json.dumps(analyze(source(args.pdf)), indent=2, allow_nan=False))
