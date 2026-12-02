# An explicit occupation bound for the harmonic descent chain

Let \(a(n,k)\) be the probability that the clade-size chain starting at \(n\) visits \(k\), including the initial state. Put \(a(k)=H_{k-1}/[\zeta(2)(k-1)]\) for \(k\ge2\), and write \(-r_1> -r_2>\cdots\) for the negative roots of \(\psi(z)=\psi(1)\). Here \(\psi=\Gamma'/\Gamma\). For \(2\le k<n\),
\[
0<a(n,k)-a(k)\le
\frac{H_{k-1}}{8(n-k)}(k/n)^{r_1}.
\]
In particular, the bound applies when both indices grow proportionally. At \(k=n\) the error is exactly \(1-a(n)\).

This addresses the explicit error-bound question in [Open Problem 8](https://arxiv.org/html/2303.02529v3#S4.SS7). The earlier [counterexamples in PR #3836](https://github.com/Okidoki9903/unsolved-science/pull/3836) and [finite Lean extension](https://github.com/RickyDash/unsolved-science/commit/e0d7f0f341e8137cebd219bf1d2422fff73dd839) concern particular weighted sums. Brandenberger, Chin and Mossel already establish occupation monotonicity and convergence bounds. Svihla gives a residue asymptotic for \(k=o(\sqrt n)\). The additional step here is to close the contour for each finite pair and sum a positive majorant with an explicit constant. [Brandenberger, Chin and Mossel](https://arxiv.org/abs/2505.24821v3), [Svihla, §3 and Lemma 11](https://arxiv.org/html/2611.00347v1#S3).

## Exact positive series

Set \(N=n-k\ge1\), \(F(z)=1/[\psi(z)-\psi(1)]\) and \(K(z)=N!/\prod_{i=0}^N(k+i-z)\). By Aldous and Janson's exact formula (5.4), \(a(n,k)/(H_{k-1}\binom{n-1}{k-1})\) is the alternating binomial sum of \(F(k+i)\) for \(0\le i\le N\). The residue of \(K F\) at \(k+i\) is \((-1)^{i+1}\binom{N}{i} F(k+i)\). The poles of \(\psi\) are removable zeros of \(F\). Its remaining poles are the real simple roots described above and \(1\). [Aldous and Janson IV, Lemma 3.1 and Remark 5.1](https://arxiv.org/html/2412.12319).

Close the rectangle with left edge \(\Re z=-m-1/2\) for integer \(m\ge1\), right edge \(\Re z=R\) and heights \(\pm R\). For fixed \(m\), send \(R\to\infty\). On the three receding edges \(K=O(R^{-N-1})\) and \(F=O(1/\log R)\) by the digamma asymptotic away from the negative real axis. The integral on these edges tends to zero.

On the left edge the reflection formula gives \(\Re\psi(z)=\Re\psi(1-z)\), since \(\cot(\pi z)\) is purely imaginary there. For \(u>0\), the digamma series gives \(\Re\psi(u+iv)\ge\psi(u)\) by comparing each reciprocal with its real-axis value. Thus \(\Re[\psi(z)-\psi(1)]\ge\psi(m+3/2)-\psi(1)>0\), so \(|F|\) is bounded uniformly on all these edges. Also \(|K|\le N![(k+m+1/2)^2+y^2]^{-(N+1)/2}\) on \(z=-m-1/2+iy\). Its integral is \(O((k+m+1/2)^{-N})\) for each fixed \(N\ge1\) by rescaling \(y\). The left-edge integral therefore vanishes as \(m\to\infty\). [Digamma series, reflection and asymptotic formulas](https://dlmf.nist.gov/5).

The residue at \(1\), after multiplying by \(H_{k-1}\binom{n-1}{k-1}\), equals \(a(k)\). Each pole at \(-r_j\) contributes a positive term, and the rectangle limit gives the convergent identity
\[
a(n,k)-a(k)
=H_{k-1}\sum_{j\ge1}
\frac{\Gamma(n)\Gamma(k+r_j)}
     {\Gamma(k)\Gamma(n+1+r_j)\psi'(-r_j)} .
\]
Indeed, the product in \(K(-r_j)\) is \(\Gamma(n+1+r_j)/\Gamma(k+r_j)\), and \(\psi'(-r_j)>0\) by its series. This step uses \(N\ge1\). The diagonal formula follows directly from the starting-state visit.

## Bounding the series

For each negative root, the two adjacent nonpositive integer poles give two terms \(1/d^2+1/(1-d)^2\ge8\) in the trigamma series, with \(0<d<1\). Hence \(1/\psi'(-r_j)\le1/8\). Svihla's Lemma 11 gives \(r_{j+1}>r_j+1\). Equivalently, if \(r_j=j-\delta_j\), the reflection formula gives \(\pi\cot(\pi\delta_j)=\psi(1+r_j)-\psi(1)\), which strictly increases with \(j\). Thus \(\delta_j\) strictly decreases.

For \(X\sim\mathrm{Beta}(k,N+1)\), each gamma quotient in the series equals \(\mathbb E X^{r_j}/n\). In the expectation the positive series is bounded by \(X^{r_1}/[8(1-X)]\). Dividing the beta density by \(1-X\) changes it to \(n/N\) times the \(\mathrm{Beta}(k,N)\) density. This gives an upper bound of \(H_{k-1}\mathbb E[Y^{r_1}]/(8N)\) with \(Y\sim\mathrm{Beta}(k,N)\). Since \(0<r_1<1\), concavity and \(\mathbb E Y=k/n\) prove the claimed bound.

## Proportional-size limit

If \(k/n\to\theta\in(0,1)\), then
\[
\frac{n}{H_{k-1}}\,[a(n,k)-a(k)]
\longrightarrow \sum_{j\ge1}\frac{\theta^{r_j}}{\psi'(-r_j)} .
\]
For each fixed \(j\), the \(\mathrm{Beta}(k,N+1)\) variable \(X\) converges in probability to \(\theta\) by its mean and variance. Bounded continuity of \(x^{r_j}\) gives convergence of that term. Repeating the geometric bound with the first omitted exponent \(r_{J+1}\) bounds the normalized tail after \(J\) terms by \(n\mathbb E[Y^{r_{J+1}}]/(8N)\). The variable \(Y\sim\mathrm{Beta}(k,N)\) also converges in probability to \(\theta\). The limsup of this tail is at most \(\theta^{r_{J+1}}/[8(1-\theta)]\), which tends to zero. The limit is finite and strictly positive.

Near the diagonal the bound can exceed the trivial \(1-a(k)\), which can be taken as a second upper bound. The contour proof is written mathematics for expert review. It concerns pointwise occupation and supplies no general weighted-sum convergence claim.

## Near-diagonal asymptotic from the descent recurrence

Let \(d=n-k\ge1\), and suppose \(k\to\infty\) and \(\log d/\log k\to\alpha\in[0,1)\). Then
\[
a(k+d,k)-a(k)\sim \frac{1}{d H_{k-1}(1-\alpha)^2}.
\]
This includes every fixed positive gap and gives an explicit constant when the gap grows as a power strictly below one. Brandenberger, Chin and Mossel's Theorem 1.1(iii) gives short-range upper estimates. This calculation uses all strictly descending paths to obtain an equivalence. [Brandenberger, Chin and Mossel](https://arxiv.org/html/2505.24821v3).

For \(\ell\ge1\), let \(S_\ell(d)\) be the sum of \(\prod_i d_i^{-1}\) over ordered positive compositions \(d_1+\cdots+d_\ell=d\), with no contribution if \(\ell>d\). Because the descent takes step \(j\) with probability \(1/(jH_{m-1})\) at state \(m\), the probability of an \(\ell\)-step visit lies between \(S_\ell(d)/H_{k+d-1}^{\ell}\) and \(S_\ell(d)/H_k^{\ell}\). These events for different \(\ell\) are disjoint.

Multiplying the summand by \(d=\sum_i d_i\) and using symmetry gives
\[
dS_\ell(d)=\ell\sum_{\substack{d_1,\dots,d_{\ell-1}\ge1\\
d_1+\cdots+d_{\ell-1}\le d-1}}\prod_{i=1}^{\ell-1}d_i^{-1}.
\]
For \(\ell=1\) this equals \(1\). For \(\ell>1\), the right side is at most \(\ell H_{d-1}^{\ell-1}\) and at least \(\ell H_{\lfloor(d-1)/(\ell-1)\rfloor}^{\ell-1}\) by restricting each coordinate separately. Consequently \(dS_\ell(d)\sim\ell(\log d)^{\ell-1}\) for each fixed \(\ell\) as \(d\to\infty\).

Now \(d=o(k)\) and both harmonic denominators in the probability bounds are asymptotic to \(H_{k-1}\). For \(\alpha>0\), \(d\to\infty\), so the \(\ell\)-step visit probability times \(dH_{k-1}\) tends to \(\ell\alpha^{\ell-1}\). For \(\alpha=0\), the upper bound alone yields zero for \(\ell>1\), and the one-step term tends to one after scaling. For either case, choose any \(\rho\in(\alpha,1)\). Eventually \(H_{d-1}/H_k\le\rho\), so every scaled term is bounded by \(\ell\rho^{\ell-1}\). Dominated convergence gives the sum \((1-\alpha)^{-2}\). Finally, \(dH_{k-1}a(k)=O(d\log^2 k/k)\to0\), since \(d\le k^b\) eventually for any \(b\in(\alpha,1)\). The argument takes \(\alpha<1\) fixed and gives no uniform equivalence as \(\alpha\) approaches one.

## Reproduce a finite check

Run \(\texttt{python check\_bound.py}\) with Python 3.11 or later. It compares an exact rational recurrence to a weaker consequence of the bound using only rational arithmetic. Namely, \(r_1>1/2\) because \(\psi(-1/2)-\psi(1)=2-2\log2>0\) and \(\psi\) increases on \((-1,0)\). Replace \((k/n)^{r_1}\) by \(\sqrt{k/n}\). The script bounds \(\zeta(2)\) with a finite sum and the integral test, then checks the weakened inequality by squaring nonnegative terms. These finite checks supplement the contour argument.

The script also checks the one-step lower bound and the summed geometric upper bound \(1/[dH_k(1-H_{d-1}/H_k)^2]\) wherever \(H_{d-1}<H_k\). These are finite consequences of the near-diagonal path calculation.
