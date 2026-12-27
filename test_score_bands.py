"""Independent checks for grouped binary score bounds."""

import json
import unittest
from collections import Counter, defaultdict
from itertools import combinations_with_replacement, product
from pathlib import Path

from score_bands import check


def rankings(a, b):
    return sum((x > y) * 2 + (x == y) for x in a for y in b)


def samples(m, n):
    """Enumerate every n by m binary matrix, with no feasibility shortcuts."""
    for rows in product(list(product((0, 1), repeat=m)), repeat=n):
        yield tuple(map(sum, zip(*rows))), tuple(sorted(map(sum, rows)))


def partitions(m):
    for gaps in product((False, True), repeat=m):
        end = [i for i, gap in enumerate(gaps) if gap] + [m]
        yield list(zip([0] + [x + 1 for x in end[:-1]], end))


def all_histograms(partition, n):
    for seq in combinations_with_replacement(range(len(partition)), n):
        c = Counter(seq)
        yield tuple(c[i] for i in range(len(partition)))


def data_for(partition, a, b):
    (na, ca), (nb, cb) = a, b
    return {
        "bands": [
            {"low": lo, "high": hi, "cases": x, "controls": y}
            for (lo, hi), x, y in zip(partition, na, nb)
        ],
        "case_caps": list(ca),
        "control_caps": list(cb),
    }


def audit(m, n):
    """All band histograms and all caps up to relabeling the items within each side."""
    matrices = list(samples(m, n))
    total = valid = 0
    for part in partitions(m):
        eligible = defaultdict(set)
        options = []
        for cap in combinations_with_replacement(range(n + 1), m):
            options.extend((nums, cap) for nums in all_histograms(part, n))
            for sums, scores in matrices:
                if all(x <= y for x, y in zip(sums, cap)):
                    groups = tuple(
                        sum(lo <= x <= hi for x in scores) for lo, hi in part
                    )
                    eligible[groups, cap].add(scores)

        for a, b in product(options, repeat=2):
            total += 1
            data = data_for(part, a, b)
            got = check(data)
            areas = [rankings(u, v) for u in eligible[a] for v in eligible[b]]
            if bool(areas) != (got["status"] == "feasible"):
                raise AssertionError((data, areas, got))
            if areas:
                valid += 1
                if (min(areas), max(areas), 2 * n * n) != (
                    got["low"],
                    got["high"],
                    got["denominator"],
                ):
                    raise AssertionError((data, areas, got))
    return total, valid


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.example = json.loads(
            Path(__file__).with_name("score_example.json").read_text("utf8")
        )

    def test_all_small_matrices(self):
        total, possible = audit(3, 2)
        self.assertGreater(total, 20000)
        self.assertTrue(0 < possible < total)

    def test_example(self):
        r = check(self.example)
        self.assertEqual((r["low"], r["high"], r["denominator"]), (893, 1050, 1200))
        self.assertEqual(r["display"], "outside")
        self.assertEqual(r["cases"]["lifts"], [3, 3, 0])
        self.assertEqual(r["controls"]["lifts"], [0, 7, 0])

    def test_caps_same_total(self):
        self.example["control_caps"] = [15, 12, 2, 0, 0]
        r = check(self.example)
        self.assertEqual(r["status"], "infeasible")
        self.assertEqual([v["slack"] for v in r["controls"]["cuts"]], [7, 2, 0, -1, 0])

    def test_exact_rounding(self):
        data = data_for([(0, 1)], ((1,), (1,)), ((1,), (1,)))
        for auc in ("0.0", "1.00", ".500"):
            self.assertEqual(check(dict(data, auc=auc))["display"], "overlap")
        self.assertEqual(check(dict(data, auc="0.333"))["display"], "off_grid")
        data["case_caps"] = [0]
        self.assertEqual(check(dict(data, auc="0.51"))["display"], "outside")

    def test_rounding_can_touch(self):
        d = data_for([(0, 0), (1, 1)], ((1, 1), (1,)), ((2, 0), (0,)))
        r = check(dict(d, auc="0.8"))
        self.assertEqual(r["upper_auc"], 0.75)
        self.assertEqual(r["display"], "overlap")

    def test_empty_middle_band(self):
        data = data_for(
            [(0, 0), (1, 1), (2, 2)], ((0, 0, 2), (2, 2)), ((2, 0, 0), (0, 0))
        )
        got = check(data)
        self.assertEqual(got["upper_auc"], got["lower_auc"])
        self.assertEqual(got["upper_auc"], 1.0)

    def test_reject_mistakes(self):
        for key, val in [
            ("bands", []),
            ("case_caps", [1]),
            ("auc", 0.9),
            ("auc", "2.00"),
            ("control_caps", [10, 31, 1, 0, 0]),
            ("case_caps", [0, 2, -1, 2, 0]),
            ("case_caps", [0, True, 2, 1, 3]),
            ("extra", 1),
        ]:
            with self.subTest(key=key, val=val), self.assertRaises(ValueError):
                check({**self.example, key: val})
        self.example["bands"][1]["low"] = 3
        with self.assertRaises(ValueError):
            check(self.example)


if __name__ == "__main__":
    unittest.main()
