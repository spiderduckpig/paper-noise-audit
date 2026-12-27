"""Controls generated without reading a study, including a benign rotation example."""

import json
import unittest
from fractions import Fraction as Q
from pathlib import Path

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from component_bound import certify


def summaries(cov, k, digits=3):
    # Recompute from individual item variances and actual unweighted sums.
    m = len(cov)
    blocks = np.repeat(np.arange(len(k)), k)
    selectors = np.eye(len(k))[blocks]
    sums = selectors.T @ cov @ selectors
    trace = selectors.T @ np.diag(cov)
    r = sums / np.sqrt(np.outer(np.diag(sums), np.diag(sums)))
    alpha = [
        n / (n - 1) * (1 - t / v)
        for n, t, v in zip(k, trace, np.diag(sums), strict=True)
    ]

    def fmt(x):
        return f"{x:.{digits}f}"

    return {
        "counts": k,
        "alphas": list(map(fmt, alpha)),
        "lower": [list(map(fmt, row[:i])) for i, row in enumerate(r)],
        "total_items": m,
    }


def construct_example(raw):
    """Form a matrix with constant covariances inside and across blocks."""
    k = np.array(raw["counts"])
    a = np.array(raw["alphas"], float)
    g = k / (k - (k - 1) * a)
    d = np.repeat(np.arange(len(k)), k)
    r = np.eye(len(k))
    for i, row in enumerate(raw["lower"]):
        r[i, :i] = r[:i, i] = np.array(row, float)
    cross = np.sqrt(np.outer(g / k, g / k)) * r
    np.fill_diagonal(cross, (g - 1) / (k - 1))
    corr = cross[np.ix_(d, d)]
    np.fill_diagonal(corr, 1)
    return corr


def first(y):
    return float(np.linalg.eigvalsh(y)[-1] * 100 / len(y))


class BoundsTest(unittest.TestCase):
    def test_constructed(self):
        p = Path(__file__).with_name("component_example.json")
        raw = json.loads(p.read_text(encoding="utf-8"))
        mat = construct_example(raw)
        self.assertGreater(np.linalg.eigvalsh(mat)[0], 0)
        check = summaries(mat, raw["counts"])
        for field in raw:
            self.assertEqual(raw[field], check[field])
        res = certify(**raw)
        self.assertEqual(res.floor_text(), "43.03164")
        self.assertEqual(certify(**raw, direction=res.direction).percent, res.percent)
        self.assertLess(float(res.percent), first(mat))
        # With exact printed parameters the compression attains the leading value.
        self.assertAlmostEqual(
            float(certify(**raw, units=Q(0)).percent), first(mat), places=9
        )

    def test_variance_and_sign_controls(self):
        rng = np.random.default_rng(918322)
        for i in range(300):
            counts = list(map(int, rng.integers(2, 8, size=rng.integers(2, 7))))
            n = sum(counts)
            a = rng.normal(size=(n, 4))
            if i % 2 == 0:
                a[:, 0] = np.repeat(rng.choice([-1, 1], len(counts)) * 1.7, counts)
            raw = a @ a.T + np.diag(rng.uniform(0.2, 2, n))
            spread = np.exp(rng.uniform(-2, 2, n))
            raw = raw * np.outer(spread, spread)
            sd = np.sqrt(np.diag(raw))
            r = raw / np.outer(sd, sd)
            s = summaries(raw, counts, 2 + i % 3)
            # The covariance is positive definite. Use a Cholesky solve for
            # the precision matrix in the multiple-correlation calculation.
            precision = cho_solve(cho_factor(r), np.eye(n))
            initial = r - np.diag(1 / np.diag(precision))
            reduced = r - np.diag(rng.uniform(0, 1, n))
            for mode, matrix in [("pca", r), ("smc", initial), ("reduced", reduced)]:
                bound = certify(**s, mode=mode)
                self.assertLessEqual(float(bound.percent), first(matrix) + 1e-10)
                # Same integer direction must be safe with more generous rounding.
                wider = certify(**s, mode=mode, direction=bound.direction, units=1)
                self.assertLessEqual(wider.percent, bound.percent)
            self.assertGreaterEqual(certify(**s, mode="reduced").percent, 0)

    def test_partial_scales(self):
        # Equal reliability, opposite scale directions.
        args = {"counts": [4, 4], "alphas": [".80", ".80"], "lower": [[], ["-.60"]]}
        all8 = certify(**args)
        self.assertGreater(all8.percent, 45)
        self.assertEqual(all8.percent, 2 * certify(**args, total_items=16).percent)
        self.assertLess(certify(**args, direction=(1, 1)).percent, 25)

    def test_rotated_columns_can_appear_to_fail(self):
        cov = np.full((10, 10), 0.34)
        cov[:5, :5] = cov[5:, 5:] = 0.60
        np.fill_diagonal(cov, 1)
        s = summaries(cov, [5, 5])
        lam, q = np.linalg.eigh(cov)
        loadings = q[:, -2:] * np.sqrt(lam[-2:])
        rotated = loadings @ np.array([[1.0, 1.0], [-1.0, 1.0]]) / np.sqrt(2)
        self.assertAlmostEqual(first(cov), 51.0)
        self.assertGreater(certify(**s).percent, 50)
        np.testing.assert_allclose(np.sum(rotated**2, axis=0) / 10, [0.34, 0.34])

    def test_rejects_malformed(self):
        case = {"counts": [3, 4], "alphas": [".76", ".81"], "lower": [[], [".420"]]}
        for edit in (
            {"counts": [1, 4]},
            {"alphas": ["1.1", "1"]},
            {"lower": [[1], [0.42]]},
            {"lower": [[], ["1.1"]]},
            {"alphas": [0.76, 0.81]},
            {"units": -1},
            {"total_items": 6},
            {"direction": (0, 0)},
            {"mode": "rotation"},
        ):
            with self.assertRaises(ValueError):
                certify(**(case | edit))


if __name__ == "__main__":
    unittest.main()
