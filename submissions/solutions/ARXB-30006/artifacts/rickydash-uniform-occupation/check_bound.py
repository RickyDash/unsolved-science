from fractions import Fraction


def zeta_two_interval(terms):
    """Enclose zeta(2) by integer rounding and the integral test."""
    scale = 10**18
    lower_sum = sum(scale // (i * i) for i in range(1, terms + 1))
    return (
        Fraction(lower_sum, scale) + Fraction(1, terms + 1),
        Fraction(lower_sum + terms, scale) + Fraction(1, terms),
    )


def main():
    max_n = 48
    harmonic = [Fraction(0)]
    for i in range(1, max_n):
        harmonic.append(harmonic[-1] + Fraction(1, i))
    zeta_lower, zeta_upper = zeta_two_interval(100_000)
    pairs = 0
    for k in range(2, max_n):
        visits = [Fraction(0)] * k + [Fraction(1)]
        for n in range(k + 1, max_n + 1):
            probability = sum(
                visits[j] / (n - j) for j in range(k, n)
            ) / harmonic[n - 1]
            visits.append(probability)
            limit_factor = harmonic[k - 1] / (k - 1)
            lower_error = probability - limit_factor / zeta_lower
            upper_error = probability - limit_factor / zeta_upper
            bound_squared = (harmonic[k - 1] / (8 * (n - k)))**2 * Fraction(k, n)
            assert 0 < lower_error <= upper_error, (n, k)
            assert upper_error**2 <= bound_squared, (n, k)
            # The path bound applies whenever the geometric ratio is below one.
            gap = n - k
            ratio = harmonic[gap - 1] / harmonic[k]
            assert probability >= 1 / (gap * harmonic[n - 1]), (n, k)
            if ratio < 1:
                path_bound = 1 / (gap * harmonic[k] * (1 - ratio)**2)
                assert probability <= path_bound, (n, k)
            pairs += 1
    print(f"Checked {pairs} off-diagonal pairs with rational enclosures.")


if __name__ == "__main__":
    main()
