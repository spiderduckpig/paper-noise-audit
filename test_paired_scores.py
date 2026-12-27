"""Synthetic comparisons for the two-file consistency check."""

import itertools
import random
import statistics
import unittest
from fractions import Fraction

from paired_scores import Summary, check_choices, example, rounding_interval


def accepts(group, assignment):
    """Direct sample moments with exact deviations, independent of pruning."""
    scores = [
        a if a == b or assignment[i] == 1 else b for i, a, b in group.observations
    ]
    m = Fraction(sum(scores), len(scores))
    lo, hi = rounding_interval(group.mean)
    if not lo <= m <= hi:
        return False
    if group.sd is None:
        return True
    lo, hi = rounding_interval(group.sd)
    v = sum((y - m) ** 2 for y in scores) / (len(scores) - 1)
    return max(0, lo) ** 2 <= v <= hi**2


def oracle(groups):
    pos = sorted({i for g in groups for i, a, b in g.observations if a != b})
    count = 0
    choices = dict.fromkeys(pos, 0)
    for candidate in itertools.product((1, 2), repeat=len(pos)):
        d = dict(zip(pos, candidate, strict=True))
        if all(accepts(group, d) for group in groups):
            count += 1
            for i, v in d.items():
                choices[i] |= v
    return count, choices


class PairedScoreTests(unittest.TestCase):
    def test_display_precision(self):
        self.assertEqual(
            rounding_interval("1.20"), (Fraction(239, 200), Fraction(241, 200))
        )
        self.assertEqual(
            rounding_interval("-.5"), (Fraction(-11, 20), Fraction(-9, 20))
        )
        self.assertEqual(rounding_interval("-0"), (Fraction(-1, 2), Fraction(1, 2)))
        for bad in ("1e3", "NaN", "0.", "-", "3/4", " 20", 0.9, None):
            with self.assertRaises(ValueError):
                rounding_interval(bad)

    def test_fixed_and_ties(self):
        # The mean 0.125 is exactly halfway. Either tie direction is allowed.
        obs = tuple((i, int(i == 0), int(i == 0)) for i in range(8))
        for display in (".12", ".13"):
            self.assertEqual(
                check_choices([Summary("", obs, display)]).status, "feasible"
            )
        self.assertEqual(check_choices([Summary("", obs, ".120")]).status, "impossible")
        z = Summary("constant", ((0, 3, 3), (1, 3, 3)), "3.00", "0.000")
        self.assertEqual(check_choices([z]).solutions, 1)

    def test_rejects_invalid_comparisons(self):
        bad = [
            (),
            ((1, 0, 1), (1, 1, 3)),
            ((-1, 0, 2),),
            ((0, 0.0, 1),),
            ((1, True, 2),),
        ]
        for obs in bad:
            with self.assertRaises((ValueError, TypeError)):
                Summary("", obs, "1.0")
        for obs in [((0, 1, 1),), ((0, 1, 1), (1, 1, 1))]:
            with self.assertRaises(ValueError):
                Summary("", obs, "1", "-0.5")
        with self.assertRaises(ValueError):
            Summary("", ((0, 1, 1),), "1", "0")
        with self.assertRaises(ValueError):
            check_choices([])
        with self.assertRaises(ValueError):
            check_choices([Summary("", ((0, 0, 1),), "1")], exact_limit=17)

    def test_not_all_results_are_proofs(self):
        # Each pair must differ. No binary assignment can satisfy an odd cycle.
        groups = [
            Summary(str(i), ((i, 0, 1), ((i + 1) % 3, 0, 1)), ".50") for i in range(3)
        ]
        self.assertEqual(check_choices(groups).status, "unresolved")
        self.assertEqual(check_choices(groups, exact_limit=3).status, "impossible")
        self.assertEqual(check_choices(groups[:2], exact_limit=3).solutions, 2)

    def test_one_row_choice_spans_several_outcomes(self):
        x = Summary("positive", ((17, 2, 8),), "2")
        y = Summary("negative", ((17, -10, -3),), "-3")
        self.assertEqual(check_choices([x, y]).status, "impossible")
        self.assertEqual(check_choices([x]).counts["requires_A"], 1)

    def test_example(self):
        results = example()
        self.assertEqual(results["Subgroups"].counts["requires_A"], 4)
        self.assertEqual(results["Overall"].counts["requires_B"], 4)
        self.assertEqual(results["Together"].status, "impossible")

    def test_sd_separates_equal_rounded_means(self):
        x = ((0, 0, 2), (1, 2, 0), (2, 1, 1))
        res = check_choices([Summary("", x, "1.0", "1.00")], exact_limit=2)
        self.assertEqual(res.solutions, 2)
        self.assertEqual(res.counts["open"], 2)
        self.assertEqual(
            check_choices([Summary("", x, "1.0", "0.0")], exact_limit=2).solutions, 0
        )
        x = ((0, 1, 2), (1, 3, 3), (2, 3, 3))
        self.assertEqual(check_choices([Summary("", x, "2", "0.58")]).solutions, 0)
        q = ((0, 1, 2), (1, 4, 4), (2, 4, 4), (3, 3, 3))
        self.assertEqual(
            check_choices([Summary("", q, "3", "0.96")]).counts["requires_B"], 1
        )

    def test_against_direct_enumeration(self):
        rng = random.Random(7495)
        for trial in range(320):
            n = rng.randint(2, 8)
            truth = [rng.choice((1, 2)) for _ in range(n)]
            groups = []
            for j in range(rng.randint(1, 4)):
                idx = rng.sample(range(n), rng.randint(2, n))
                obs = tuple((i, rng.randint(-4, 6), rng.randint(-4, 6)) for i in idx)
                values = [v[truth[v[0]]] for v in obs]
                if trial % 2:
                    values[-1] += rng.choice((-2, -1, 1, 2))
                m, d = rng.randrange(3), rng.randrange(4)
                mean = f"{statistics.mean(values):.{m}f}"
                sd = f"{statistics.stdev(values):.{d}f}" if rng.randrange(3) else None
                groups.append(Summary(str(j), obs, mean, sd))
            count, allowed = oracle(groups)
            exact = check_choices(groups, exact_limit=8)
            relaxed = check_choices(reversed(groups))
            self.assertEqual(count, exact.solutions)
            if trial % 2 == 0:
                self.assertGreater(count, 0)
            if count:
                self.assertEqual(exact.status, "feasible")
                self.assertEqual(dict(exact.masks), allowed)
                self.assertNotEqual(relaxed.status, "impossible")
                for i, mask in relaxed.masks:
                    self.assertEqual(mask & allowed[i], allowed[i])
            else:
                self.assertEqual(exact.status, "impossible")
                self.assertNotEqual(relaxed.status, "feasible")
            self.assertEqual(relaxed, check_choices(groups))


if __name__ == "__main__":
    unittest.main()
