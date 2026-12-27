"""Unit tests for histogram fitting, with exact ties and known counterexamples."""

import json
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

from binned_draws import Rule, analyze

EXAMPLE = json.loads(Path(__file__).with_name("binned_example.json").read_text("utf-8"))


class BinnedTests(unittest.TestCase):
    def test_example(self):
        a, b = analyze(EXAMPLE)["fits"]
        self.assertTrue(a["exact"])
        self.assertEqual(a["panels"][0]["reproduced"], EXAMPLE["counts"])
        self.assertEqual(a["scale_interval"]["lower"]["value"], "25/14")
        self.assertEqual(a["scale_interval"]["upper"]["value"], "200/91")
        self.assertFalse(a["scale_interval"]["upper"]["inclusive"])
        self.assertEqual(b["direction"], "decreasing")
        self.assertEqual(b["max_cumulative_error"], 1)
        self.assertIsNotNone(b["conflict_at_one_less"])

    def test_reflection_can_be_required(self):
        fit = analyze({**EXAMPLE, "counts": [5, 3, 5, 4, 2, 1]})
        self.assertEqual([r["max_cumulative_error"] for r in fit["fits"]], [0, 1])
        self.assertEqual(fit["fits"][0]["direction"], "decreasing")

    def test_all_observations_tied(self):
        q = analyze({"cuts": [0, 1], "counts": [5, 1, 4], "draws": [1] * 10})
        self.assertEqual(q["min_max_cumulative_error"], 5)
        self.assertEqual(q["fits"][0]["conflict_at_one_less"]["reason"], "parallel")

    def test_closed_point_can_be_the_only_scale(self):
        args = {"cuts": [1, 2, 3], "counts": [1, 0, 2, 0], "draws": [0, 1, 2]}
        a = analyze({**args, "rounding": "even"})["fits"][0]
        self.assertEqual(a["location"], "1/2")
        self.assertEqual(a["scale"], "1")
        self.assertTrue(a["exact"])
        for end in a["scale_interval"].values():
            self.assertTrue(end["inclusive"])
            self.assertEqual(end["value"], "1")
        for mode in ("nearest", "continuous", "ceil", "floor", "truncate"):
            b = analyze({**args, "rounding": mode})["fits"][0]
            self.assertFalse(b["exact"])
            self.assertEqual(b["conflict_at_one_less"]["reason"], "incompatible_scales")

    def test_clip_fixed(self):
        data = {"draws": [1, 2, 3], "cuts": [1, 2], "counts": [1, 0, 2], "clip": [1, 1]}
        ans = analyze(data)["fits"][0]
        self.assertEqual(ans["panels"][0]["reproduced"], [0, 3, 0])
        self.assertEqual(ans["max_cumulative_error"], 2)
        self.assertEqual(ans["conflict_at_one_less"]["reason"], "clip")
        self.assertIsNone(ans["location_at_scale"]["upper"])
        self.assertTrue(analyze({**data, "counts": [0, 3, 0]})["exact"])

    def test_common_transform_required_across_panels(self):
        a = {"draws": [0, 1, 3], "cuts": [1, 2], "counts": [0, 3, 0]}
        b = {"draws": [0, 1, 3], "cuts": [1, 2], "counts": [2, 0, 1]}
        self.assertTrue(analyze(a)["exact"] and analyze(b)["exact"])
        q = analyze({"panels": [a, b], "reflect": True})
        self.assertFalse(q["exact"])
        self.assertEqual(q["min_max_cumulative_error"], 1)
        for fit in q["fits"]:
            self.assertEqual(
                fit["panels"][0]["reproduced"], fit["panels"][1]["reproduced"]
            )

    def test_exact_decimals_and_grid_origin(self):
        data = {
            "cuts": ["1/20", "0.3", "0.305", "0.6"],
            "counts": [0, 2, 0, 1, 0],
            "draws": [0, 1, 2],
            "step": "0.1",
            "origin": "1/20",
            "rounding": "floor",
        }
        self.assertTrue(analyze(data)["exact"])
        self.assertFalse(analyze({**data, "counts": [0, 0, 1, 2, 0]})["exact"])

    def test_negative_and_positive_tie_rules(self):
        for mode, expected in (
            ("truncate", [-1, 0, 0, 1]),
            ("even", [-2, 0, 0, 2]),
            ("nearest", [-1, 0, 1, 2]),
            ("ceil", [-1, 0, 1, 2]),
            ("floor", [-2, -1, 0, 1]),
        ):
            rule = Rule.parse({"rounding": mode})
            self.assertEqual(
                [rule.apply(Fraction(i, 2)) for i in [-3, -1, 1, 3]], expected
            )

    def test_generation_offsets(self):
        for engine in ("legacy", "default"):
            for law in ("normal", "uniform", "exponential", "gamma"):
                rng = (
                    np.random.RandomState(791)
                    if engine == "legacy"
                    else np.random.default_rng(791)
                )
                rng.random(53)
                sample = {
                    "normal": rng.standard_normal,
                    "uniform": rng.random,
                    "exponential": rng.standard_exponential,
                    "gamma": lambda n, rng=rng: rng.gamma(2.5, size=n),
                }
                z = sample[law](144)[13:]
                seed = {
                    "engine": engine,
                    "law": law,
                    "seed": 791,
                    "skip": 13,
                    "skip_uniforms": 53,
                }
                if law == "gamma":
                    seed["shape"] = "5/2"
                edges = np.quantile(z, np.arange(1, 10) / 10).tolist()
                counts = np.bincount(
                    np.searchsorted(edges, z, side="right"), minlength=10
                ).tolist()
                opt = {"cuts": edges, "counts": counts}
                direct = analyze({**opt, "draws": z.tolist()})
                self.assertTrue(direct["exact"])
                self.assertEqual(analyze({**opt, "generator": seed}), direct)

    def test_invalid(self):
        for update in (
            {"cuts": []},
            {"cuts": [0, 1, 2, 4, 4]},
            {"counts": [1.0, 2, 3, 4, 5, 5]},
            {"counts": [True, 2, 3, 4, 5, 5]},
            {"counts": [-1, 2, 3, 4, 5, 7]},
            {"counts": [0] * 6},
            {"draws": [float("inf")] * 20},
            {"draws": [0] * 18},
            {"reflect": 1},
            {"step": 0},
            {"clip": [1, 0]},
            {"clip": [0]},
            {"rounding": "guess"},
            {"generator": {}},
            {"other": 0},
        ):
            with (
                self.subTest(update=update),
                self.assertRaises((ValueError, TypeError)),
            ):
                analyze({**EXAMPLE, **update})
        for spec in (
            {"seed": 1, "law": "guess"},
            {"seed": False},
            {"seed": 1, "skip": -2},
            {"seed": 2, "engine": "other"},
            {"seed": 1, "shape": 1},
            {"seed": 1, "law": "gamma", "shape": 0},
        ):
            with self.assertRaises((ValueError, TypeError)):
                analyze({"generator": spec, "cuts": [2], "counts": [1, 2]})


if __name__ == "__main__":
    unittest.main()
