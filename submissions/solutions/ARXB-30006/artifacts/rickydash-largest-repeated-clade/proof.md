# The largest repeated clade in a critical beta-splitting tree

Let $R_n$ be the largest number of leaves in two distinct clades of the same shape within one discrete critical beta-splitting tree with $n$ leaves. Ignore leaf labels and edge lengths. For ordered shapes retain left–right orientation at every split. For unordered shapes forget it. Let $S_m$ be the probability that two *independent* $m$-leaf trees have the same shape under the chosen convention, and put $\rho=\lim_{m\to\infty}S_m^{1/m}$. With natural logarithms, for each convention,

$$
\frac{R_n}{\log n}\ \longrightarrow\ \frac{2}{\log(1/\rho)}
\quad\text{in probability and in }L^1.
$$

| Shape convention | Certified interval for $\rho$ | Enclosure for limiting leaves per natural log of $n$, rounded outward |
|---|---:|---:|
| Ordered | $[0.27467,\,0.27470]$ | $[1.54776,\,1.54790]$ |
| Unordered | $[0.43175,\,0.43176]$ | $[2.38121,\,2.38128]$ |

The second part of Aldous and Janson's Open Problem 7 asks how large a clade can occur twice. Brandenberger, Chin and Mossel's Theorem 1.2 establishes logarithmic order and gives distinct lower and upper constants for both conventions. We use their Lemma 3.1, which supplies many conditionally independent shapes of each logarithmic size. The new step is to count every possible equal pair, with its correct second moment. This identifies a single constant for each convention. [Original problem, §4.6](https://arxiv.org/html/2303.02529v3#S4.SS6) · [Previous bounds and clade-count lemma](https://arxiv.org/html/2609.24973v1#S3)

## Counting matches at a single size

For a law with finite atom probabilities $p_t$, set $s_2=\sum_t p_t^2$ and $s_3=\sum_t p_t^3$. Draw $k$ independent samples and let $Y$ count pairs with the same value. The indicator for a pair has expectation $s_2$. Distinct pairs with no common sample are independent. Two distinct pairs sharing a sample have joint expectation $s_3$. Each triple of samples gives six ordered choices of overlapping pairs in the variance sum. Hence

$$
\mathbb E Y={k\choose2}s_2,\qquad
\mathrm{Var}(Y)={k\choose2}(s_2-s_2^2)+6{k\choose3}(s_3-s_2^2).
$$

Writing $p_*=\max_t p_t$, we have $s_3\le p_*s_2$ and $p_*^2\le s_2$. Thus $s_3\le s_2^{3/2}$. For $k\ge2$, Chebyshev's inequality now gives

$$
\Pr(Y=0)\le\frac{\mathrm{Var}(Y)}{(\mathbb EY)^2}
\le \frac4{k^2s_2}+\frac4{k\sqrt{s_2}}.
$$

In particular, a collision occurs with probability tending to one whenever $k\sqrt{s_2}\to\infty$, including when the sampling law varies with $k$. The union bound gives $\Pr(Y>0)\le {k\choose2}s_2$ in the other direction. These inequalities do not require estimates on the most likely tree.

## Applying the two bounds inside one tree

For each $m$, reveal the root-split construction until every branch first reaches size at most $m$. The exposed information determines all size-$m$ clade locations, since sizes strictly decrease below an internal node. Conditioned on the revealed sizes, the interiors of the size-$m$ clades are independent with their original $m$-leaf law. These clades have disjoint leaves, so their number $N_n(m)$ is at most $n/m$. This reasoning also gives the exact identity
$\mathbb E[\text{equal pairs at size }m] = S_m\,\mathbb E {N_n(m)\choose2}$.

Write $L=\log(1/\rho)>0$. Fix $b>2/L$. Choose $\rho<r<1$ close enough to $\rho$ that $b\log(1/r)>2$. Existence of the rate implies $S_m\le C_r r^m$ for all $m$. A union bound over clade sizes gives, for every integer $u\ge1$,

$$
\Pr(R_n\ge u)\le \sum_{m\ge u}{\lfloor n/m\rfloor\choose2}S_m
\le\frac{C_r n^2 r^u}{2(1-r)}.
$$

At $u=\lceil b\log n\rceil$ this tends to zero. The sum of these upper bounds over all integers $u\ge\lceil b\log n\rceil$ tends to zero as well.

Now fix $0<a<2/L$ and $m=\lfloor a\log n\rfloor$. Lemma 3.1 in the extremal-subtrees paper gives $N_n(m)=\Theta(n\log m/m^2)$ with probability tending to one. In particular, the exposed locations contain at least $k=\lfloor n/m^2\rfloor$ such clades with high probability. Choose the first $k$ of them in any deterministic order of the exposed tree. Conditional on that information the selected shapes have collision probability $S_m$ for each pair. Since $S_m=\exp(-Lm+o(m))$,

$$
k\sqrt{S_m}=n^{1-aL/2+o(1)}\longrightarrow\infty.
$$

The single-size variance bound proves a repeat with probability tending to one. The upper and lower statements give convergence in probability. For $b>2/L$, the summed geometric upper bound above gives $\mathbb E[(R_n-\lceil b\log n\rceil)_+]=o(1)$. Together with convergence in probability and nonnegativity this gives $L^1$ convergence, for instance by truncating at $b+1$ after division by $\log n$. [Primary count and conditional independence input, Lemma 3.1](https://arxiv.org/html/2609.24973v1#S3)

## Collision rates for the two conventions

For unordered trees, upstream PR #2311 proves existence of $\rho$ by near-subadditivity. The pinned companion certificate proves the interval in the table by an exact finite enclosure and an induction for all larger sizes. The present theorem uses that interval without fitting $R_n$ to any simulated data. [Upstream rate proof](https://github.com/rpinho/unsolved-science/blob/7418a175ba7f634db9b97fe13236d500403caa59/submissions/solutions/ARXB-30006/artifacts/rpinho-same-shape-probability/proof.md) · [Certified unordered interval and positive-convolution induction](https://github.com/RickyDash/unsolved-science/blob/332fa8d7900680dacb1cb3373d87d884ae407d88/submissions/solutions/ARXB-30006/artifacts/rickydash-shape-collision-rate/proof.md)

For the ordered convention let $H_m=\sum_{j=1}^m1/j$, and $q(m,i)=m/[2H_{m-1}i(m-i)]$. Ordered shapes must agree in the orientation of the root split. Independence of the two daughters gives $S_1=1$ and

$$
S_m=\sum_{i=1}^{m-1}q(m,i)^2 S_i S_{m-i}.
$$

Keeping the $i$th term shows that $f_m=-\log S_m$ satisfies
$f_{i+j}\le f_i+f_j+2\log(2(i+j)H_{i+j-1})$, since $q(m,i)\ge1/(2mH_{m-1})$. The error is nondecreasing and its sum with weights $m^{-2}$ is finite. The de Bruijn–Erdős near-subadditivity theorem, as used in PR #2311 for unordered trees, proves existence of $\lim f_m/m$. The finite bounds below ensure $0<\rho<1$. [Nearly subadditive sequences, theorem and original reference](https://arxiv.org/abs/1810.11723)

For each trial rate $r$ put $x_m=S_m/(2m^2r^m)$ and $b_m=m x_m$. The root recursion reduces to $2H_{m-1}^2 x_m=\sum_{i=1}^{m-1}x_i x_{m-i}$. By symmetry,

$$
H_{m-1}^2 b_m=\sum_{i=1}^{m-1}\frac{b_i b_{m-i}}{i}.
$$

The positive-convolution barrier proof in the pinned companion certificate applies directly to this equality. For clarity, the upper induction requires $\max_{i\le N}b_i\le A\le2H_N$ and $\sum_{i\le N}b_i/i\le H_N^2$. These inequalities propagate to all sizes by multiplying the sum by $A$ in the recurrence. For the lower bound let $t_i=2H_{i-1}+2$ and $e_i=(t_i-b_i)_+$ for $i<N$. It suffices that

$$
2H_{N-1}-5-\sum_{i<N} e_i(1/i+1/(N-i))-2t_N/N>0.
$$

This gives $b_m\ge t_m$ for $m\ge N$ by the companion lower induction. Its removal of the central term is valid also for ordered trees because that term is positive. The extra constant factor two in $S_m=2m b_m r^m$ has no effect on the exponential rate.

The shipped integer calculation checks these hypotheses for $N=7500$ at the two rational rates in the table. All arithmetic rounds outward on the grid $10^{-18}$. At the upper rate the margin in the cap is greater than 4.41 and the margin in the partial sum is greater than 3.74. At the lower rate the induction margin exceeds 3.37. Exact rational margins are in `checks.json`.

The accompanying note derives a Poisson law for the number of matching pairs at a specified size and realizes every positive limiting intensity. [Poisson law and finite certificate](poisson.md)

## Reproduction and limits

With standard-library Python, run in this artifact directory

```sh
python check.py > replay.json
cmp replay.json checks.json
```

Direct enumeration of all ordered trees through nine leaves and unordered trees through thirteen checks the equal-pair identity and union bound at each clade size, for 134 cases. The largest-repeat distributions at the two cutoffs are included. The script also enumerates every outcome in 20 finite birthday problems and checks the two moments separately. The ordered interval certificate checks its small enclosures against exact probabilities through thirteen leaves.

From the repository root with Lean 4.36.0 on PATH, run

```sh
python tools/lean_check.py --require-compile --require-kernel-recheck submissions/solutions/ARXB-30006/artifacts/rickydash-largest-repeated-clade/Birthday.lean
```

Lean proves the triple-to-pair moment bound for arbitrary finite lists of nonnegative rational weights. The finite-size DTCS probabilities are rational. The real-valued inequality also follows from the maximum-atom argument above. The tree recurrence, concentration argument, limit and numeric certificates are presented separately for mathematical review. The theorem gives first-order size under the model. Fluctuations and a limiting law for a centered maximum remain open here. No observed phylogenies were used.
