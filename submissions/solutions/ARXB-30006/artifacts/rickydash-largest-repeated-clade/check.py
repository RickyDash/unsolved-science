"""Certify the ordered collision rate and test repeated clade calculations exactly."""

import json
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import product
from math import comb

GRID = 10**18
CUTOFF = 7500
LOW = Fraction(27467, 100000)
HIGH = Fraction(27470, 100000)


def ceiling(a, b):
    return -(-a // b)


def rational_grid(rate, size, upper):
    # x_m = S_m/(2 m^2 r^m) satisfies 2 H_{m-1}^2 x_m = sum_i x_i x_{m-i}.
    # Store integer multiples of 1/GRID and round the harmonic denominator oppositely.
    initial_numerator = rate.denominator * GRID
    initial_denominator = 2 * rate.numerator
    initial = ceiling(initial_numerator, initial_denominator) if upper else initial_numerator // initial_denominator
    x = [0, initial]
    harmonic = [0]
    for m in range(1, size + 1):
        harmonic.append(harmonic[-1] + (GRID // m if upper else ceiling(GRID, m)))
    for m in range(2, size + 1):
        convolution = 2 * sum(x[i] * x[m-i] for i in range(1, (m+1)//2))
        if m % 2 == 0:
            convolution += x[m//2] ** 2
        numerator = GRID * convolution
        denominator = 2 * harmonic[m-1] ** 2
        x.append(ceiling(numerator, denominator) if upper else numerator // denominator)
    return x, harmonic


def ordered_certificate():
    n = CUTOFF
    up, hlo = rational_grid(HIGH, n, True)
    low, hhi = rational_grid(LOW, n, False)
    for m in range(1, 14):
        collision = sum(p*p for p in tree_law(m, False).values()) if m <= 9 else ordered_collision(m)
        assert Fraction(low[m], GRID) <= collision / (2*m*m*LOW**m)
        assert collision / (2*m*m*HIGH**m) <= Fraction(up[m], GRID)
    cap = Fraction(max(i * up[i] for i in range(1,n+1)), GRID)
    h = Fraction(hlo[n], GRID)
    budget_margin = h*h - Fraction(sum(up), GRID)
    cap_margin = 2*h - cap
    assert cap_margin > 0 and budget_margin > 0
    # Same positive convolution barriers as the pinned unordered certificate.
    # The ordered recurrence has an exact nonnegative central term.
    deficits = [max(0, 2*hhi[i-1] + 2*GRID - i*low[i]) for i in range(1,n)]
    cost = sum(ceiling(e, i) + ceiling(e, n-i) for i,e in enumerate(deficits, 1))
    slack = Fraction(2*hlo[n-1] - 5*GRID - cost, GRID) - 2*Fraction(2*hhi[n-1]+2*GRID, n*GRID)
    assert slack > 0
    return {'cutoff': n, 'grid': GRID, 'ordered_lower_rate': str(LOW), 'ordered_upper_rate': str(HIGH),
            'upper_cap_margin': str(cap_margin), 'upper_budget_margin': str(budget_margin),
            'lower_induction_margin': str(slack)}


@cache
def harmonic(n):
    return sum((Fraction(1,j) for j in range(1,n+1)), Fraction())


def root_split(n, i):
    return n / (2 * harmonic(n-1) * i * (n-i))


@cache
def ordered_collision(n):
    if n == 1:
        return Fraction(1)
    return sum(root_split(n,i)**2 * ordered_collision(i) * ordered_collision(n-i) for i in range(1,n))


@cache
def tree_law(n, unordered):
    if n == 1:
        return {(): Fraction(1)}
    law = Counter()
    for i in range(1,n):
        for left, p in tree_law(i, unordered).items():
            for right, q in tree_law(n-i, unordered).items():
                roots = (left, right)
                shape = tuple(sorted(roots)) if unordered else roots
                law[shape] += root_split(n,i)*p*q
    assert sum(law.values()) == 1
    return law


@cache
def size(t):
    return 1 if not t else size(t[0])+size(t[1])


def clades(t):
    yield t
    for child in t:
        yield from clades(child)


def tree_checks():
    cases = 0
    max_distributions = {}
    for unordered, cutoff in ((False,9),(True,13)):
        for n in range(2,cutoff+1):
            actual_pairs = Counter()
            potential_pairs = Counter()
            largest = Counter()
            for tree, probability in tree_law(n, unordered).items():
                multiplicity = Counter(clades(tree))
                size_counts = Counter()
                repeat = 0
                for t, count in multiplicity.items():
                    m = size(t)
                    size_counts[m] += count
                    if count >= 2:
                        actual_pairs[m] += probability*comb(count,2)
                        repeat = max(repeat, m)
                for m, count in size_counts.items():
                    potential_pairs[m] += probability*comb(count,2)
                largest[repeat] += probability
            for m in range(1,n+1):
                collision = sum(p*p for p in tree_law(m, unordered).values())
                if not unordered:
                    assert collision == ordered_collision(m)
                assert actual_pairs[m] == collision*potential_pairs[m]
                tail = sum(p for j,p in largest.items() if j >= m)
                assert tail <= sum(actual_pairs[j] for j in range(m,n+1))
                cases += 1
            if n == cutoff:
                max_distributions[('unordered_' if unordered else 'ordered_')+str(n)] = {
                    str(m): str(largest[m]) for m in sorted(largest)}
    return {'size_and_order_cases': cases, 'exact_largest_repeat_laws': max_distributions}


def birthday_checks():
    cases = 0
    for weights in ((1,2),(1,3,6),(4,4,1),(1,1,1,1)):
        ps = [Fraction(w, sum(weights)) for w in weights]
        s2, s3 = (sum(p**r for p in ps) for r in (2,3))
        assert s3*s3 <= s2**3
        for k in range(2,7):
            mean = comb(k,2)*s2
            variance = comb(k,2)*(s2-s2*s2)+6*comb(k,3)*(s3-s2*s2)
            direct_mean, direct_square = Fraction(), Fraction()
            for sample in product(range(len(ps)),repeat=k):
                probability = Fraction(1)
                for a in sample:
                    probability *= ps[a]
                pairs = sum(comb(count,2) for count in Counter(sample).values())
                direct_mean += probability*pairs
                direct_square += probability*pairs**2
            assert direct_mean == mean and direct_square - mean**2 == variance
            cases += 1
    return cases


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O so that certificate checks execute.')
    print(json.dumps({'birthday_distributions': birthday_checks(), **tree_checks(), **ordered_certificate()}, indent=2))
