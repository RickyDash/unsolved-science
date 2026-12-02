"""Hold out the source publication of direct-assay yeast GO localization labels."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import subprocess
import tempfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
RELEASES = ('2024-01-17', '2026-05-19')
SCREENS = {'sgd': 'PMID:14562095', 'pombase': 'PMID:16823372'}


def get_inputs(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for item in json.loads((HERE / 'repro.json').read_text())['datasets']:
        dest = cache / item['name']
        def verify(path):
            with path.open('rb') as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() != item['sha256']:
                    raise ValueError(f'Input failed SHA-256: {item["name"]}')
        if dest.exists():
            verify(dest)
            continue
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as handle:
            path = Path(handle.name)
        try:
            subprocess.run(['curl', '-fsSL', '--retry', '2', '-o', str(path), item['url']], check=True)
            verify(path)
            os.replace(path, dest)
        finally:
            path.unlink(missing_ok=True)


def ontology(path):
    parents, names = {}, {}
    for stanza in path.read_text().split('\n\n'):
        lines = stanza.splitlines()
        if not lines or lines[0] != '[Term]' or 'namespace: cellular_component' not in lines:
            continue
        if 'is_obsolete: true' in lines:
            continue
        term = next(v[4:] for v in lines if v.startswith('id: '))
        names[term] = next(v[6:] for v in lines if v.startswith('name: '))
        parents[term] = {v.split()[1] for v in lines if v.startswith('is_a: ')}
        parents[term].update(v.split()[2] for v in lines if v.startswith('relationship: part_of '))

    @lru_cache(maxsize=None)
    def ancestors(term):
        result = {term}
        for parent in parents[term] & names.keys():
            result.update(ancestors(parent))
        return result
    return names, ancestors


def annotations(path, focal):
    targets, other = defaultdict(set), defaultdict(lambda: defaultdict(set))
    totals = Counter()
    with gzip.open(path, 'rt') as f:
        for row in csv.reader((l for l in f if not l.startswith('!')), delimiter='\t'):
            if len(row) != 17:
                raise ValueError('Unexpected GAF column count')
            if row[8] != 'C' or 'NOT' in row[3].split('|'):
                continue
            refs = set(row[5].split('|'))
            if focal in refs:
                totals['all_focal_positive_cc_rows'] += 1
            if row[6] not in {'IDA', 'HDA'}:
                continue
            product = (row[0], row[1], row[12].split('|')[0])
            key = product, row[4]
            context = row[3], row[15], row[16]
            if focal in refs:
                targets[key].add(context)
                totals['focal_direct_rows'] += 1
                if any(r.startswith('PMID:') and r != focal for r in refs):
                    totals['focal_rows_with_other_pmid'] += 1
            else:
                pmids = {r for r in refs if r.startswith('PMID:') and r[5:].isdigit()}
                if pmids:
                    other[key][context].update(pmids)
    return targets, other, totals


def study(path, focal, names, ancestors):
    targets, other, totals = annotations(path, focal)
    wanted = defaultdict(set)
    for product, term in targets:
        wanted[product].add(term)
    compatible = {}
    for (product, term), by_context in sorted(other.items()):
        if product not in wanted:
            continue
        refs = set.union(*by_context.values())
        for ancestor in ancestors(term) & wanted[product]:
            compatible.setdefault((product, ancestor), (term, min(refs)))
    pairs = []
    for (product, term), contexts in sorted(targets.items()):
        key = (product, term)
        exact_sources = other.get(key, {})
        exact = set().union(*exact_sources.values())
        strict = set().union(*(exact_sources[c] for c in contexts if c in exact_sources))
        refterm, refpmid = compatible.get(key, ('-', '-'))
        if exact:
            refterm, refpmid = term, min(exact)
        pairs.append(dict(db=product[0], product=product[1], taxon=product[2], term=term,
                          term_name=names[term], exact_pmid=min(exact, default='-'),
                          same_context_pmid=min(strict, default='-'), compatible_term=refterm,
                          compatible_pmid=refpmid))
    counts = dict(all_focal_positive_cc_rows=totals['all_focal_positive_cc_rows'],
                  focal_direct_rows=totals['focal_direct_rows'],
                  focal_rows_with_other_pmid=totals['focal_rows_with_other_pmid'],
                  products=len(wanted), terms=len({r['term'] for r in pairs}))
    return counts, pairs


def metrics(pairs):
    exact = sum(r['exact_pmid'] != '-' for r in pairs)
    context = sum(r['same_context_pmid'] != '-' for r in pairs)
    compatible = sum(r['compatible_pmid'] != '-' for r in pairs)
    assert context <= exact <= compatible <= len(pairs)
    return dict(target_pairs=len(pairs), exact_retained=exact, exact_without_support=len(pairs)-exact,
                same_context_retained=context, ontology_compatible_retained=compatible)


def tsv(path, data):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]), delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path('cache'))
    parser.add_argument('--out', type=Path, default=Path('run'))
    args = parser.parse_args()
    get_inputs(args.data_dir)
    args.out.mkdir(parents=True, exist_ok=True)
    summary, terms, pairs = [], [], []
    for release in RELEASES:
        names, ancestors = ontology(args.data_dir / (release + '-go-basic.obo'))
        for db, focal in SCREENS.items():
            prefix = dict(release=release, database=db, focal=focal)
            counts, data = study(args.data_dir / f'{release}-{db}.gaf.gz', focal, names, ancestors)
            summary.append({**prefix, **counts, **metrics(data)})
            per_term = defaultdict(list)
            for row in data:
                pairs.append({**prefix, **row})
                per_term[row['term']].append(row)
            for term, rows in sorted(per_term.items()):
                terms.append({**prefix, 'term':term, 'term_name':names[term], **metrics(rows)})
    tsv(args.out / 'summary.tsv', summary)
    tsv(args.out / 'terms.tsv', terms)
    tsv(args.out / 'pairs.tsv', pairs)


if __name__ == '__main__':
    main()
