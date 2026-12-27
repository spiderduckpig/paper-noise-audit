import itertools
import statistics
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

import numpy as np

import control_margins as cm


def exhaustive(rows, k):
    ends = sorted({b for _, b in rows})
    return max(
        sum(any(lo <= x <= hi for x in points) for lo, hi in rows)
        for points in itertools.combinations(ends, min(k, len(ends)))
    )


class IntervalTests(unittest.TestCase):
    def test_all_small_multisets(self):
        # Includes equality, repeated endpoints, touching and nested intervals.
        possible = [(Q(i), Q(j)) for i in range(3) for j in range(i, 3)]
        for rows in itertools.combinations_with_replacement(possible, 5):
            result = cm.exact_coverage(rows, 4)
            self.assertEqual(result[0], 0)
            for k in range(1, 5):
                truth = exhaustive(rows, k)
                self.assertEqual(result[k], truth)
                c = cm.pack(rows, k)
                self.assertEqual(c.limit, c.chains * k + c.omitted)
                self.assertGreaterEqual(c.limit, truth)

    def test_fractional_endpoints(self):
        rows = [(Q(1, 3), Q(2, 3)), (Q(2, 3), Q(3, 4)), (Q(2, 3) + Q(1, 10**25), Q(1))]
        self.assertEqual(cm.exact_coverage(rows, 3), [0, 2, 3, 3])
        self.assertEqual(cm.pack(rows, 1).limit, 2)

    def test_reject_bad_input(self):
        rows = [(Q(0), Q(1)), (Q(0), Q(1))]
        for x in ("0.000", "1.2", "NaN", "0.95x"):
            with self.assertRaises(ValueError):
                cm.coefficients([(Q(1), Q(1)), (Q(0), Q(2))], ["0.5"], x)
        with self.assertRaises(ValueError):
            cm.coefficients(rows, [".9"], ".6")
        with self.assertRaises(ValueError):
            cm.residual_intervals(rows, [(Q(1), Q(2))], Q(-1))
        with self.assertRaises(ValueError):
            cm.pack([(Q(2), Q(1))], 1)
        with self.assertRaises(ValueError):
            cm.exact_coverage([], 1)
        with tempfile.TemporaryDirectory() as directory:
            name = Path(directory) / "input.csv"
            for body in [
                "prediction,x\n1,\n",
                "x,prediction\n1,.1\n",
                "prediction,x\n.1,1,2\n",
            ]:
                name.write_text(body)
                with self.assertRaises(ValueError):
                    cm.load_rows(name)

    def test_precision(self):
        self.assertEqual(cm.printed("−0.010"), (Q(-21, 2000), Q(-19, 2000)))
        self.assertNotEqual(cm.printed(".90"), cm.printed(".9"))
        self.assertEqual(cm.root_bracket(Q(9, 4)), (Q(3, 2), Q(3, 2)))
        a, b = cm.root_bracket(Q(1, 3))
        self.assertLess(a * a, Q(1, 3))
        self.assertGreater(b * b, Q(1, 3))

    def test_synthetic_example(self):
        rows = cm.load_rows(Path(__file__).with_name("control_example.csv"))
        triples = [
            (2 * x + c, x, 2 * x + c + e)
            for c in (-8, -5, 1, 4, 10, 18)
            for x, e in zip((-3, -1, 1, 3), (1, -1, -1, 1), strict=True)
        ]
        h, x, y = zip(*triples, strict=True)
        sd = statistics.stdev
        self.assertEqual(f"{2 * sd(x) / sd(y):.3f}", "0.451")
        self.assertEqual(f"{(sd(h) / sd(y)) ** 2:.3f}", "0.990")
        generated = [
            (Q(f"{(v - statistics.mean(h)) / sd(h):.6f}"), Q(s))
            for v, s in zip(h, x, strict=True)
        ]
        self.assertEqual(rows, generated)
        ranges = cm.coefficients(rows, ["0.451"], "0.990")
        intervals = cm.residual_intervals(rows, ranges, Q("0.0000005"))
        self.assertEqual(cm.exact_coverage(intervals, 6), [0, 4, 8, 12, 16, 20, 24])
        self.assertEqual(cm.pack(intervals, 3).limit, 12)
        self.assertEqual(cm.pack(intervals, 2).limit, 8)
        # With much less precise predictions, contradictory counts can pass.
        coarse = cm.residual_intervals(rows, ranges, Q(1))
        self.assertGreaterEqual(cm.exact_coverage(coarse, 2)[2], 14)

    def test_fresh_arbitrary_group_effects(self):
        # Unequal groups, arbitrary interactions, correlated predictors and
        # both signs. No true margin may exceed either bound.
        rng = np.random.default_rng(202611)
        for i in range(100):
            m, n = rng.integers(2, 5, size=2).tolist()
            group = np.repeat(np.arange(m * n), rng.integers(1, 8, size=m * n))
            p = rng.integers(-10, 11, size=(len(group), 2))
            p[:, 0] += group
            p[:, 1] += p[:, 0] // 2
            a = np.column_stack([p, np.eye(m * n)[group]])
            y = (
                p @ np.array([-0.5, 0.8])
                + rng.normal(0, 5, m * n)[group]
                + rng.normal(0, 2, len(group))
            )
            b = np.linalg.lstsq(a, y, rcond=None)[0]
            yh = a @ b
            z = (yh - yh.mean()) / yh.std(ddof=1)
            r2 = f"{yh.var() / y.var():.3f}"
            slopes = [f"{v:.3f}" for v in b[:2] * p.std(0) / y.std()]
            rows = [
                (Q(f"{v:.5f}"), Q(int(u)), Q(int(w)))
                for v, (u, w) in zip(z, p, strict=True)
            ]
            limits = cm.coefficients(rows, slopes, r2)
            intervals = cm.residual_intervals(rows, limits, Q("0.000005"))
            coverage = cm.exact_coverage(intervals, max(m, n))
            for k, index in [(n, group // n), (m, group % n)]:
                truth = np.bincount(index).max()
                self.assertGreaterEqual(coverage[k], truth, (i, k))
                self.assertGreaterEqual(cm.pack(intervals, k).limit, coverage[k])
