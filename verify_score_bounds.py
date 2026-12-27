"""Check the band algorithm against a direct binary optimization of all pairwise ranks.

Run with uv run --locked verify_score_bounds.py. No data or network is needed.
"""

import argparse
import random
from collections import Counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from score_bands import check


def reference(data, swap=False):
    """Use one variable per binary answer and two comparisons per cross-group pair."""
    g, h = ("cases", "controls") if not swap else ("controls", "cases")
    ca, cb = data["case_caps"], data["control_caps"]
    if swap:
        ca, cb = cb, ca
    rows = [
        (b["low"], b["high"])
        for tag in (g, h)
        for b in data["bands"]
        for _ in range(b[tag])
    ]
    a = sum(b[g] for b in data["bands"])
    n, m = len(rows), len(ca)
    nv = n * m + 2 * a * (n - a)
    idx = []
    col = []
    values = []
    lo = []
    hi = []

    def condition(entries, l, u):
        for j, v in entries:
            idx.append(len(lo))
            col.append(j)
            values.append(v)
        lo.append(l)
        hi.append(u)

    for i, (l, u) in enumerate(rows):
        condition(((i * m + j, 1) for j in range(m)), l, u)
    for ids, caps in ((range(a), ca), (range(a, n), cb)):
        for j, k in enumerate(caps):
            condition(((i * m + j, 1) for i in ids), 0, k)
    # A tie earns one successful comparison. A strict win earns two.
    pos = n * m
    for x in range(a):
        for y in range(a, n):
            delta = [(x * m + j, 1) for j in range(m)] + [
                (y * m + j, -1) for j in range(m)
            ]
            for threshold in (0, 1):
                # b is one iff delta >= threshold.
                condition(delta + [(pos, -m - 1)], threshold - m - 1, threshold - 1)
                pos += 1

    assert pos == nv
    mat = coo_matrix((values, (idx, col)), shape=(len(lo), nv)).tocsc()
    c = np.r_[np.zeros(n * m), -np.ones(nv - n * m)]
    answer = milp(
        c,
        integrality=np.ones(nv),
        bounds=Bounds(0.0, 1.0),
        constraints=LinearConstraint(mat, lo, hi),
        options={"mip_rel_gap": 0.0},
    )
    if answer.status == 2:
        return None
    if not answer.success:
        raise RuntimeError(answer.message)
    if abs(answer.fun - round(answer.fun)) > 1e-5:
        raise ArithmeticError(answer.fun)
    return -round(answer.fun)


def examples(seed, count):
    rng = random.Random(seed)
    for i in range(count):
        m = rng.randint(1, 9)
        ends = [j for j in range(m) if rng.random() < 0.38] + [m]
        rows = [
            {"low": a, "high": b, "cases": 0, "controls": 0}
            for a, b in zip([0] + [v + 1 for v in ends], ends)
        ]
        data = {"bands": rows}
        for name, key in (("cases", "case_caps"), ("controls", "control_caps")):
            n = rng.randint(1, 5)
            totals = [0] * m
            for _ in range(n):
                pts = rng.randint(0, m)
                for k in rng.sample(range(m), pts):
                    totals[k] += 1
                next(r for r in rows if r["low"] <= pts <= r["high"])[name] += 1
            if i % 3 == 0:
                cap = [rng.randint(0, n) for j in totals]
            elif i % 3 == 1:
                cap = totals
            else:
                cap = [rng.randint(j, n) for j in totals]
            data[key] = cap
        yield data


def verify(seed, count):
    stats = Counter()
    for data in examples(seed, count):
        found = check(data)
        high = reference(data)
        if high is None:
            if found["status"] != "infeasible":
                raise AssertionError((data, found))
        else:
            total = (
                2
                * sum(r["cases"] for r in data["bands"])
                * sum(r["controls"] for r in data["bands"])
            )
            low = total - reference(data, True)
            if found["status"] != "feasible" or (low, high, total) != (
                found["low"],
                found["high"],
                found["denominator"],
            ):
                raise AssertionError((data, found, low, high))
        stats[found["status"]] += 1
    print("Rechecked", sum(stats.values()), dict(stats))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, default=12073)
    cli.add_argument("--count", type=int, default=512)
    args = cli.parse_args()
    verify(args.seed, args.count)
