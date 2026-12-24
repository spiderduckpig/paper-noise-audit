"""Fast checks offline. Run from the project directory with uv run python -m unittest."""

import unittest

import numpy as np

import replay_advertising
import replay_buying
import replay_buying_original as original
import replay_screening as screening
import replay_teacher
import replay_usage as usage
import row_order
from checks import fit_ordinal
from long_offsets import sweep
from measure_seeds import extract
from replay_advertising import digest
from rng_catalog import r_normal, r_uniform
from scan import Bank, nearby
from sources import CACHE, CATALOG, book, source


class Evidence(unittest.TestCase):
    def test_continuous_stream(self):
        _, pre, weeks = usage.reproduce()
        np.testing.assert_array_equal(pre, replay_teacher.reproduce())
        self.assertEqual(usage.log_digest(weeks), usage.LOG_HASH)
        self.assertEqual(sum(len(p) for p, _ in weeks), 459)
        for i, (p, d) in enumerate(weeks, 1):
            self.assertEqual(len(p) - len(set(p)), usage.EXTRAS.get(i, 0))
            self.assertEqual(d.shape, (len(p), 10))
            np.testing.assert_array_equal(d[:, 1], d[:, 2] + d[:, 3])
            self.assertTrue(np.all(d[:, 4] + d[:, 5] <= d[:, 2]))
            np.testing.assert_array_equal(d[:, 4] > 0, d[:, 6] > 0)
        self.assertNotEqual(usage.log_digest(usage.reproduce(11, 1)[2]), usage.LOG_HASH)

    def test_usage_arithmetic(self):
        from audit_usage import flags, trend

        sessions = usage.reproduce()[2]
        out = flags(sessions)
        self.assertEqual(out["adaptive"]["compatible_session_counts"], [])
        self.assertEqual(out["analytics"]["compatible_session_counts"], [])
        self.assertEqual(out["toolkit"]["compatible_session_counts"], [73])
        check = trend(np.array([len(p) for p, _ in sessions]))
        self.assertAlmostEqual(check["slope"], 0.1514705882352941)
        self.assertTrue(check["p"] > 0.4 and check["p_bounds_with_rounding"][1] < 0.05)

    def test_raw_positions(self):
        p, kinds, z = screening.generate_exclusions()
        self.assertEqual(len(set(p)), 54)
        self.assertEqual(kinds.count("constant"), 15)
        self.assertEqual(digest(z), screening.EXPECTED_REMOVED)
        self.assertEqual(np.sum(z == 0), 243)
        keep = np.ones(617, bool)
        keep[p] = False
        x = screening.reproduce()
        self.assertEqual(digest(x), screening.EXPECTED)
        self.assertEqual(np.count_nonzero(x), 21969)
        np.testing.assert_array_equal(
            x[screening.qualified_mask()][keep], replay_advertising.reproduce()
        )

    def test_buying_permutation(self):
        p = original.order()
        np.testing.assert_array_equal(np.sort(p), np.arange(589))
        self.assertEqual(np.sum(p == original.order(total=589)), 34)
        self.assertEqual(digest(original.complete()), original.EXPECTED_ALL)
        y = np.column_stack([original.profiles(), replay_buying.reproduce()])
        self.assertEqual(digest(y), original.EXPECTED_REVISED)

    def test_invariance(self):
        y = original.reproduce()
        f = row_order.fingerprint(y)[0]
        np.testing.assert_allclose(f, row_order.fingerprint(y[::-1])[0], atol=1e-12)
        result = row_order.scan(y, [0, 42, 100, 123], max_skip=10, gaps=(0, 1))
        top = result[0]
        self.assertEqual(
            (top["family"], top["seed"], top["skip_blocks"], top["gap"]),
            ("legacy", 100, 7, 0),
        )

    def test_complete_cleaned(self):
        y = replay_advertising.cleaned()
        self.assertEqual(y.shape, (563, 49))
        self.assertEqual(digest(y), replay_advertising.EXPECTED_ALL)
        self.assertEqual((y.std(0) > 0).sum(), 44)
        self.assertTrue(np.array_equal(y[:, 5:41], replay_advertising.reproduce()))
        rng = np.random.RandomState(42)
        rng.random_sample(32796)
        # Use the categorical sampler and probabilities as an independent implementation.
        for j, c in enumerate(replay_advertising.PERCENT):
            p = np.diff([0, *c, 100]) / 100
            z = rng.choice(np.arange(1, len(p) + 1), len(y), p=p)
            np.testing.assert_array_equal(y[:, j + 41], z)

    def test_late_offsets(self):
        rng = np.random.default_rng(680125)
        x = rng.normal(size=37004)
        t = np.c_[x[32796:33359], -np.exp(0.1 * x[-563:][::-1])]
        hits = list(sweep(t, x))
        self.assertTrue(
            any(j == 0 and d == 1 and s == 32796 and r > 0.9999 for j, d, s, r in hits)
        )
        self.assertTrue(
            any(
                j == 1 and d == -1 and s == len(x) - 563 and r < -0.98
                for j, d, s, r in hits
            )
        )

    def test_primary(self):
        for mod, shape in [
            (replay_teacher, (120, 24)),
            (replay_buying, (589, 31)),
            (original, (589, 27)),
            (replay_advertising, (563, 36)),
        ]:
            y = mod.reproduce()
            self.assertEqual(y.shape, shape)
            self.assertEqual(digest(y), mod.EXPECTED)
            self.assertEqual((y.min(), y.max()), (1, 5))

    def test_r(self):
        np.testing.assert_allclose(
            r_uniform(123, 5),
            [0.28757752, 0.78830514, 0.40897692, 0.8830174, 0.94046728],
            atol=1e-7,
        )
        np.testing.assert_allclose(
            r_normal(123, 5),
            [-0.56047565, -0.23017749, 1.55870831, 0.07050839, 0.12928774],
            atol=1e-7,
        )

    def test_transforms(self):
        q = np.random.RandomState(42).normal(size=270)
        diff = np.r_[0, q[1:201]].cumsum()
        r = r_normal(123, 201)
        fields = [
            (0, 4 - 2 * q[5:206][::-1], False),
            (1, diff, False),
            (2, np.exp(r * 2), False),
        ]
        hits = Bank(True, [42, 123]).probe(201, fields)
        self.assertTrue(
            any(
                h["column"] == 0
                and h["direction"] == -1
                and h["offset"] == 5
                and h["r"] < -0.99
                for h in hits
            )
        )
        self.assertTrue(
            any(
                h["column"] == 1
                and h["transform"] == "dif"
                and h["offset"] == 1
                and h["r"] > 0.99
                for h in hits
            )
        )
        self.assertTrue(
            any(
                h["column"] == 2
                and h["kind"] == "R.Z"
                and h["transform"] == "log"
                and h["r"] > 0.99
                for h in hits
            )
        )
        self.assertTrue({24, 41, 42, 43, 4294967253} <= set(nearby([42])))

    def test_code_extract(self):
        valid, calls = extract(
            "np.random.seed(0)\ntrain_test_split(x,random_state=42)\n# random.seed(99)"
        )
        self.assertTrue(valid)
        self.assertEqual([t[3] for t in calls], [0, 42])
        self.assertEqual(
            extract('np.random.default_rng(n)\nprint("random.seed(123)")')[1], []
        )

    def test_fit(self):
        z = np.arange(10)[:, None]
        y = np.where(z[:, 0] < 4, 1, 5)
        _w, _cut, lv, m = fit_ordinal(y, z)
        self.assertGreater(m, 0)
        self.assertEqual(lv.tolist(), [1, 5])
        self.assertLess(fit_ordinal(np.tile([1, 5], 5), z)[-1], 0)

    def test_local_sources_if_present(self):
        # A clean checkout can run the forward scripts without source files.
        for k, ref in CATALOG.items():
            if (CACHE / ref["path"]).exists():
                source(k)
        if (CACHE / CATALOG["ads_clean"]["path"]).exists():
            np.testing.assert_array_equal(
                np.array(book("ads_clean")[1:]), replay_advertising.cleaned()
            )
        if (CACHE / CATALOG["ads_raw"]["path"]).exists():
            grid = [
                [0 if v is None else v for v in r[6:42]] for r in book("ads_raw")[1:]
            ]
            np.testing.assert_array_equal(grid, screening.reproduce())
        if (CACHE / CATALOG["teach"]["path"]).exists():
            from audit_usage import compare

            self.assertEqual(usage.log_digest(compare()), usage.LOG_HASH)
        tests = [
            ("ads_clean", replay_advertising, slice(5, 41)),
            ("buy_new", replay_buying, slice(7, None)),
            ("buy_old", original, slice(7, None)),
            ("teach", replay_teacher, slice(1, None)),
        ]
        for k, mod, col in tests:
            if (CACHE / CATALOG[k]["path"]).exists():
                data = book(k, 3 if k == "teach" else 0)
                self.assertTrue(
                    np.array_equal(
                        np.asarray([r[col] for r in data[1:]], int), mod.reproduce()
                    )
                )


if __name__ == "__main__":
    unittest.main()
