"""Exhaustive small-case checks of the aggregate correlation certificate."""

import itertools
import random
import unittest
from fractions import Fraction as Q
from pathlib import Path

from correlation_bound import (
    best_cell,
    enclosing_root,
    parse_value,
    prepare,
    printed_magnitude,
    read_rows,
    required,
)


def squared(pairs):
    n = len(pairs)
    x, y = zip(*pairs)
    xx = n * sum(i * i for i in x) - sum(x) ** 2
    yy = n * sum(i * i for i in y) - sum(y) ** 2
    xy = n * sum(a * b for a, b in pairs) - sum(x) * sum(y)
    return Q(xy**2, xx * yy) if xx * yy else None


def wrap(rows):
    return [((x, x), (y, y)) for x, y in rows]


class TestCorrelation(unittest.TestCase):
    def test_rounding(self):
        self.assertEqual(printed_magnitude("−.90"), Q(895, 1000))
        self.assertEqual(printed_magnitude(".9"), Q(85, 100))
        self.assertEqual(printed_magnitude(".00"), 0)
        self.assertGreater(required(".900", ".900"), required(".90", ".90"))
        self.assertEqual(required(".50", "-.5"), 0)
        self.assertEqual(required("-.94", ".87"), required(".94", "-.87"))
        for token in ("9e-1", ".", "1.1", "nan", "1/3"):
            with self.assertRaises(ValueError):
                printed_magnitude(token)

    def test_root(self):
        for p in range(73):
            q = Q(p, 29)
            a, b = enclosing_root(q)
            self.assertLessEqual(a * a, q)
            self.assertGreaterEqual(b * b, q)
            self.assertLessEqual(b - a, Q(1, 10**10))
        self.assertEqual(enclosing_root(Q(4, 25)), (Q(2, 5),) * 2)

    def test_synthetic(self):
        rows = read_rows(
            Path(__file__).with_name("correlation_example.csv"),
            ["x", "y"],
            (Q(1), Q(5)),
        )
        cap = prepare(rows, 28)
        self.assertTrue(cap.excludes(required(".90", ".87")))
        self.assertLess(cap.upper(), Q(28, 100))
        self.assertFalse(prepare(rows, 17).excludes(required(".90", ".87")))
        possible = []
        for answer in range(1, 6):
            pairs = [(x[0], y[0] if y[0] == y[1] else Q(answer)) for x, y in rows]
            possible.extend(squared(s) for s in itertools.combinations(pairs, 28))
        self.assertLess(max(possible), cap.upper() ** 2)

    def test_exhaustive_interior(self):
        # Check both endpoints and interior values after every deletion.
        fixed = wrap([(-3, 0), (-1, 2), (0, -2), (1, 3), (3, -1), (2, -3), (-2, 1)])
        rows = [*fixed, ((-1, 1), (-1, 1)), ((2, 3), (-1, 0))]
        for k in [8, 9]:
            tested = prepare(rows, k)
            cap = tested.upper(11)
            self.assertLess(cap, 1)
            for x, y, u, v in itertools.product(
                range(-1, 2), range(-1, 2), range(2, 4), range(-1, 1)
            ):
                possible = [(a[0], b[0]) for a, b in fixed] + [(x, y), (u, v)]
                for subset in itertools.combinations(possible, k):
                    self.assertLessEqual(squared(subset), cap**2)

    def test_fresh_subsets(self):
        rng = random.Random(8283)
        real_checks = 0
        for j in range(48):
            n = 8 + j % 4
            k = n - j % 3
            pairs = [(rng.randrange(-5, 6), rng.randrange(-3, 8)) for _ in range(n)]
            q = prepare(wrap(pairs), k)
            cap = q.upper(10)
            if cap < 1:
                real_checks += 1
            for subset in itertools.combinations(pairs, k):
                actual = squared(subset)
                if actual is not None:
                    self.assertLessEqual(actual, cap**2)
        self.assertGreater(real_checks, 12)

    def test_perfect_single_exception(self):
        pts = [(j, -4 * j + 3) for j in range(-10, 11)]
        pts.append((0, 1000))
        q = prepare(wrap(pts), 21)
        self.assertFalse(q.excludes(Q(999, 1000)))
        self.assertEqual(q.upper(), 1)

    def test_shared_score_positive_controls(self):
        # Loadings computed from a real score on a subset must pass.
        g = random.Random(910)
        for i in range(20):
            base = [g.randint(1, 5) for _ in range(30)]
            w = [(v, v + g.choice((-1, 0, 0, 1))) for v in base]
            both = [(x, y, x + y) for x, y in w]
            cor = [float(squared([(r[j], r[2]) for r in both])) ** 0.5 for j in (0, 1)]
            check = prepare(wrap(w + [(0, 0), (1, 5)]), 30)
            self.assertFalse(check.excludes(required(*(f"{r:.3f}" for r in cor))))

    def test_boundary_maximum(self):
        # One unknown item can have its optimum in the middle of its range.
        cell = ((Q(1), Q(1)), (Q(-3), Q(3)))
        self.assertEqual(best_cell(cell, 1, Q(1, 4), Q(1, 4)), Q(3, 4))

    def test_degenerate_and_invalid(self):
        self.assertEqual(prepare(wrap([(2, 1), (2, 3), (2, 6)]), 3).upper(), 1)
        with self.assertRaises(ValueError):
            prepare(wrap([(1, 2)]), 2)
        with self.assertRaises(ValueError):
            prepare([((1, 0), (1, 1))] * 3, 2)
        with self.assertRaises(ValueError):
            parse_value("", None)
        with self.assertRaises(ValueError):
            parse_value("nan", None)


if __name__ == "__main__":
    unittest.main()
