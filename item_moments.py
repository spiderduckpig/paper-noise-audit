"""Check the compatibility of rounded item moments with candidate sample sizes.

This is an experiment for reviewing published summaries. No result implies
misconduct. The command line reports counts, never reconstructed responses.
"""

import argparse
import csv
import math
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path

Pair = tuple[Q, Q]
Row = tuple[Pair, Pair, Pair, Pair]
Raw = tuple[int, int, int, int]


def rounded(value: str, units: Q = Q(1, 2)) -> Pair:
    """Closed rounding interval. Keep zeros at the right of the printed number."""
    token = value.strip().replace("−", "-")
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)", token):
        raise ValueError(f"Expected a printed decimal, received {value!r}")
    if units < 0:
        raise ValueError("Rounding tolerance must be nonnegative")
    r = Q(units) / 10 ** len(token.partition(".")[2])
    return Q(token) - r, Q(token) + r


def intervals(row: Sequence[str], units: Q = Q(1, 2)) -> Row:
    """Input columns are mean, SD, skewness and kurtosis, in that order."""
    m, s, g, k = (rounded(v, units) for v in row)
    if s[1] <= 0:
        raise ValueError("A positive SD is required")
    return m, (max(s[0], Q(0)), s[1]), g, k


@dataclass(frozen=True)
class Convention:
    """Defaults are sample SD, adjusted skewness and adjusted excess kurtosis."""

    sample_sd: bool = True
    shape: str = "adjusted"
    raw_kurtosis: bool = False

    def scale(self, n: int) -> tuple[int, Q, Q, Q]:
        """Return SD divisor, squared skew multiplier, fourth multiplier and offset."""
        if n < 4:
            raise ValueError("Use at least four observations")
        divisor = n - int(self.sample_sd)
        if self.shape == "adjusted":
            a2 = Q(n * (n - 1), (n - 2) ** 2)
            b = Q((n - 1) * (n + 1), (n - 2) * (n - 3))
            c = -Q(3 * (n - 1) ** 2, (n - 2) * (n - 3))
        elif self.shape == "moment":
            a2, b, c = Q(1), Q(1), Q(-3)
        elif self.shape == "rescaled":
            a2, b, c = Q(n - 1, n) ** 3, Q(n - 1, n) ** 2, Q(-3)
        else:
            raise ValueError("Unknown shape convention")
        return divisor, a2, b, c + 3 * int(self.raw_kurtosis)


DEFAULT = Convention()


