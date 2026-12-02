"""Rebuild the beta-cell differential-detection negative control from four archives."""
import argparse
import csv
import gzip
import hashlib
import io
import itertools
import json
import math
import os
import subprocess
import tempfile
import zipfile
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
# HGNC symbols, matched to the deposited GSE86469 Ensembl identifiers.
GENES = {
    'MAFA': 'ENSG00000182759', 'INS': 'ENSG00000254647',
    'IAPP': 'ENSG00000121351', 'PDX1': 'ENSG00000139515',
    'NKX6-1': 'ENSG00000163623', 'UCN3': 'ENSG00000178473',
}
GEO_META = 'GSE86469_series_matrix.txt.gz'
GEO_COUNTS = 'GSE86469_GEO.islet.single.cell.processed.data.RSEM.raw.expected.counts.csv.gz'
EBI_META = 'E-MTAB-5061.sdrf.txt'
EBI_COUNTS = 'E-MTAB-5061.processed.1.zip'
THRESHOLD = Fraction(1, 20)


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def fetch_inputs(cache):
    cache.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((HERE / 'repro.json').read_text())
    for item in manifest['datasets']:
        path = cache / item['name']
        if path.exists():
            if digest(path) != item['sha256']:
                raise ValueError(f'Cached input failed SHA-256: {path}')
            continue
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as handle:
            partial = Path(handle.name)
        try:
            subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location',
                            '--retry', '2', '--output', str(partial), item['url']], check=True)
            if digest(partial) != item['sha256']:
                raise ValueError(f'Archive changed: {item["url"]}')
            os.replace(partial, path)
        finally:
            partial.unlink(missing_ok=True)


def geo_metadata(path):
    fields = {}
    needed = {'cell type', 'islet unos id', 'disease'}
    with gzip.open(path, 'rt') as source:
        for row in csv.reader(source, delimiter='\t'):
            if not row:
                continue
            if row[0] == '!Sample_title':
                fields['cell_id'] = row[1:]
            elif row[0] == '!Sample_characteristics_ch1':
                key = row[1].split(': ', 1)[0].lower()
                if key in needed:
                    prefix = key + ': '
                    if key in fields or not all(s.lower().startswith(prefix) for s in row[1:]):
                        raise ValueError(f'Ambiguous GEO characteristic {key}')
                    fields[key] = [s[len(prefix):] for s in row[1:]]
    return list(zip(fields['cell_id'], fields['islet unos id'], fields['cell type'],
                    fields['disease'], strict=True))


def ebi_metadata(path):
    with path.open() as source:
        return [(r['Source Name'], r['Characteristics [individual]'],
                 r['Characteristics [inferred cell type]'], r['Characteristics [disease]'])
                for r in csv.DictReader(source, delimiter='\t')]


def count_genes(meta, samples, rows, identifiers, beta_label, healthy, diabetic):
    ids = [cell for cell, *_ in meta]
    if (len(ids) != len(set(ids)) or len(samples) != len(set(samples)) or
            set(ids) != set(samples)):
        raise ValueError('A study requires unique cell IDs and an exact matrix/metadata join')
    beta = {cell: (donor, condition) for cell, donor, label, condition in meta if label == beta_label}
    donors = sorted({donor for donor, _ in beta.values()})
    if '' in donors or set(c for _, c in beta.values()) != {healthy, diabetic}:
        raise ValueError('Unexpected donor or condition in retained beta cells')
    flags = defaultdict(set)
    for donor, condition in beta.values():
        flags[donor].add(condition)
    if any(len(conditions) != 1 for conditions in flags.values()):
        raise ValueError('Inconsistent disease annotation within a donor')
    donor_n = Counter(donor for donor, _ in beta.values())
    indices = [(i, beta[s][0]) for i, s in enumerate(samples) if s in beta]
    detected = {}
    for key, counts in rows:
        if key not in identifiers:
            continue
        gene = identifiers[key]
        if gene in detected or len(counts) != len(samples):
            raise ValueError(f'Ambiguous count row for {gene}')
        positives = Counter()
        for i, donor in indices:
            value = float(counts[i])
            if not math.isfinite(value) or value < 0:
                raise ValueError(f'Invalid count in {gene}')
            positives[donor] += int(value > 0)
        detected[gene] = positives
    if set(detected) != set(GENES):
        raise ValueError(f'Panel mismatch: {set(GENES) ^ set(detected)}')
    records = []
    for i, d in enumerate(donors, start=1):
        records.append({'unit': f'D{i:02}', 'non_diabetic': int(healthy in flags[d]),
                        'beta_cells': donor_n[d], **{g: detected[g][d] for g in GENES}})
    return records, dict(matrix_cells=len(samples), metadata_cells=len(meta), matched=len(ids),
                         excluded_other_labels=len(samples) - len(beta), beta_cells=len(beta),
                         donors=len(donors))


