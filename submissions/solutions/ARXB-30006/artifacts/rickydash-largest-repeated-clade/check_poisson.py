"""Exact checks for the fixed-size Poisson limit and its strict maximal-atom gap."""
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import combinations, permutations, product
from math import comb, prod
import json


def atom_gap():
    floors = [1000, 1833, 2592, 3318, 4027, 4728, 5425]
    harmonic_margins = []
    for j, low in enumerate(floors, 1):
        lower = sum(10**6 // k for k in range(1,2**j))
        harmonic_margins.append(lower - 1000*low)
        assert lower >= 1000*low
    numerator = prod(d**(2**(7-j)) for j,d in enumerate(floors,1))
    denominator = 1000**127
    assert numerator * 43**64 > denominator * 100**64
    assert Fraction(43,100) < Fraction(43175,100000)
    assert Fraction(43,400) < Fraction(27467,100000)
    return {'harmonic_grid_denominator':10**6, 'margins_in_grid_units':harmonic_margins,
            'squared_unordered_atom_rate_upper':'43/100', 'squared_ordered_atom_rate_upper':'43/400'}


def graph_probability(edges, ps):
    components=[]
    for a,b in edges:
        joined={a,b}
        keep=[]
        for g in components:
            if not joined.isdisjoint(g):
                joined |= g
            else:
                keep.append(g)
        components=keep+[joined]
    return prod(sum(p**len(group) for p in ps) for group in components)


def falling(n,r):
    return prod(n-i for i in range(r))


def moments():
    cases=0
    for weights in ((1,2),(1,1,3)):
        ps=[Fraction(w,sum(weights)) for w in weights]
        for k in range(2,7):
            edges=list(combinations(range(k),2))
            pmf=Counter()
            for labels in product(range(len(ps)),repeat=k):
                y=sum(comb(c,2) for c in Counter(labels).values())
                pmf[y]+=prod(ps[i] for i in labels)
            for r in range(1,min(3,len(edges))+1):
                direct=sum(p*falling(y,r) for y,p in pmf.items())
                by_graph=sum(graph_probability(es,ps) for es in permutations(edges,r))
                disjoint=sum(len(set(v for e in es for v in e))==2*r for es in permutations(edges,r))
                assert direct==by_graph
                assert disjoint==falling(k,2*r)//2**r
                cases+=1
    return cases


@cache
def trees(n):
    if n==1:
        return ((),)
    return tuple((a,b) for i in range(1,n) for a in trees(i) for b in trees(n-i))


def sizes(t,out):
    if not t:
        return 1
    n=sizes(t[0],out)+sizes(t[1],out)
    out[n]+=1
    return n


def erase(t,i):
    if not t:
        assert i==0
        return None
    a,b=t
    left=size(a)
    new_a,new_b=(erase(a,i),b) if i<left else (a,erase(b,i-left))
    if new_a is None:
        return new_b
    return new_a if new_b is None else (new_a,new_b)


@cache
def size(t):
    return 1 if not t else size(t[0])+size(t[1])


def deletion():
    checks=0
    for n in range(2,10):
        for tree in trees(n):
            original=Counter()
            sizes(tree,original)
            for i in range(n):
                smaller=Counter()
                assert sizes(erase(tree,i),smaller)==n-1
                assert all(abs(original[m]-smaller[m])<=1 for m in range(2,n+1))
                checks+=1
    return checks


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run without -O to check the assertions.')
    print(json.dumps(dict(atom_gap(),exact_factorial_moments=moments(),leaf_deletions=deletion()),indent=2))
