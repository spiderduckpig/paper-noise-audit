"""Controls constructed without the inversion formulas."""

import csv
import itertools
import unittest
from collections import defaultdict
from fractions import Fraction as Q
from pathlib import Path

import numpy as np
from scipy.stats import kurtosis, skew

from item_moments import (
    Convention,
    compatible,
    histograms,
    intervals,
    possible_sizes,
    power_sums,
    rounded,
    signed_floor,
)


def direct(x, c, places=4):
    x = np.array(x, dtype=float)
    y = x - x.mean()
    std = x.std(ddof=c.sample_sd)
    z = y / x.std(ddof=c.shape == "rescaled")
    g = (z**3).mean()
    k = (z**4).mean()
    if c.shape == "adjusted":
        n = len(x)
        a = y / x.std(ddof=1)
        g = n * np.sum(a**3) / ((n - 1) * (n - 2))
        k = (
            3
            + n * (n + 1) * np.sum(a**4) / ((n - 1) * (n - 2) * (n - 3))
            - 3 * (n - 1) ** 2 / ((n - 2) * (n - 3))
        )
    return tuple(
        f"{v:.{places}f}" for v in (x.mean(), std, g, k - 3 * (not c.raw_kurtosis))
    )


class MomentTests(unittest.TestCase):
    def test_inclusive_ties_and_decimal_places(self):
        self.assertEqual(rounded("−.40"), (Q(-81, 200), Q(-79, 200)))
        self.assertNotEqual(rounded("1.0"), rounded("1.00"))
        for num in ("", "1,23", "-", "nan", "1e-2"):
            with self.assertRaises(ValueError):
                rounded(num)
        self.assertEqual(signed_floor(Q(-2, 3), Q(9, 4)), -1)
        self.assertEqual(signed_floor(Q(-2, 3), Q(10, 4)), -2)
        self.assertEqual(signed_floor(Q(2, 3), Q(10, 4)), 1)
        a = intervals(["1.2", "0.500", "2.000", "4.000"])
        b = intervals(["1.3", "0.500", "2.000", "4.000"])
        for r in [a, b]:
            self.assertEqual(list(histograms(r, 4)), [(3, 1, 0, 0, 0)])
            self.assertFalse(compatible(r, 4, observed_ends=True))
            self.assertTrue(compatible(r, 4, 1, 2, observed_ends=True))

    def test_small_samples_exhaustive(self):
        # Test every nonconstant histogram. Forward calculations use observations.
        for k in range(2, 8):
            n = 6
            levels = tuple(range(-2, k - 2))
            expected = defaultdict(set)
            for x in itertools.combinations_with_replacement(levels, n):
                if x[-1] == x[0]:
                    continue
                expected[direct(x, Convention())].add(tuple(x.count(i) for i in levels))
            for text, answers in expected.items():
                found = set(histograms(intervals(text), n, levels[0], levels[-1]))
                self.assertEqual(found, answers, (k, text))

    def test_conventions_and_shifts(self):
        rng = np.random.default_rng(3064)
        for kind, ddof, raw in itertools.product(
            ("moment", "adjusted", "rescaled"), (False, True), (False, True)
        ):
            c = Convention(ddof, kind, raw)
            for k in range(2, 8):
                for loc, n in [(-25, 26), (1, 89), (90, 160)]:
                    v = rng.integers(0, k, n)
                    v[:2] = [0, k - 1]
                    x = v + loc
                    row = intervals(direct(x, c))
                    self.assertIn(
                        tuple(np.bincount(v)),
                        histograms(row, n, loc, loc + k - 1, c, True),
                    )
                    self.assertIn(
                        tuple(sum(int(z) ** p for z in x) for p in range(1, 5)),
                        power_sums(row, n, c),
                    )

    def test_no_unique_histogram_above_five_levels(self):
        x = np.array([10] * 6)
        y = x + np.array([1, -5, 10, -10, 5, -1])
        row = intervals(direct(np.repeat(np.arange(1, 7), x), Convention()))
        answers = set(histograms(row, 60, 1, 6))
        self.assertIn(tuple(x), answers)
        self.assertIn(tuple(y), answers)

    def test_example_and_scipy(self):
        with (
            Path(__file__)
            .with_name("item_example.csv")
            .open(newline="", encoding="utf8") as f
        ):
            text = list(csv.reader(f))[1:]
        samples = [
            [22, 37, 61, 49, 14],
            [3, 14, 54, 89, 23],
            [42, 59, 31, 28, 23],
            [15, 16, 95, 24, 33],
        ]
        self.assertEqual(len(samples), len(text))
        for h, r in zip(samples, text):
            x = np.repeat(np.arange(1, 6), h)
            self.assertEqual(
                r,
                [
                    f"{x.mean():.2f}",
                    f"{x.std(ddof=1):.3f}",
                    f"{skew(x, bias=False):.3f}",
                    f"{kurtosis(x, bias=False):.3f}",
                ],
            )
            self.assertEqual(list(histograms(intervals(r), len(x))), [tuple(h)])
        rows = [intervals(row) for row in text]
        self.assertEqual(possible_sizes(rows, range(4, 501)), [183])
        self.assertFalse(any(compatible(r, 200) for r in rows))

    def test_more_ways_to_explain_an_item(self):
        r = intervals(["3.0", "1.0", "0.0", "-1.0"])
        self.assertGreater(len(possible_sizes([r], range(4, 80))), 1)
        with self.assertRaises(ValueError):
            compatible(r, 3)
        with self.assertRaises(ValueError):
            compatible(r, 90, 0, 9)
        with self.assertRaises(ValueError):
            possible_sizes([], range(4, 9))


if __name__ == "__main__":
    unittest.main()
