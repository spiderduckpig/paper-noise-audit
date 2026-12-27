"""Can deleting rows reconcile item data and two reported score loadings?

This is a truth-seeking experiment for scientific review. Each conclusion is
conditional on the specified rows, coding and statistical model. It implies
nothing about intent. Output is aggregate only.
"""

import argparse
import csv
import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path

Interval = tuple[Q, Q]
Point = tuple[Interval, Interval]


def enclosing_root(x: Q, places: int = 10) -> Interval:
    """Lower and upper rational bounds with exact integer square roots."""
    if x < 0:
        raise ValueError("Negative radicand")
    scale = 10**places
    v = math.isqrt((x.numerator * scale**2) // x.denominator)
    lower = Q(v, scale)
    return lower, lower if lower**2 == x else Q(v + 1, scale)


def printed_magnitude(s: str) -> Q:
    """Smallest possible magnitude after allowing half a printed unit."""
    s = s.strip().replace("−", "-")
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", s):
        raise ValueError(
            "Loadings must be ordinary decimals with the original precision"
        )
    n = len(s.partition(".")[2])
    v = abs(Q(s))
    if v > 1:
        raise ValueError("A score correlation must be in [-1,1]")
    return max(Q(0), v - Q(1, 2 * 10**n))


def required(a: str, b: str) -> Q:
    """Necessary |r| given loadings as correlations with the same score."""
    x, y = map(printed_magnitude, (a, b))
    return max(Q(0), x * y - enclosing_root((1 - x * x) * (1 - y * y))[1])


def largest(rows: Iterable[Q], k: int) -> Q:
    return sum(sorted(rows, reverse=True)[:k], Q(0))


def limits(values: Sequence[Interval], k: int) -> tuple[Interval, Interval]:
    lower = -largest((-l for l, u in values), k)
    upper = largest((u for l, u in values), k)
    # Enclose the centered sum of squares after any allowed deletion or fill.
    ssmin = -largest((-min(l * l, u * u) if l * u > 0 else Q(0) for l, u in values), k)
    ssmax = largest((max(l * l, u * u) for l, u in values), k)
    vmin = ssmin - max(lower**2, upper**2) / k
    return (lower, upper), (max(Q(0), vmin), ssmax)


def center(xs: Sequence[Interval]) -> list[Interval]:
    if any(l > u for l, u in xs):
        raise ValueError("Reversed interval")
    center0 = sum((Q(l) + Q(u) for l, u in xs), Q(0)) / (2 * len(xs))
    return [(Q(l) - center0, Q(u) - center0) for l, u in xs]


def objective(x: Q, y: Q, sign: int, A: Q, B: Q) -> Q:
    return sign * x * y - A * x * x - B * y * y


def best_cell(cell: Point, sign: int, A: Q, B: Q) -> Q:
    """Upper envelope on a rectangle. The maximum lies on its boundary."""
    (a, b), (c, d) = cell
    if a == b and c == d:
        return objective(a, c, sign, A, B)
    vals = []
    for x in (a, b):
        y = min(d, max(c, sign * x / (2 * B)))
        vals.append(objective(x, y, sign, A, B))
    for y in (c, d):
        x = min(b, max(a, sign * y / (2 * A)))
        vals.append(objective(x, y, sign, A, B))
    return max(vals)


@dataclass(frozen=True)
class Bound:
    """A conservative |r| upper bound for every subset having k records."""

    k: int
    rows: tuple[Point, ...]
    sum_x: Interval
    sum_y: Interval
    a: Q
    b: Q

    def excludes(self, t: Q) -> bool:
        """Strictly certify that no defined |r| can reach positive t."""
        if not 0 < t <= 1:
            raise ValueError("Threshold must be in (0,1]")
        if not self.a or not self.b:
            return False
        A, B = self.a * Q(t), self.b * Q(t)
        for sign in (-1, 1):
            head = largest((best_cell(p, sign, A, B) for p in self.rows), self.k)
            correction = max(
                -objective(s, u, sign, A, B) for s in self.sum_x for u in self.sum_y
            )
            if self.k * head + correction >= 0:
                return False
        return True

    def upper(self, steps: int = 14) -> Q:
        """Rational upper bound. Smaller values can remain inconclusive."""
        lo, hi = Q(0), Q(1)
        if not (self.a and self.b):
            return hi
        for _ in range(steps):
            t = (lo + hi) / 2
            if self.excludes(t):
                hi = t
            else:
                lo = t
        return hi


def prepare(rows: Sequence[Point], k: int) -> Bound:
    """Accept exact pairs or intervals. Both endpoints may be equal."""
    if not isinstance(k, int) or not 2 <= k <= len(rows):
        raise ValueError("Invalid retained sample size")
    xs = center([p[0] for p in rows])
    ys = center([p[1] for p in rows])
    sx, (lx, hx) = limits(xs, k)
    sy, (ly, hy) = limits(ys, k)
    a = b = Q(0)
    if lx > 0 and ly > 0:
        p = enclosing_root(lx / hy)[0]
        q = enclosing_root(hx / ly)[1]
        if p > 0:
            a = 1 / (p + q)
            b = p * q * a
    return Bound(k, tuple(zip(xs, ys)), sx, sy, a, b)


def parse_value(token: str, fill: Interval | None) -> Interval:
    token = token.strip().replace("−", "-")
    if not token:
        if fill is None:
            raise ValueError("Use --blank LOW HIGH to allow blank cells")
        return fill
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)", token):
        raise ValueError("Expected decimal observations or empty cells")
    return Q(token), Q(token)


def read_rows(path: Path, cols: Sequence[str], fill: Interval | None) -> list[Point]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        if (
            len(cols) != 2
            or cols[0] == cols[1]
            or any((r.fieldnames or []).count(key) != 1 for key in cols)
        ):
            raise ValueError("Select two distinct columns with unique headers")
        out = []
        for row in r:
            if any(row[q] is None for q in cols):
                raise ValueError("Malformed row")
            out.append(
                (parse_value(row[cols[0]], fill), parse_value(row[cols[1]], fill))
            )
        return out


def display(q: Q, up: bool) -> str:
    k = math.ceil(q * 1000000) if up else math.floor(q * 1000000)
    return f"{k // 1000000}.{k % 1000000:06d}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--columns", nargs=2, default=["x", "y"])
    parser.add_argument("--keep", type=int, required=True)
    parser.add_argument("--loadings", nargs=2, required=True)
    parser.add_argument("--blank", type=Q, nargs=2, metavar=("LOW", "HIGH"))
    args = parser.parse_args()
    try:
        fill = tuple(args.blank) if args.blank else None
        if fill and fill[0] > fill[1]:
            raise ValueError("Blank cell bounds must be ordered")
        rows = read_rows(args.csv, args.columns, fill)
        bound = prepare(rows, args.keep)
        t = required(*args.loadings)
        cap = bound.upper()
    except (ValueError, OSError, csv.Error) as error:
        parser.error(str(error))
    print(f"{len(rows)} rows. Retain any {bound.k} with the same rows for both items.")
    print("Required absolute correlation at least", display(t, False))
    print("Conservative upper bound", display(cap, True))
    print(
        "Incompatible under these assumptions."
        if t > 0 and bound.excludes(t)
        else "Inconclusive. No compatibility claim."
    )
    print("Verify coding, weighting and analysis versions. No inference about intent.")


if __name__ == "__main__":
    main()
