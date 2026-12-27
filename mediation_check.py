"""Consistency checks for a single linear mediator and classical OLS t ratios.

This scientific review experiment tests the supplied assumptions and rounded
summaries. A mismatch makes no claim about intent or the underlying data.
"""

import argparse
import math
import re
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import product

Bounds = tuple[Q, Q]
Span = tuple[int, int]


def printed(raw: str) -> Bounds:
    """Allow half a unit in the final place. Preserve meaningful trailing zeros."""
    if not isinstance(raw, str):
        raise TypeError("Enter the statistic as printed, including trailing zeros")
    text = raw.strip().replace("−", "-")
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", text):
        raise ValueError(f"Use a signed decimal in place of {raw!r}")
    center = Q(text)
    radius = Q(1, 2 * 10 ** len(text.partition(".")[2]))
    return center - radius, center + radius


def _bounds(*values: Q) -> Bounds:
    return min(values), max(values)


def _times(a: Bounds, b: Bounds) -> Bounds:
    return _bounds(*(x * y for x, y in product(a, b)))


def _add(a: Bounds, b: Bounds) -> Bounds:
    return a[0] + b[0], a[1] + b[1]


def _squared(a: Bounds) -> Bounds:
    lo, hi = _bounds(a[0] ** 2, a[1] ** 2)
    return (Q(0) if a[0] <= 0 <= a[1] else lo), hi


def _root(q: Q) -> Bounds:
    """Integer square root with certified lower and upper rational endpoints."""
    if q < 0:
        raise ValueError("Negative radicand")
    scale = 10**18
    k = math.isqrt((q.numerator * scale**2) // q.denominator)
    a = Q(k, scale)
    return a, a if a * a == q else Q(k + 1, scale)


def _radical(df: Span, t: Bounds) -> Bounds:
    lo, hi = _squared(t)
    return _root(df[0] + lo)[0], _root(df[1] + hi)[1]


def _span(lo: int, hi: int) -> Span:
    if type(lo) is not int or type(hi) is not int or not 1 <= lo <= hi:
        raise ValueError(
            "Specify an ordered range of positive integer residual degrees of freedom"
        )
    return lo, hi


def overlaps(a: Bounds, b: Bounds) -> bool:
    return a[0] <= b[1] and b[0] <= a[1]


def outward(a: Bounds, digits: int = 4) -> tuple[str, str]:
    """Print endpoint decimals without narrowing an interval."""
    if type(digits) is not int or digits < 0:
        raise ValueError("Use a nonnegative number of places")
    unit = 10**digits

    def show(x: int) -> str:
        whole, part = divmod(abs(x), unit)
        tail = f".{part:0{digits}d}" if digits else ""
        return ("-" if x < 0 else "") + str(whole) + tail

    return show(math.floor(a[0] * unit)), show(math.ceil(a[1] * unit))


@dataclass(frozen=True)
class Result:
    total: Bounds
    components: Bounds
    percent: Bounds | None
    proposed: Bounds | None

    @property
    def path_overlap(self) -> bool:
        return overlaps(self.total, self.components)

    @property
    def percentage_overlap(self) -> bool | None:
        if self.proposed is None or self.percent is None:
            return None
        return overlaps(self.percent, self.proposed)


@dataclass(frozen=True)
class Mediation:
    """A, B, C, D denote the four signed t intervals in MEDIATION.md."""

    a: Bounds
    b: Bounds
    c: Bounds
    d: Bounds

    @classmethod
    def parse(cls, a: str, b: str, c: str, d: str):
        return cls(printed(a), printed(b), printed(c), printed(d))

    def _paths(self, span: Span) -> tuple[Bounds, Bounds]:
        total = _times(self.c, _radical(span, self.b))
        direct = _times(self.d, _radical((span[0] + 1, span[1] + 1), self.a))
        return total, _add(direct, _times(self.a, self.b))

    def check(self, df: int, percent: str | None = None) -> Result:
        """The percentage uses A, B, C only. Read it alongside the path test."""
        span = _span(df, df)
        total, components = self._paths(span)
        proposed = printed(percent) if percent is not None else None
        if self.c[0] <= 0 <= self.c[1]:
            return Result(total, components, None, proposed)
        # b/sqrt(df+b²) increases in b, even when signs change.
        candidates = []
        for y in self.b:
            for r in _root(df + y * y):
                candidates.extend(
                    100 * x * y / (z * r) for x, z in product(self.a, self.c)
                )
        return Result(total, components, _bounds(*candidates), proposed)

    def possible_df(self, lo: int, hi: int) -> list[Span]:
        """Inclusive runs passing the path overlap test. Preserve separated solutions."""
        todo = [_span(lo, hi)]
        answer = []
        while todo:
            left, right = todo.pop()
            total, rhs = self._paths((left, right))
            if not overlaps(total, rhs):
                continue
            # Each path interval endpoint is monotonic in df. Check the
            # largest lower bound against the smallest opposite upper bound.
            at_lo = self._paths((left, left))
            at_hi = self._paths((right, right))
            t0, r0 = [
                (max(a[0], b[0]), min(a[1], b[1]))
                for a, b in zip(at_lo, at_hi, strict=True)
            ]
            if left == right or (t0[0] <= r0[1] and r0[0] <= t0[1]):
                if answer and answer[-1][1] + 1 == left:
                    answer[-1] = answer[-1][0], right
                else:
                    answer.append((left, right))
            else:
                mid = (left + right) // 2
                todo.extend([(mid + 1, right), (left, mid)])
        return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--t",
        nargs=4,
        metavar=("A", "B", "C", "D"),
        help="Four signed t ratios in the order in MEDIATION.md",
    )
    parser.add_argument(
        "--df", type=int, help="Residual degrees of freedom in the full outcome model"
    )
    parser.add_argument("--percent", help="Reported percentage, e.g. 26.7")
    parser.add_argument(
        "--search",
        nargs=2,
        type=int,
        metavar=("LOW", "HIGH"),
        help="Check a range of integer residual df",
    )
    args = parser.parse_args()
    if args.t is None and args.df is None:
        print("Using an invented example.")
        args.t = ("2.400", "3.000", "2.697", "2.000")
        args.df = 91
        args.percent = args.percent if args.percent is not None else "26.7"
    elif args.t is None or args.df is None:
        parser.error("Use --t and --df together.")
    try:
        model = Mediation.parse(*args.t)
        result = model.check(args.df, args.percent)
        for name, r in [
            ("Total term", result.total),
            ("Direct plus indirect", result.components),
            ("Mediated percent", result.percent),
        ]:
            print(
                name,
                (
                    " to ".join(outward(r, 5))
                    if r is not None
                    else "unbounded or undefined because total t includes zero"
                ),
            )
        print("Path intervals overlap?", result.path_overlap)
        if result.proposed is not None:
            print(
                "Percentage intervals overlap?",
                result.percentage_overlap
                if result.percent is not None
                else "undetermined",
            )
        if args.search:
            fits = model.possible_df(*args.search)
            print("Residual df passing the path screen (inclusive ranges)", fits)
        print(
            "Assumes one mediator, the same rows and controls, and conventional OLS t statistics."
        )
        print("This is a consistency screen. No conclusion about intent follows.")
    except ValueError as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