def signed_floor(q: Q, squared_scale: Q) -> int:
    """Exactly floor(q * sqrt(squared_scale)), including negative endpoints."""
    r = q * q * squared_scale
    a = math.isqrt(r.numerator // r.denominator)
    return a if q >= 0 else -a - int(a * a * r.denominator != r.numerator)


def stride(lo: int, hi: int, residue: int, step: int) -> range:
    return range(lo + (residue - lo) % step, hi + 1, step)


def power_sums(
    row: Row, n: int, convention: Convention = DEFAULT
) -> Iterator[Raw]:
    """Necessary integer power sums with no assumed score endpoints.

    Each falling factorial of order j is divisible by j factorial. Apply
    those four congruences to the sums before looking at any histogram.
    """
    m, s, g, k = row
    den, a2, b, c = convention.scale(n)
    for t in range(math.ceil(m[0] * n), math.floor(m[1] * n) + 1):
        q0 = Q(t * t, n)
        for u in stride(
            math.ceil(q0 + den * s[0] ** 2), math.floor(q0 + den * s[1] ** 2), t, 2
        ):
            D = n * u - t * t
            if D <= 0:
                continue
            # Population skewness is (n²v - 3ntu + 2t³) / D^(3/2).
            base = 3 * n * t * u - 2 * t**3
            scale = D**3 / a2
            lo = base - signed_floor(-g[0], scale)
            hi = base + signed_floor(g[1], scale)
            for v in stride(-(-lo // (n * n)), hi // (n * n), t, 6):
                # The unadjusted fourth standardized moment is affine in w.
                shift = 4 * n * n * t * v - 6 * n * t * t * u + 3 * t**4
                left = math.ceil((shift + (k[0] - c) * D * D / b) / n**3)
                right = math.floor((shift + (k[1] - c) * D * D / b) / n**3)
                for w in stride(left, right, 6 * v - 11 * u + 6 * t, 24):
                    yield t, u, v, w


def centered(sums: Raw, n: int, center: int) -> Raw:
    """Translate integer coordinates to a grid containing -2 through 2."""
    t, u, v, w = sums
    a = center
    return (
        t - a * n,
        u - 2 * a * t + n * a * a,
        v - 3 * a * u + 3 * a * a * t - n * a**3,
        w - 4 * a * v + 6 * a * a * u - 4 * a**3 * t + n * a**4,
    )


def _counts(sums: Raw, n: int, low: int, high: int) -> Iterator[tuple[int, ...]]:
    """Invert five consecutive levels, conditioning on any extra levels."""
    t, u, v, w = sums
    if u < 0 or w < 0:
        return
    if low < -2 or high > 2:
        x = low if low < -2 else high
        for z in range(min(n, u // x**2, w // x**4) + 1):
            reduced = (t - z * x, u - z * x * x, v - z * x**3, w - z * x**4)
            if low < -2:
                for part in _counts(reduced, n - z, low + 1, high):
                    yield (z, *part)
            else:
                for part in _counts(reduced, n - z, low, high - 1):
                    yield (*part, z)
        return
    # On -2,-1,0,1,2, t and v determine the pair differences, u and w
    # determine pair totals. The fifth frequency follows from sample size.
    if (w - u) % 12 or (v - t) % 6:
        return
    outer = (w - u) // 12
    outer_diff = (v - t) // 6
    inner = u - 4 * outer
    inner_diff = t - 2 * outer_diff
    if (outer - outer_diff) % 2 or (inner - inner_diff) % 2:
        return
    z = (
        (outer - outer_diff) // 2,
        (inner - inner_diff) // 2,
        n - outer - inner,
        (inner + inner_diff) // 2,
        (outer + outer_diff) // 2,
    )
    if min(z) < 0 or any(z[: low + 2]) or any(z[high + 3 :]):
        return
    yield z[low + 2 : high + 3]


def histograms(
    row: Row,
    n: int,
    low: int = 1,
    high: int = 5,
    convention: Convention = DEFAULT,
    observed_ends: bool = False,
) -> Iterator[tuple[int, ...]]:
    """All compatible aggregate category counts. Neither rows nor pairings are identified."""
    if not 2 <= high - low + 1 <= 7:
        raise ValueError("Use two through seven consecutive integer levels")
    center = (low + high + 1) // 2
    for powers in power_sums(row, n, convention):
        for z in _counts(centered(powers, n, center), n, low - center, high - center):
            if not observed_ends or (z[0] and z[-1]):
                yield z


def compatible(
    row: Row,
    n: int,
    low: int = 1,
    high: int = 5,
    convention: Convention = DEFAULT,
    observed_ends: bool = False,
) -> bool:
    return (
        next(histograms(row, n, low, high, convention, observed_ends), None) is not None
    )


def possible_sizes(
    rows: Sequence[Row],
    candidates: Sequence[int],
    low: int = 1,
    high: int = 5,
    convention: Convention = DEFAULT,
    observed_ends: bool = False,
) -> list[int]:
    """Each item may have different frequencies. Require one common valid count."""
    if not rows:
        raise ValueError("No summaries supplied")
    return [
        n
        for n in candidates
        if all(compatible(r, n, low, high, convention, observed_ends) for r in rows)
    ]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path, help="CSV columns mean,sd,skew,kurtosis")
    p.add_argument("--n", type=int, help="Check a printed sample size separately")
    p.add_argument(
        "--search",
        nargs=2,
        type=int,
        metavar=("MIN", "MAX"),
        help="Inclusive range of candidate counts",
    )
    p.add_argument(
        "--levels", nargs=2, type=int, default=[1, 5], metavar=("LOW", "HIGH")
    )
    p.add_argument(
        "--shape", choices=["adjusted", "moment", "rescaled"], default="adjusted"
    )
    p.add_argument("--population-sd", action="store_true")
    p.add_argument("--raw-kurtosis", action="store_true")
    p.add_argument(
        "--observed-ends", action="store_true", help="Require each endpoint to occur"
    )
    p.add_argument(
        "--units",
        type=Q,
        default=Q(1, 2),
        help="Tolerance in units of the last printed digit",
    )
    a = p.parse_args()
    if a.n is None and a.search is None:
        p.error("Use --n, --search, or both")
    with a.csv.open(encoding="utf-8-sig", newline="") as f:
        rows = [
            intervals([r[k] for k in ["mean", "sd", "skew", "kurtosis"]], a.units)
            for r in csv.DictReader(f)
        ]
    if not rows:
        p.error("The input file must include at least one row")
    conf = Convention(not a.population_sd, a.shape, a.raw_kurtosis)
    if a.n is not None:
        count = sum(compatible(r, a.n, *a.levels, conf, a.observed_ends) for r in rows)
        print(f"{count} of {len(rows)} item summaries fit n = {a.n}")
    if a.search:
        left, right = a.search
        if not 4 <= left <= right:
            p.error("Use a nonempty range starting at four or above")
        choices = possible_sizes(
            rows, range(left, right + 1), *a.levels, conf, a.observed_ends
        )
        print(
            f"Common counts in [{left}, {right}]  "
            + (", ".join(map(str, choices)) or "none")
        )
    print(
        "Compatibility depends on the selected scoring, rounding and moment conventions."
    )
    print("This check cannot establish intent or misconduct.")


if __name__ == "__main__":
    main()
