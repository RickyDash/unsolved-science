"""Check each holdout flag by reverse ontology traversal and independent GAF joins."""
import argparse
import csv
import gzip
import re
from collections import defaultdict
from pathlib import Path

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order

HERE = Path(__file__).resolve().parent


def descendants(path, targets):
    blocks = re.findall(r'^\[Term\]\n(.*?)(?=\n\n|\Z)', path.read_text(), re.MULTILINE | re.DOTALL)
    eligible = {}
    for block in blocks:
        if 'namespace: cellular_component\n' not in block + '\n' or 'is_obsolete: true' in block:
            continue
        term = re.search(r'^id: (GO:\d+)', block, re.MULTILINE)[1]
        eligible[term] = re.findall(r'^(?:is_a:|relationship: part_of) (GO:\d+)', block, re.MULTILINE)
    ids = list(eligible)
    index = {t: i for i, t in enumerate(ids)}
    edges = [(index[p], index[t]) for t, parents in eligible.items() for p in parents if p in index]
    parents, children = zip(*edges)
    graph = csr_matrix(([1] * len(edges), (parents, children)), shape=(len(ids), len(ids)))
    return {t: {ids[j] for j in breadth_first_order(graph, index[t], directed=True,
                                                     return_predecessors=False)} for t in targets}


def source_rows(path, focal):
    focal_rows, alternative = defaultdict(set), defaultdict(lambda: defaultdict(set))
    with gzip.open(path, 'rt') as src:
        for line in src:
            if line.startswith('!'):
                continue
            r = line.rstrip('\r\n').split('\t')
            if (r[8], r[6]) not in {('C', 'IDA'), ('C', 'HDA')} or 'NOT' in r[3].split('|'):
                continue
            accession = (r[0], r[1], r[12].partition('|')[0])
            refs = set(r[5].split('|'))
            context = (r[3], r[-2], r[-1])
            if focal in refs:
                focal_rows[accession, r[4]].add(context)
            else:
                for pmid in refs:
                    if re.fullmatch(r'PMID:\d+', pmid):
                        alternative[accession][r[4]].add((pmid, context))
    return focal_rows, alternative


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    for name in ['summary.tsv', 'terms.tsv']:
        assert (args.run / name).read_bytes() == (HERE / name).read_bytes(), name
    with (args.run / 'pairs.tsv').open() as f:
        all_pairs = list(csv.DictReader(f, delimiter='\t'))
    checked = 0
    for release in ['2024-01-17', '2026-05-19']:
        per_release = [r for r in all_pairs if r['release'] == release]
        children = descendants(args.cache / (release+'-go-basic.obo'), {r['term'] for r in per_release})
        for db, focal in [('sgd','PMID:14562095'), ('pombase','PMID:16823372')]:
            targets, other = source_rows(args.cache / f'{release}-{db}.gaf.gz', focal)
            rows = [r for r in per_release if r['database'] == db]
            keys = [((r['db'], r['product'], r['taxon']), r['term']) for r in rows]
            assert len(keys) == len(targets) and set(keys) == set(targets)
            for key, r in zip(keys, rows):
                product, term = key
                source = other[product]
                same = source.get(term, set())
                strict = {p for p, c in same if c in targets[key]}
                compatible = children[term].intersection(source)
                assert (r['exact_pmid'] != '-') == bool(same)
                assert (r['same_context_pmid'] != '-') == bool(strict)
                assert (r['compatible_pmid'] != '-') == bool(compatible)
                if same:
                    assert r['exact_pmid'] in {p for p, _ in same}
                if strict:
                    assert r['same_context_pmid'] in strict
                if compatible:
                    assert r['compatible_term'] in compatible
                    assert r['compatible_pmid'] in {p for p, _ in source[r['compatible_term']]}
                checked += 1
    assert checked == len(all_pairs)
    print(f'Validated {checked} product/term/release records, three flags apiece, and all reported witnesses.')


if __name__ == '__main__':
    main()