def study_counts(cache):
    with gzip.open(cache / GEO_COUNTS, 'rt') as source:
        rows = csv.reader(source)
        samples = next(rows)[1:]
        yield 'GSE86469', count_genes(geo_metadata(cache / GEO_META), samples,
            ((row[0], row[1:]) for row in rows), {v: k for k, v in GENES.items()},
            'Beta', 'Non-Diabetic', 'Type 2 Diabetic')
    with zipfile.ZipFile(cache / EBI_COUNTS) as archive:
        with archive.open('pancreas_refseq_rpkms_counts_3514sc.txt') as member:
            source = io.TextIOWrapper(member, encoding='utf-8')
            header = source.readline().rstrip('\r\n').split('\t')
            if header[0] != '#samples':
                raise ValueError('Unexpected ArrayExpress header')
            samples = header[1:]
            def panel_rows():
                for line in source:
                    symbol, _, rest = line.partition('\t')
                    if symbol in GENES:
                        values = rest.rstrip('\r\n').split('\t')
                        # After the RefSeq ID, the N RPKMs precede N integer counts.
                        if len(values) != 1 + 2 * len(samples):
                            raise ValueError(f'Unexpected E-MTAB-5061 count layout for {symbol}')
                        counts = [int(v) for v in values[1 + len(samples):]]
                        yield symbol, counts
            yield 'E-MTAB-5061', count_genes(ebi_metadata(cache / EBI_META), samples,
                panel_rows(), {g: g for g in GENES}, 'beta cell', 'normal', 'type II diabetes mellitus')


@lru_cache(maxsize=None)
def cell_nulls(n, successes, group_size, observed):
    # At fixed margins all hypergeometric masses share C(n, group_size).
    def weight(x):
        return math.comb(successes, x) * math.comb(n - successes, group_size - x)
    observed_mass = weight(observed)
    lo, hi = max(0, group_size - (n - successes)), min(successes, group_size)
    fisher_tail = difference_tail = 0
    distance = abs(n * observed - group_size * successes)
    for x in range(lo, hi + 1):
        mass = weight(x)
        if mass <= observed_mass:
            fisher_tail += mass
        # With the margins fixed, this numerator is proportional to the
        # absolute difference in the two groups' pooled detection fractions.
        if abs(n * x - group_size * successes) >= distance:
            difference_tail += mass
    total_mass = math.comb(n, group_size)
    return Fraction(fisher_tail, total_mass), Fraction(difference_tail, total_mass)


def randomization_pvalues(values):
    frequency = Counter(values)
    tail = 0
    pvalue = {}
    for value in sorted(frequency, reverse=True):
        tail += frequency[value]
        pvalue[value] = Fraction(tail, len(values))
    return [pvalue[value] for value in values]


def score(records, gene):
    d = len(records)
    k = d // 2
    n = sum(r['beta_cells'] for r in records)
    positive = sum(r[gene] for r in records)
    rates = [Fraction(r[gene], r['beta_cells']) for r in records]
    sum_rates = sum(rates)
    groups, fisher, cell_diff, pooled, equal = [], [], [], [], []
    for group in itertools.combinations(range(d), k):
        groups.append(','.join(records[i]['unit'] for i in group))
        cells_a = sum(records[i]['beta_cells'] for i in group)
        positives_a = sum(records[i][gene] for i in group)
        rates_a = sum(rates[i] for i in group)
        pooled.append(abs(Fraction(positives_a, cells_a) - Fraction(positive - positives_a, n - cells_a)))
        equal.append(abs(rates_a / k - (sum_rates - rates_a) / (d - k)))
        p_fisher, p_diff = cell_nulls(n, positive, cells_a, positives_a)
        fisher.append(p_fisher)
        cell_diff.append(p_diff)
    return groups, fisher, randomization_pvalues(pooled), randomization_pvalues(equal), cell_diff


def write_tsv(path, records):
    with path.open('w', newline='') as dest:
        writer = csv.DictWriter(dest, fieldnames=list(records[0]), delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path('cache'))
    parser.add_argument('--out', type=Path, default=Path('run'))
    args = parser.parse_args()
    fetch_inputs(args.data_dir)
    args.out.mkdir(parents=True, exist_ok=True)
    donors, joins, summary, assignments = [], [], [], []
    for study, (records, audit) in study_counts(args.data_dir):
        donors.extend({'study': study, **r} for r in records)
        joins.append({'study': study, **audit})
        for subset, included in [('all', records), ('non_diabetic', [r for r in records if r['non_diabetic']])]:
            for gene in GENES:
                groups, fisher, pooled, equal, cell_diff = score(included, gene)
                tests = {'cell_fisher': fisher, 'donor_pooled': pooled, 'donor_equal': equal,
                         'cell_pooled_sensitivity': cell_diff}
                rejects = {key: sum(p <= THRESHOLD for p in values) for key, values in tests.items()}
                n = len(groups)
                if max(rejects['donor_pooled'], rejects['donor_equal']) * 20 > n:
                    raise ValueError('Donor test exceeded its exact size')
                key = {'study': study, 'subset': subset, 'gene': gene}
                summary.append({**key, 'donors': len(included), 'cells': sum(r['beta_cells'] for r in included),
                                'positive': sum(r[gene] for r in included), 'assignments': n, **rejects})
                for i, group in enumerate(groups):
                    assignments.append({**key, 'group_a': group,
                                        **{name: str(values[i]) for name, values in tests.items()}})
    for name, output in [('donors', donors), ('joins', joins), ('summary', summary), ('assignments', assignments)]:
        write_tsv(args.out / (name + '.tsv'), output)


if __name__ == '__main__':
    main()
