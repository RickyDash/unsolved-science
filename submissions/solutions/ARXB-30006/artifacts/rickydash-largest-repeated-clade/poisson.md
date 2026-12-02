# A Poisson law for repetitions at one clade size

Let $Y_{n,m}$ count unordered pairs of distinct size-$m$ clades with equal shapes in one discrete critical beta-splitting tree with $n$ leaves. The *shapes* themselves may be ordered or unordered, using the same convention throughout. Write $N_n(m)$ for the number of size-$m$ clades, $M_{n,m}=\mathbb E N_n(m)$, $p_m(t)$ for the probability of shape $t$ on $m$ leaves, and $S_m=\sum_t p_m(t)^2$.

**Theorem.** Suppose $m=m(n)\to\infty$, $m=n^{o(1)}$, and $M_{n,m}\sqrt{S_m}\to u$ with $0<u<\infty$. Then $Y_{n,m}$ converges in total variation to a Poisson variable of mean $u^2/2$. The probability of a repeat at that size tends to $1-e^{-u^2/2}$. The probability that any size-$m$ shape occurs three or more times tends to zero. Every positive $u$ is realized by a sequence of tree sizes and clade sizes. Along every such sequence $m/\log n\to 2/\log(1/\rho)$, with $\rho=\lim S_m^{1/m}$ for the chosen shape convention.

