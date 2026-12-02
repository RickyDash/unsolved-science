"""Check every emitted assignment against SciPy and a separate matrix calculation."""
import argparse
import csv
import itertools
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.stats import fisher_exact, hypergeom

HERE = Path(__file__).resolve().parent


def rows(path):
    with path.open() as source:
        return list(csv.DictReader(source, delimiter='\t'))


@lru_cache(maxsize=None)
def fisher(a, b, c, d):
    return fisher_exact([[a, b], [c, d]], alternative='two-sided').pvalue


@lru_cache(maxsize=None)
def cell_difference_p(n, positive, group_size, observed):
    distribution = hypergeom(n, positive, group_size)
    lo, hi = distribution.support()
    x = np.arange(lo, hi + 1)
    distance = abs(n * x - group_size * positive)
    return distribution.pmf(x[distance >= abs(n * observed - group_size * positive)]).sum()


def permutation_tails(differences):
    # A tolerance covers roundoff when the two groups are swapped or all rates coincide.
    return (differences[None, :] >= differences[:, None] - 1e-13).mean(axis=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    for name in ['donors.tsv', 'joins.tsv', 'summary.tsv']:
        if (HERE / name).read_bytes() != (args.run / name).read_bytes():
            raise ValueError(f'Regenerated {name} differs from the submitted file')
    donors = rows(args.run / 'donors.tsv')
    assignments = rows(args.run / 'assignments.tsv')
    checked = 0
    for result in rows(args.run / 'summary.tsv'):
        study, subset, gene = (result[k] for k in ('study', 'subset', 'gene'))
        data = [r for r in donors if r['study'] == study and (subset == 'all' or r['non_diabetic'] == '1')]
        total = np.array([int(r['beta_cells']) for r in data])
        pos = np.array([int(r[gene]) for r in data])
        ids = [r['unit'] for r in data]
        groups = list(itertools.combinations(ids, len(ids) // 2))
        member = np.array([[i in group for i in ids] for group in groups])
        a, n, c, m = member @ pos, member @ total, (~member) @ pos, (~member) @ total
        cell_p = [fisher(int(x), int(y-x), int(z), int(w-z)) for x, y, z, w in zip(a, n, c, m)]
        cell_diff_p = [cell_difference_p(int(total.sum()), int(pos.sum()), int(y), int(x))
                       for x, y in zip(a, n)]
        pooled_p = permutation_tails(np.abs(a / n - c / m))
        rates = pos / total
        equal_p = permutation_tails(np.abs((member @ rates) / member.sum(axis=1) -
                                           ((~member) @ rates) / (~member).sum(axis=1)))
        observed = {r['group_a']: r for r in assignments if
                    (r['study'], r['subset'], r['gene']) == (study, subset, gene)}
        assert len(observed) == len(groups) == int(result['assignments'])
        for method, values in [('cell_fisher', cell_p), ('donor_pooled', pooled_p), ('donor_equal', equal_p),
                               ('cell_pooled_sensitivity', cell_diff_p)]:
            saved = [Fraction(observed[','.join(group)][method]) for group in groups]
            np.testing.assert_allclose(np.array(saved, dtype=float), values, rtol=1e-11, atol=1e-15)
            assert sum(p <= Fraction(1, 20) for p in saved) == int(result[method])
            checked += len(groups)
    assert checked == 4 * len(assignments)
    print(f'All {len(assignments)} gene/subset/assignment rows agree across {checked} P values.')


if __name__ == '__main__':
    main()
