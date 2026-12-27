"""Lower bounds on unrotated component shares from published scale summaries.

Use literal decimal strings including trailing zeroes. A positive gap is a
conditional arithmetic discrepancy, never a finding about intent.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path

import numpy as np


def _interval(value: str, units: Q, correlation: bool = False) -> tuple[Q, Q]:
    if not isinstance(value, str) or not re.fullmatch(
        r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)", value
    ):
        raise ValueError("Use decimal strings, with all printed trailing zeroes.")
    middle = Q(value)
    if middle > 1 or (correlation and middle < -1):
        raise ValueError("Coefficient outside its possible range.")
    radius = units / 10 ** len(value.partition(".")[2])
    low = middle - radius
    return (max(-Q(1), low) if correlation else low, min(Q(1), middle + radius))


def _sqrt_bracket(x: Q) -> tuple[Q, Q]:
    # Exact outward bounds. Integers decide the inequalities, including close ties.
    scale = 10**14
    k = math.isqrt((x.numerator * scale**2) // x.denominator)
    return Q(k, scale), Q(k + 1, scale)


def _product(a, b):
    prod = [i * j for i in a for j in b]
    return min(prod), max(prod)


def _ratio(alpha: Q, k: int) -> Q:
    return k / (k - (k - 1) * alpha)


def _min_diagonal(g: Q, k: int, mode: str) -> Q:
    if mode == "pca":
        return g
    if mode == "reduced":
        return g - 1
    if mode == "smc":
        return g - 1 + max(g - 1, Q(0)) ** 2 / ((k - 2) * g + 1)
    raise ValueError("Choose pca, reduced or smc.")


@dataclass(frozen=True)
class Witness:
    # The exact percentage can be checked using the integer direction alone.
    percent: Q
    direction: tuple[int, ...]

    def floor_text(self, digits: int = 5) -> str:
        if not isinstance(digits, int) or digits < 1:
            raise ValueError("A positive decimal precision is required.")
        scale = 10**digits
        n = self.percent * scale
        whole, part = divmod(n.numerator // n.denominator, scale)
        return f"{whole}.{part:0{digits}d}"


def certify(
    counts: list[int],
    alphas: list[str],
    lower: list[list[str]],
    *,
    total_items: int | None = None,
    units: Q = Q(1, 2),
    mode: str = "pca",
    direction: tuple[int, ...] | None = None,
) -> Witness:
    """Certify a lower bound using only disjoint, unweighted item means or sums.

    'lower' is the strict lower triangle of the Pearson correlation matrix
    starting with []. Counts, raw alphas, and correlations must cover the
    same sample. Omitted scales are allowed if total_items includes them.
    'reduced' assumes a nonnegative replacement diagonal, and 'smc' assumes
    initial squared multiple correlations. All shares use the full item count.
    """
    n = len(counts)
    if (
        not n
        or len(alphas) != n
        or len(lower) != n
        or any(len(v) != i for i, v in enumerate(lower))
    ):
        raise ValueError(
            "Provide one row per scale. The strict triangle starts with []."
        )
    if any(type(k) is not int or k < 2 for k in counts):
        raise ValueError("Each scale must include at least two items.")
    total = sum(counts) if total_items is None else total_items
    if type(total) is not int or total < sum(counts):
        raise ValueError("Total item count must include all disjoint scales.")
    units = Q(units)
    if units < 0:
        raise ValueError("Rounding tolerance cannot be negative.")
    g = [
        tuple(_ratio(a, k) for a in _interval(t, units))
        for t, k in zip(alphas, counts, strict=True)
    ]
    d = [_min_diagonal(lo, k, mode) for (lo, _), k in zip(g, counts, strict=True)]
    matrix = np.diag([float(t) for t in d])
    edges = []
    for i, row in enumerate(lower):
        for j, v in enumerate(row):
            lo, hi = _product(g[i], g[j])
            scale = (_sqrt_bracket(lo)[0], _sqrt_bracket(hi)[1])
            low, high = _product(_interval(v, units, True), scale)
            edges.append((i, j, low, high))
            matrix[i, j] = matrix[j, i] = float((low + high) / 2)
    if direction is None:
        # Floating point only suggests an integer direction. It never decides
        # whether an interval is inside or outside the feasible range.
        x = np.linalg.eigh(matrix)[1][:, -1]
        direction = tuple(round(float(v) * 10**8) for v in x)
    if (
        len(direction) != n
        or any(type(t) is not int for t in direction)
        or not any(direction)
    ):
        raise ValueError("Use a nonzero vector of integers, one per scale.")
    z = sum(t * t * a for t, a in zip(direction, d, strict=True))
    for i, j, lo, hi in edges:
        q = 2 * direction[i] * direction[j]
        z += q * (lo if q >= 0 else hi)
    return Witness(
        100 * max(Q(0), z) / (total * sum(t * t for t in direction)), tuple(direction)
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path, help="JSON file with counts, alphas and lower.")
    p.add_argument(
        "--units", type=Q, default=Q(1, 2), help="Tolerance in final displayed units."
    )
    args = p.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    for mode in ("pca", "reduced", "smc"):
        result = certify(**data, units=args.units, mode=mode)
        print(f"{mode:8} at least {result.floor_text()}% using {result.direction}")
    print(
        "Conditional check only. Confirm scale construction, sample, extraction and rotation."
    )


if __name__ == "__main__":
    main()
