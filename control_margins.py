"""Can saved OLS predictions, rounded slopes and category counts coexist?

Truth-seeking experiment for scientific review. This tests a stated model and
file combination only. No conclusion about intent follows from a discrepancy.
"""

import argparse
import csv
import math
import re
from bisect import bisect_left
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path

import numpy as np

Interval = tuple[Q, Q]


def printed(s: str) -> Interval:
    """Closed half-last-place interval, retaining the supplied precision."""
    s = s.strip().replace("−", "-")
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", s):
        raise ValueError("Supply printed decimals including any trailing zeroes")
    radius = Q(1, 2 * 10 ** len(s.partition(".")[2]))
    return Q(s) - radius, Q(s) + radius


def root_bracket(v: Q) -> Interval:
    """Enclose a nonnegative square root using integer arithmetic."""
    if v < 0:
        raise ValueError("Negative radicand")
    scale = 10**12
    lo = math.isqrt((v.numerator * scale**2) // v.denominator)
    lower = Q(lo, scale)
    return lower, lower if lower * lower == v else Q(lo + 1, scale)


def coefficients(
    rows: Sequence[Sequence[Q]], slopes: Sequence[str], r2: str
) -> list[Interval]:
    """Bounds on the slopes of standardized fitted values on unscaled inputs."""
    if len(rows) < 2 or not slopes or any(len(row) != len(slopes) + 1 for row in rows):
        raise ValueError(
            "Each complete row needs one prediction then one value per continuous slope"
        )
    a, b = printed(r2)
    if not 0 < a <= 1 or Q(r2.strip().replace("−", "-")) > 1:
        raise ValueError("R squared must be at most one and bounded away from zero")
    b = min(b, Q(1))
    n = len(rows)
    out = []
    for j, beta in enumerate(slopes, 1):
        x = [row[j] for row in rows]
        var = (sum(t * t for t in x) - sum(x, Q(0)) ** 2 / n) / (n - 1)
        if var <= 0:
            raise ValueError("A continuous input has no variation")
        lower = root_bracket(a * var)[0]
        upper = root_bracket(b * var)[1]
        if lower <= 0:
            raise ValueError("Rescale near-zero inputs to avoid division by zero")
        endpoints = [num / den for num in printed(beta) for den in (lower, upper)]
        out.append((min(endpoints), max(endpoints)))
    return out


def residual_intervals(
    rows: Sequence[Sequence[Q]],
    limits: Sequence[Interval],
    tolerance: Q,
    center: Sequence[Q] | None = None,
) -> list[Interval]:
    """Enclose a demographic offset for every row. Centers must be common to all rows."""
    if tolerance < 0:
        raise ValueError("Prediction uncertainty must be nonnegative")
    if not rows or any(len(row) != len(limits) + 1 for row in rows):
        raise ValueError("Missing or inconsistent rows")
    if any(a > b for a, b in limits):
        raise ValueError("Reversed slope bounds")
    if center is None:
        center = [
            sum((row[j] for row in rows), Q(0)) / len(rows)
            for j in range(1, len(limits) + 1)
        ]
    if len(center) != len(limits):
        raise ValueError("Specify one center per predictor")
    out = []
    for row in rows:
        low, high = row[0] - tolerance, row[0] + tolerance
        for x, c, (a, b) in zip(row[1:], center, limits, strict=True):
            u, v = (x - c) * a, (x - c) * b
            low -= max(u, v)
            high -= min(u, v)
        out.append((low, high))
    return out


@dataclass(frozen=True)
class Certificate:
    limit: int
    chains: int
    omitted: int
    points: int


def ordered(intervals: Iterable[Interval]) -> tuple[list[int], list[int]]:
    pairs = sorted((end, start) for start, end in intervals)
    if not pairs or any(end < start for end, start in pairs):
        raise ValueError("Use a nonempty set of valid closed intervals")
    knots = sorted({v for pair in pairs for v in pair})
    key = {v: j for j, v in enumerate(knots)}
    return [key[start] for end, start in pairs], [key[end] for end, start in pairs]


def pack(intervals: Sequence[Interval], points: int) -> Certificate:
    """Return an upper bound by packing rows into disjoint interval chains.

    Every chain can contribute at most one record per offset. All omitted
    records are counted in full. No optimality assumption is needed.
    """
    if points < 1:
        raise ValueError("At least one offset is needed")
    starts, ends = ordered(intervals)
    best = Certificate(len(starts), 0, len(starts), points)
    h = 1
    while h * points < best.limit:
        tails = []
        omitted = 0
        for lft, rgt in zip(starts, ends, strict=True):
            # Equality is a possible intersection. Require strict separation.
            earlier = bisect_left(tails, lft) - 1
            if earlier >= 0:
                tails.pop(earlier)
            elif len(tails) == h:
                omitted += 1
                continue
            tails.append(rgt)
        if h * points + omitted < best.limit:
            best = Certificate(h * points + omitted, h, omitted, points)
        if omitted == 0:
            break
        h += 1
    return best


def exact_coverage(intervals: Sequence[Interval], k: int) -> list[int]:
    """Largest number of intervals hit by 0,...,k points, in O(k n²).

    Each point can be moved right to an interval end. Index 0 is a sentinel
    before all intervals. With previous point h and current point j, count
    only intervals containing j whose left endpoints exceed h.
    """
    if k < 1:
        raise ValueError("At least one offset is needed")
    starts, ends = ordered(intervals)
    knots = sorted(set(ends))
    positions = np.searchsorted(knots, starts) + 1
    alive = np.bincount(positions, minlength=len(knots) + 1)
    best = np.zeros((min(k, len(knots)) + 1, len(knots) + 1), dtype=np.int64)
    cursor = 0
    for j, current in enumerate(knots, 1):
        while ends[cursor] < current:
            alive[positions[cursor]] -= 1
            cursor += 1
        gain = np.cumsum(alive[1 : j + 1][::-1])[::-1]
        best[1:, j] = np.max(best[:-1, :j] + gain, axis=1)
    return best.max(axis=1).tolist() + [len(starts)] * max(0, k - len(knots))


def load_rows(path: Path) -> list[tuple[Q, ...]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader, [])
        if not header or header[0] != "prediction" or len(set(header)) != len(header):
            raise ValueError(
                "Use a prediction column followed by distinct predictor columns"
            )
        result = []
        for i, row in enumerate(reader, 2):
            if len(row) != len(header):
                raise ValueError(f"Unexpected field count at row {i}")
            try:
                result.append(tuple(Q(s) for s in row))
            except (ValueError, ZeroDivisionError):
                raise ValueError(f"Use complete numeric fields at row {i}") from None
    return result


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument(
        "--slopes",
        nargs="+",
        required=True,
        help="Printed standardized slopes, in CSV order",
    )
    p.add_argument("--r2", required=True, help="Printed unadjusted R squared")
    p.add_argument(
        "--levels",
        nargs="+",
        required=True,
        type=int,
        help="Number of levels per categorical input",
    )
    p.add_argument(
        "--counts",
        nargs="+",
        required=True,
        type=int,
        help="Largest reported count for each categorical input",
    )
    p.add_argument(
        "--tolerance",
        type=Q,
        required=True,
        help="Maximum error per standardized prediction",
    )
    p.add_argument(
        "--center",
        type=Q,
        nargs="+",
        help="One fixed center per continuous input, default sample means",
    )
    p.add_argument(
        "--exact",
        action="store_true",
        help="Also solve interval coverage by quadratic dynamic programming",
    )
    args = p.parse_args()
    try:
        if len(args.levels) != len(args.counts) or min(args.levels) < 2:
            raise ValueError(
                "Match each categorical input with a level count of at least two"
            )
        rows = load_rows(args.csv)
        if any(
            n > len(rows) or n * m < len(rows)
            for n, m in zip(args.counts, args.levels, strict=True)
        ):
            raise ValueError(
                "Each largest category count must be between the average category size and N"
            )
        slopes = coefficients(rows, args.slopes, args.r2)
        intervals = residual_intervals(rows, slopes, args.tolerance, args.center)
        offsets = [math.prod(args.levels) // v for v in args.levels]
        if args.exact:
            coverage = exact_coverage(intervals, min(len(rows), max(offsets)))
        print("Experimental model consistency check. No inference about intent.")
        print(
            f"{len(rows)} complete rows. Counts are conditional on a common analysis sample."
        )
        for j, (k, n) in enumerate(zip(offsets, args.counts, strict=True), 1):
            cert = pack(intervals, k)
            text = f"{cert.chains} chains x {k} offsets + {cert.omitted} other rows"
            limit = cert.limit
            if args.exact:
                direct = coverage[min(k, len(rows))]
                if direct > limit:
                    raise ArithmeticError("The independent bounds disagree")
                text += f", exact interval coverage {direct}"
                limit = direct
            verdict = "incompatible under assumptions" if n > limit else "unresolved"
            print(
                f"Input {j} | reported {n} | maximum allowed by this check {limit} | {verdict}"
            )
            print(" ", text)
    except (ArithmeticError, ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
