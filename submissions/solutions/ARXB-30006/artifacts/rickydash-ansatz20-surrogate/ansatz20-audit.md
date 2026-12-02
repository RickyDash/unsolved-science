# Independent check of Ansatz 20 and Lean extension

This follows [PR #3836](https://github.com/Okidoki9903/unsolved-science/pull/3836) and uses the two clauses in [Aldous and Janson, §4.7](https://arxiv.org/html/2303.02529v3#S4.SS7). The published domain is a nonnegative sequence on the integers starting at 2, with an upper bound of polynomial order. In particular the hypotheses permit a bounded sequence with sparse support.

Write (H_k=\sum_{j=1}^k1/j), (c=6/\pi^2), and (a(n,m)) for the probability of visiting (m) along the size chain toward a uniform leaf. The starting state counts. The [fixed-state limit](https://arxiv.org/html/2303.02529v3#S4.SS1) is (a(m)=cH_{m-1}/(m-1)).

1. The reward supported on (m=2^j), (j\ge5), is nonnegative and (O(1)). The fixed-state sum is bounded strictly above by ((32/31)\sum_{j\ge5}(j+1)2^{-j}=14/31), using (H_{2^j-1}<1+j) and (c<1). The finite sum is at least 1 at every supported starting size, since (a(n,n)=1). The infinite tail therefore cannot be discarded uniformly.
2. The reward ((m-1)/H_{m-1}) is nonnegative and (O(m)). The [size-chain transition](https://arxiv.org/html/2303.02529v3#S3.SS1) to (m-d) has probability (1/(dH_{m-1})). Hence the reward is the expected one-step decrement. On each trajectory the total decrement is (n-1), and finite expectation gives the same total for the weighted visits. The fixed-state summand is the positive constant (c), so its sum diverges and the exact ratio is (1/c=\pi^2/6) for every (n\ge2).

The Lean file extends the existing finite recurrence by defining the occupation factor and decrement reward, evaluating the complete fixed-state surrogate sum and proving the resulting ratio for a symbolic nonzero rational multiplier. The published multiplier is real. Substitution of that constant, the probability interpretation and the sparse infinite-series comparison are established above in mathematics. The formal result concerns the finite rational identity. The audit covers these two examples and leaves the general two-parameter occupation bounds open.

From the repository root with Lean 4.36.0 on PATH:

```sh
python tools/lean_check.py --require-compile submissions/solutions/ARXB-30006/artifacts/rickydash-ansatz20-surrogate/Occupation.lean
```
