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

## The regimes \(k/n\to0\) and \(k/n\to1\)

If \(k/n\to0\) with \(k\ge2\), the first term in the exact series is an asymptotic equivalent for the occupation error. To see this, apply the geometric tail bound starting at \(r_2\), and divide it by the first term. With \(X\sim\mathrm{Beta}(k,N+1)\) and \(Y\sim\mathrm{Beta}(k,N)\), the ratio is at most
\[
\frac{n\psi'(-r_1)}{8N}\,\frac{\mathbb E Y^{r_2}}{\mathbb E X^{r_1}}
=O\big((k/n)^{r_2-r_1}\big).
\]
The equality in order follows because, for fixed \(r>0\), \(\Gamma(u+r)/\Gamma(u)\) is bounded above and below by constant multiples of \(u^r\) for \(u\ge2\). This follows from the gamma ratio asymptotic at infinity and positivity and continuity on a compact interval. In particular, this argument only needs \(k=o(n)\), with no minimum growth of \(k\).

At the other boundary, if \(N=n-k\to\infty\) and \(N/n\to0\), the sharp equivalent is
\[
a(n,k)-a(k)\sim \frac{H_{k-1}}{N\,\log^2(n/N)}.
\]
This covers, for example, \(N=\lfloor k/\log k\rfloor\). The argument uses the endpoint asymptotic also stated by [Aldous and Janson IV, Remark 6.2](https://arxiv.org/html/2412.12319). We derive the needed form directly from the positive series.

Put \(c_j=1/\psi'(-r_j)\) and \(g(x)=\sum_{j\ge1}c_jx^{r_j}\). The digamma reflection formula from the bound above gives \(\pi\cot(\pi\delta_j)=\psi(1+r_j)-\psi(1)\sim\log j\). The differentiated reflection formula gives
\[
\psi'(-r_j)
=\pi^2+\big[\psi(1+r_j)-\psi(1)\big]^2-\psi'(1+r_j)
\sim\log^2 j.
\]
Here \(j-1<r_j<j\), \(\psi(u)\sim\log u\), and \(\psi'(u)=O(1/u)\) for positive \(u\to\infty\). It follows that \(c_j\sim(\log j)^{-2}\). [Digamma reflection and asymptotics](https://dlmf.nist.gov/5).

For \(y\downarrow0\), \(g(1-y)\sim1/[y\log^2(1/y)]\). To verify this, \( (1-y)^j\le(1-y)^{r_j}\le(1-y)^{j-1}\), so it suffices to average \(c_j\log^2(1/y)\) under geometric weights \(y(1-y)^{j-1}\). The range \(j<y^{-1/2}\) contributes \(O(\sqrt y\log^2(1/y))\) since \(c_j\le1/8\). Above that cutoff the scaled coefficients are bounded uniformly by a constant. For \(\epsilon/y\le j\le M/y\) they tend uniformly to one for fixed \(0<\epsilon<M\), since \(\log j=\log(1/y)+O(1)\) there. The excluded geometric masses on the two sides tend to \(1-e^{-\epsilon}\) and \(e^{-M}\). Let \(\epsilon\downarrow0\) and \(M\uparrow\infty\).

From the exact series and the beta density change,
\[
a(n,k)-a(k)=\frac{H_{k-1}}N\,\mathbb E[Zg(1-Z)],
\qquad Z\sim\mathrm{Beta}(N,k).
\]
Write \(t=N/n\), \(L=\log(1/t)\), and \(q(z)=zg(1-z)\). Then \(Z/t\to1\) in probability because its mean is one and its variance is at most \(1/N\). Thus \(L^2 q(Z)\to1\) in probability. To pass to expectation, \(q(z)\le C/\log^2(e/z)\) on \(0<z<1\) for some finite \(C\). At zero this follows from the endpoint estimate, and away from zero it follows from the geometric majorant \(q(z)\le1/8\). For \(z\le t\), \(L^2/\log^2(e/z)\le1\). For \(z>t\), set \(u=\log(z/t)\) and use
\[
\frac{L}{1+L-u}\le1+u,\qquad 0<u\le L.
\]
Since \((1+u)^2\le C_1 e^{u/2}\) for a finite \(C_1\), the squares of \(L^2 q(Z)\) have uniformly bounded expectations using \(\mathbb E[Z/t]=1\). This proves uniform integrability and the claimed equivalent. With fixed gaps the next section provides the corresponding equivalent from the recurrence.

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
