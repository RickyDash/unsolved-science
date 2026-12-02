"""Compute interval-censored flowering order for same-station clonal lilac pairs."""

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from datetime import date
import gzip
from itertools import combinations
import json
from pathlib import Path
from statistics import mean

import numpy as np


PANELS = {'matched_7d': (7, True), 'matched_3d': (3, True),
          'matched_14d': (14, True), 'any_schedule_7d': (7, False)}


@dataclass
class Bracket:
    plant: int
    last_no: date
    first_yes: date
    visits: set

    @property
    def width(self):
        return (self.first_yes - self.last_no).days


def write_csv(path, header, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=header, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def plant_brackets(path):
    histories = defaultdict(lambda: defaultdict(set))
    sources = Counter()
    statuses = Counter()
    raw_dates = Counter()
    with gzip.open(path, 'rt', newline='') as f:
        for row in csv.DictReader(f):
            source = row['dataset_id']
            sources[source] += 1
            status = int(row['phenophase_status'])
            statuses[status] += 1
            if source not in ('', '-9999', '3', '10'):
                continue
            day = date.fromisoformat(row['observation_date'])
            site, plant = int(row['site_id']), int(row['individual_id'])
            if min(site, plant) <= 0:
                raise ValueError('Expected a positive station and individual ID')
            key = (site, day.year, plant)
            histories[key][day].add(status)
            raw_dates[(key, day)] += 1
    onsets = defaultdict(list)
    plants = []
    conflict_days = 0
    for (site, year, plant), days in sorted(histories.items()):
        yes = {d for d, values in days.items() if 1 in values}
        no = {d for d, values in days.items() if 0 in values}
        conflict = yes & no
        conflict_days += len(conflict)
        first = min(yes) if yes else None
        preceding = [d for d in no if first and d < first]
        last = max(preceding) if preceding else None
        if conflict:
            reason = 'conflicting_status'
        elif not first:
            reason = 'no_positive'
        elif not last:
            reason = 'no_preceding_negative'
        else:
            reason = 'bracketed'
            onsets[site, year].append(Bracket(plant, last, first, yes | no))
        plants.append({'site': site, 'year': year, 'plant': plant, 'reason': reason,
                       'last_no': last or '', 'first_yes': first or '',
                       'definite_dates': len(yes | no), 'conflict_dates': len(conflict)})
    audit = {'source_counts': dict(sources), 'status_counts': dict(sorted(statuses.items())),
             'plant_years': len(plants), 'plant_year_reasons': dict(Counter(p['reason'] for p in plants)),
             'same_plant_day_multiple_rows': sum(v > 1 for v in raw_dates.values()),
             'same_plant_day_conflicting_status': conflict_days}
    return plants, onsets, audit


def make_pairs(onsets):
    rows = []
    for (site, year), plants in sorted(onsets.items()):
        for a, b in combinations(plants, 2):
            start = min(a.last_no, b.last_no)
            end = max(a.first_yes, b.first_yes)
            matched = all(not start <= d <= end for d in a.visits ^ b.visits)
            widest = max(a.width, b.width)
            accepted = [k for k, (width, require_match) in PANELS.items()
                        if widest <= width and (matched or not require_match)]
            if not accepted:
                continue
            a_gap = (b.last_no - a.first_yes).days
            b_gap = (a.last_no - b.first_yes).days
            if a_gap > 0:
                order = 'a'
            elif b_gap > 0:
                order = 'b'
            else:
                order = 'unresolved'
            if a_gap == 0:
                inclusive_order = 'a'
            elif b_gap == 0:
                inclusive_order = 'b'
            else:
                inclusive_order = order
            rows.append({'site': site, 'year': year, 'a': a.plant, 'b': b.plant,
                         'last_no_a': a.last_no, 'yes_a': a.first_yes,
                         'last_no_b': b.last_no, 'yes_b': b.first_yes,
                         'width_a': a.width, 'width_b': b.width, 'matched': int(matched),
                         'order': order, 'including_touch': inclusive_order,
                         'min_date_gap': max(0, a_gap, b_gap),
                         'panels': '|'.join(accepted)})
    return rows


def averaged_by_site(rows, value):
    years = defaultdict(list)
    for row in rows:
        years[row['site'], row['year']].append(value(row))
    sites = defaultdict(list)
    for (site, _), values in years.items():
        sites[site].append(mean(values))
    return {site: mean(values) for site, values in sorted(sites.items())}


def balanced(rows, value):
    values = averaged_by_site(rows, value)
    return mean(values.values()) if values else None


def panel_summary(rows, name):
    selected = [row for row in rows if name in row['panels'].split('|')]
    sites = averaged_by_site(selected, lambda row: int(row['order'] != 'unresolved'))
    site_values = np.array(list(sites.values()))
    interval = None
    leave_range = None
    if len(sites) > 1:
        leave = (site_values.sum() - site_values) / (len(site_values) - 1)
        leave_range = [float(leave.min()), float(leave.max())]
    if len(sites) >= 10:
        rng = np.random.default_rng(20261202)
        samples = rng.choice(site_values, (20_000, len(sites)), replace=True)
        interval = np.quantile(samples.mean(axis=1), [0.025, 0.975]).tolist()
    lookup = {(row['site'], row['year'], row['a'], row['b']): row for row in selected}
    transitions = []
    for (site, year, a, b), target in lookup.items():
        prior = lookup.get((site, year - 1, a, b))
        if not prior:
            continue
        if prior['order'] == 'unresolved':
            result = 'unresolved_training'
        elif target['order'] == 'unresolved':
            result = 'unresolved_target'
        elif target['order'] == prior['order']:
            result = 'confirm'
        else:
            result = 'reverse'
        transitions.append({'panel': name, 'site': site, 'year': year, 'a': a, 'b': b,
                            'previous_order': prior['order'], 'target_order': target['order'],
                            'result': result})
    predicted = [t for t in transitions if t['result'] != 'unresolved_training']
    definite_targets = [t for t in predicted if t['result'] != 'unresolved_target']
    bounds = [balanced(predicted, lambda t: int(t['result'] == 'confirm')),
              balanced(predicted, lambda t: int(t['result'] != 'reverse'))]
    info = {'pair_years': len(selected), 'pairs': len({(r['site'], r['a'], r['b']) for r in selected}),
            'plants': len({r[k] for r in selected for k in ('a', 'b')}), 'sites': len(sites),
            'site_years': len({(r['site'], r['year']) for r in selected}),
            'ordered': sum(r['order'] != 'unresolved' for r in selected),
            'touching_additional': sum(r['including_touch'] != r['order'] for r in selected),
            'resolution_site_balanced': float(site_values.mean()) if len(sites) else None,
            'resolution_bootstrap_95': interval, 'resolution_leave_one_site_range': leave_range,
            'including_touch_site_balanced': balanced(selected, lambda r: int(r['including_touch'] != 'unresolved')),
            'mean_min_date_gap_site_balanced': balanced(selected, lambda r: r['min_date_gap']),
            'largest_min_date_gap': max((r['min_date_gap'] for r in selected), default=None),
            'transition_counts': dict(sorted(Counter(t['result'] for t in transitions).items())),
            'transitions': len(transitions), 'predictable': len(predicted),
            'predictable_sites': len({t['site'] for t in predicted}),
            'recurrence_site_balanced_bounds': bounds,
            'conditional_concordance_site_balanced': balanced(definite_targets, lambda t: int(t['result'] == 'confirm'))}
    site_rows = [{'panel': name, 'site': s, 'resolution': v} for s, v in sites.items()]
    return info, transitions, site_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    plants, onsets, audit = plant_brackets(args.input)
    pairs = make_pairs(onsets)
    result = {'audit': audit, 'panels': {}}
    transitions = []
    stations = []
    for panel in PANELS:
        summary, outcomes, station_rows = panel_summary(pairs, panel)
        result['panels'][panel] = summary
        transitions.extend(outcomes)
        stations.extend(station_rows)
    write_csv(args.out / 'plant-years.csv', ['site', 'year', 'plant', 'reason', 'last_no', 'first_yes', 'definite_dates', 'conflict_dates'], plants)
    write_csv(args.out / 'pairs.csv', ['site', 'year', 'a', 'b', 'last_no_a', 'yes_a', 'last_no_b', 'yes_b', 'width_a', 'width_b', 'matched', 'order', 'including_touch', 'min_date_gap', 'panels'], pairs)
    write_csv(args.out / 'recurrence.csv', ['panel', 'site', 'year', 'a', 'b', 'previous_order', 'target_order', 'result'], transitions)
    write_csv(args.out / 'stations.csv', ['panel', 'site', 'resolution'], stations)
    (args.out / 'summary.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    for name, p in result['panels'].items():
        print(name, p['ordered'], '/', p['pair_years'], 'across', p['sites'], 'sites;',
              'previously resolved', p['predictable'], p['transition_counts'])


if __name__ == '__main__':
    main()