This refines the first-order maximum in the companion proof at a single specified size. Brandenberger, Chin and Mossel supply the extremal-shape and clade-count estimates. The finite certificate below establishes strict separation between the exponential rates of the largest atom and the square root of the collision probability. This rules out clusters of pairs arising from one unusually probable shape. [Extremal probabilities and count concentration, Lemmas 2.1, 2.3 and 3.1](https://arxiv.org/html/2609.24973v1) · [Companion maximum and collision certificates](https://github.com/RickyDash/unsolved-science/blob/0fe86580471d637feff9d0b630c7c4672a60d47a/submissions/solutions/ARXB-30006/artifacts/rickydash-largest-repeated-clade/proof.md)

## Why one shape cannot dominate the collisions

Put $h_i=\sum_{j=1}^i1/j$, $w=\prod_{j\ge1}h_{2^j-1}^{-1/2^j}$, and $p_*=\max_t p_m(t)$. The primary paper proves $\lim (p_*)^{1/m}=w/2$ for ordered shapes and $\limsup (p_*)^{1/m}\le w$ for unordered shapes. The companion certificates give $\rho\ge 0.27467$ and $\rho\ge0.43175$, respectively.

The first seven factors give $w^2<43/100$. In order, take $d_j=1000,1833,2592,3318,4027,4728,5425$. For each $j=1,\ldots,7$, direct integer summation gives
$1000d_j\le\sum_{i=1}^{2^j-1}\lfloor10^6/i\rfloor$. Hence $d_j/1000\le h_{2^j-1}$. With $P=\prod_{j=1}^7d_j^{2^{7-j}}$, a second integer comparison gives

$$1000^{127}100^{64}<P\,43^{64}.$$

Thus $w^2\le(1000^{127}/P)^{1/64}<0.43$. The squared maximal-atom rate is below $0.43$ for unordered shapes and below $0.1075$ for ordered shapes. Both are strictly smaller than the corresponding certified lower rate for $S_m$. In either convention $p_*/\sqrt{S_m}\to0$ exponentially. Lean checks both integer comparisons by kernel reduction.

## Counting equality patterns

First take $k=k(m)$ independent shape samples with $k\sqrt{S_m}\to u$. For fixed $r$, the $r$th factorial moment of the number $Y$ of matching pairs is a sum over ordered tuples of distinct edges on the $k$ samples. Tuples of $r$ vertex-disjoint edges contribute $(k)_{2r}S_m^r/2^r\to(u^2/2)^r$. Here $(z)_r=z(z-1)\cdots(z-r+1)$.

For another tuple, let its incident vertices form a graph of $v$ vertices and $c$ connected components of sizes $v_1,\ldots,v_c$. The equalities have probability $\prod_{i=1}^c\sum_t p_m(t)^{v_i}$. Each component contains at least two vertices, and $\sum_t p_m(t)^j\le p_*^{j-2}S_m$ for $j\ge2$. There are finitely many graph types at fixed $r$, each with $O_r(k^v)$ labelings. Its contribution is therefore $O_r((k^2S_m)^c(kp_*)^{v-2c})$. If the edges overlap then $v-2c>0$. Since $kp_*\to0$, all overlapping contributions vanish.

The factorial moments converge to those of the stated Poisson law. This implies weak convergence by the moment method since Poisson laws have a finite moment generating function. On the nonnegative integers it also gives total variation convergence by pointwise convergence of the masses and tightness. The expected number of matching triples is bounded by $\binom{k}{3}p_*S_m=o(1)$.

Exposing the tree down to size $m$ determines $N_n(m)$ and leaves independent size-$m$ shapes at these locations. Lemma 3.1 and its proof give $M_{n,m}=\Theta(n\log(m)/m^2)$ and $\mathrm{Var}(N_n(m))/M_{n,m}^2=O(m^4/[n(\log m)^2])$. Thus $N_n(m)/M_{n,m}\to1$ in probability. Choose $\delta_n\downarrow0$ slowly enough that $|N_n(m)/M_{n,m}-1|\le\delta_n$ with probability tending to one. The preceding argument holds uniformly over integers $k$ in this shrinking relative interval. Otherwise a violating subsequence would still satisfy $k\sqrt{S_m}\to u$. Average the conditional laws over these counts, bounding the remaining probabilities by the chance of leaving the interval. This proves both total variation convergence and disappearance of triples. [Related Poisson approximation theory](https://doi.org/10.1214/aop/1176991491)

## Realizing every finite intensity

Consistency under deleting a uniform leaf and suppressing its parent couples DTCS$(n+1)$ to DTCS$(n)$. For $m\ge2$ the count of size-$m$ clades changes by at most one. Off-path clades persist. Among the ancestors of the erased leaf, at most one formerly size-$m$ node is lost and at most one formerly size-$(m+1)$ node attains size $m$. The suppressed parent cannot add a node, and its surviving child already existed. Hence $|M_{n+1,m}-M_{n,m}|\le1$. [Sampling consistency, Theorem 21](https://arxiv.org/html/2303.02529v3#S5.SS1)

For each increasing $m$, take the least $n_m$ with $M_{n_m,m}\ge u/\sqrt{S_m}$. It exists because for fixed $m$, $M_{n,m}=(n/m)a(n,m)$ and the tagged-leaf visit probability $a(n,m)$ tends to a positive limit. Since $M_{n,m}\le n/m$, the selected $n_m\ge mu/\sqrt{S_m}$ grows at least exponentially in $m$. The bounded count increment gives $u\le M_{n_m,m}\sqrt{S_m}<u+\sqrt{S_m}$ for all sufficiently large $m$. Thus these pairs satisfy the hypotheses. Along every sequence in the theorem the count estimate gives $\log M_{n,m}=\log n+o(\log n)$, and $-\log S_m=m\log(1/\rho)+o(m)$. These imply the stated logarithmic scale. [Tagged-leaf occupation, Theorem 18](https://arxiv.org/html/2303.02529v3)

## Reproduce and scope

Run the following commands in this directory.

~~~sh
python check_poisson.py > replay-poisson.json
cmp replay-poisson.json poisson-checks.json
~~~

Alongside the exact product certificate, the script checks 26 factorial moments by two independent enumerations and the count change under all 17,576 individual leaf deletions of all ordered trees through nine leaves. The Lean command in the companion proof checks the finite certificate as well.

Two matching larger shapes contain matching descendant shapes. The laws at different clade sizes in one tree can therefore be dependent. The fixed-size result does not determine the law of the largest repeat after centering.
