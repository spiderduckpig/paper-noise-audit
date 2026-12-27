"""Independent checks with invented data for the single-mediator audit."""

import math
import unittest
from fractions import Fraction as Q

import numpy as np
from scipy.linalg import solve_triangular

from mediation_check import Mediation, outward, overlaps, printed


def fit(response, *columns):
    x = np.column_stack([np.ones(response.size), *columns])
    n, p = x.shape
    q, r = np.linalg.qr(x, mode="reduced")
    t = solve_triangular(r, np.eye(p))
    b = t @ (q.T @ response)
    rss = np.sum((response - x @ b) ** 2)
    se = np.sqrt(np.sum(t * t, axis=1) * rss / (n - p))
    return b, b / se


class Tests(unittest.TestCase):
    def test_demo(self):
        m = Mediation.parse("2.400", "3.000", "2.697", "2.000")
        test = m.check(91, "26.7")
        self.assertTrue(test.path_overlap)
        self.assertTrue(test.percentage_overlap)
        self.assertEqual(outward(test.percent, 3), ("26.681", "26.711"))
        self.assertFalse(m.check(91, "35.0").percentage_overlap)
        self.assertEqual(m.possible_df(1, 1_000_000), [(91, 91)])
        self.assertFalse(m.check(100).path_overlap)

    def test_outward(self):
        self.assertEqual(printed(" −.40 "), (-Q(81, 200), -Q(79, 200)))
        self.assertEqual(printed("3"), (Q(5, 2), Q(7, 2)))
        self.assertEqual(outward((-Q(1, 3), Q(1, 7)), 4), ("-0.3334", "0.1429"))
        self.assertEqual(outward((Q(10), Q(20)), 0), ("10", "20"))
        self.assertTrue(overlaps(printed("1.0"), printed("1.1")))

    def test_inputs(self):
        for s in ("", "p < .05", "0.1*", "±2", "0.4e1", "inf", "3/8", 1.0, None):
            with self.assertRaises((ValueError, TypeError)):
                printed(s)
        m = Mediation.parse("1", "2", "3", "4")
        for v in (1.2, True, 0, -1):
            with self.assertRaises(ValueError):
                m.check(v)
        with self.assertRaises(ValueError):
            m.possible_df(8, 7)

    def test_zero_and_opposite(self):
        m = Mediation.parse("2.400", "3.000", "0.000", "-.728")
        r = m.check(91, "100")
        self.assertTrue(r.path_overlap)
        self.assertIsNone(r.percent)
        self.assertIsNone(r.percentage_overlap)
        m = Mediation.parse("2.400", "−3.000", "1.257", "2.000")
        r = m.check(91, "-57.3")
        self.assertTrue(r.path_overlap)
        self.assertLess(r.percent[1], 0)
        self.assertTrue(r.percentage_overlap)
        m = Mediation.parse("2.400", "3.000", "0.621", "-0.100")
        self.assertGreater(m.check(91).percent[0], 100)
        self.assertTrue(m.check(91).path_overlap)

    def test_nonunique_degrees(self):
        example = ("3.000000", "9.000000", "6.157074", "5.333772")
        m = Mediation.parse(*example)
        self.assertEqual(m.possible_df(1, 2000), [(96, 96), (396, 396)])
        self.assertFalse(overlaps(m.check(96).percent, m.check(396).percent))
        for df in (96, 396):
            # Orthonormal and centered. Two different sample sizes give the
            # same four printed t statistics to six decimal places.
            n = df + 3
            x, u, e = np.linalg.qr(np.column_stack([np.ones(n), np.eye(n)[:, :3]]))[
                0
            ].T[1:]
            a, b, d = 3, 9, 5.333772397108872
            mediator = a * x / math.sqrt(df + 1) + u
            outcome = (
                d * math.sqrt(1 + a * a / (df + 1)) * x + b * mediator
            ) / math.sqrt(df) + e
            full = fit(outcome, x, mediator)[1]
            values = fit(mediator, x)[1][1], full[2], fit(outcome, x)[1][1], full[1]
            self.assertEqual(tuple(f"{q:.6f}" for q in values), example)

    def test_compare_search_to_each_df(self):
        rng = np.random.default_rng(12207)
        for _ in range(32):
            vals = [f"{q:.1f}" for q in rng.normal(size=4) * 3]
            m = Mediation.parse(*vals)
            expected = [k for k in range(1, 101) if m.check(k).path_overlap]
            actual = [k for lo, hi in m.possible_df(1, 100) for k in range(lo, hi + 1)]
            self.assertEqual(expected, actual)

    def test_regression_replays(self):
        rng = np.random.default_rng(8991)
        for i in range(250):
            n = int(rng.integers(24, 607))
            x, z, noise1, noise2 = rng.normal(size=(4, n))
            m = rng.uniform(-1, 1) * x + 0.4 * z + noise1
            y = rng.uniform(-1, 1) * m + rng.uniform(-1, 1) * x + 0.2 * z + noise2
            m = m * (10.0 ** int(rng.integers(-2, 3)))
            controls = [] if i % 2 else [z]
            am, at = fit(m, x, *controls)
            cy, ct = fit(y, x, *controls)
            by, bt = fit(y, x, *controls, m)
            df = n - len(by)
            for j in range(len(cy)):
                a, b, c, d = at[j], bt[-1], ct[j], bt[j]
                t = Mediation.parse(*(f"{q:.3f}" for q in (a, b, c, d)))
                pct = 100 * am[j] * by[-1] / cy[j]
                self.assertAlmostEqual(1 - by[j] / cy[j], pct / 100, places=7)
                result = t.check(df, f"{pct:.3f}")
                self.assertTrue(result.path_overlap)
                if result.percent:
                    self.assertTrue(result.percentage_overlap)
                    self.assertLessEqual(float(result.percent[0]), pct)
                    self.assertLessEqual(pct, float(result.percent[1]))


if __name__ == "__main__":
    unittest.main()
