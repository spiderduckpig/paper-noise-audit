"""Check binned_draws by a separate enumeration of affine parameter regions.

Use uv run --locked verify_binned.py. Every test input is synthetic.
The oracle uses forward rounding of every observation. No inverse inequalities,
optimizers, tolerance searches or solver helper functions are used.
"""

from fractions import Fraction as F
from itertools import (
    accumulate,
    combinations,
    combinations_with_replacement,
    pairwise,
    product,
)
from random import Random

from binned_draws import analyze


def forward(y, mode, clip):
    if mode != "continuous":
        r = (4 * y - 1) / 3
        q, rem = divmod(r.numerator, r.denominator)
        if mode == "nearest":
            q += 2 * rem >= r.denominator
        if mode == "even":
            q += 2 * rem > r.denominator or (2 * rem == r.denominator and bool(q % 2))
        if mode == "truncate":
            q += r < 0 and rem != 0
        if mode == "ceil":
            q += rem != 0
        y = F(3 * q + 1, 4)
    if clip:
        return min(F(7, 4), max(-1, y))
    return y


def breaks(cuts, mode, clip):
    if mode == "continuous":
        return set(map(F, cuts))
    # All cuts are between -2 and 2. The grid has origin 1/4 and step 3/4.
    # Every possible index change is on an integer or half integer in grid units.
    result = set()
    for i in range(-12, 13):
        edge = F(3 * i + 2, 8)
        a = forward(edge - F(1, 16), mode, clip)
        b = forward(edge + F(1, 16), mode, clip)
        if any(a < c <= b for c in cuts):
            result.add(edge)
    return result


def points(first, positive=False):
    if positive:
        first = {v for v in first if v > 0} | {F(0)}
    if not first:
        return {F(1)}
    x = sorted(first)
    pts = set(x) | {(a + b) / 2 for a, b in pairwise(x)} | {x[-1] + 1}
    if positive:
        pts.discard(F(0))
    else:
        pts.add(x[0] - 1)
    return pts


def outputs(panels, mode, clip, sign):
    # At a fixed scale, each draw changes bins at a finite set of locations.
    # The order of these changes is fixed between intersections of two lines.
    lines = {
        (b, sign * z)
        for x, cuts in panels
        for b, z in product(breaks(cuts, mode, clip), x)
    }
    knots = {(b - d) / (z - v) for (b, z), (d, v) in combinations(lines, 2) if z != v}
    possible = set()
    for s in points(knots, True):
        for m in points({b - s * z for b, z in lines}):
            stack = []
            for x, cuts in panels:
                y = [forward(m + sign * s * t, mode, clip) for t in x]
                stack.extend(sum(v < c for v in y) for c in cuts)
            possible.add(tuple(stack))
    return possible


def specs(panel, counts):
    x, cuts = panel
    return {"draws": list(x), "cuts": list(cuts), "counts": list(counts)}


def trials(panels, targets, mode, clip):
    all_out = [outputs(panels, mode, clip, sign) for sign in [1, -1]]
    args = {"rounding": mode, "reflect": True}
    if mode != "continuous":
        args.update(origin="1/4", step="3/4")
    if clip:
        args.update(clip=[-1, "7/4"])
    comparisons = 0
    exact = 0
    for cs in targets:
        wanted = tuple(v for counts in cs for v in list(accumulate(counts))[:-1])
        args["panels"] = [specs(p, c) for p, c in zip(panels, cs, strict=True)]
        result = analyze(args)
        for ans in result["fits"]:
            idx = int(ans["direction"] == "decreasing")
            dist = min(
                max(abs(a - b) for a, b in zip(wanted, candidate, strict=True))
                for candidate in all_out[idx]
            )
            actual = ans["max_cumulative_error"]
            if dist != actual:
                raise AssertionError((args, dist, ans))
            exact += int(actual == 0)
            comparisons += 1
            if bool(dist) != (ans["conflict_at_one_less"] is not None):
                raise AssertionError(ans)
    return comparisons, exact


def partitions(n, k):
    for t in combinations_with_replacement(range(n + 1), k - 1):
        yield [b - a for a, b in pairwise([0, *t, n])]


def main():
    sets = 0
    checked = 0
    matched = 0
    rng = Random(79341)
    for mode, clip in product(
        ("floor", "nearest", "continuous", "ceil", "even", "truncate"), (True, False)
    ):
        for draws in combinations_with_replacement(range(-1, 2), 4):
            cuts = [-1, 0, 1, 2]
            for_single = ((c,) for c in partitions(4, 5))
            n, hit = trials([(draws, cuts)], for_single, mode, clip)
            checked += n
            matched += hit
            sets += 1
        for _ in range(4):
            panels = [
                (
                    sorted(rng.choices(range(-2, 4), k=k)),
                    sorted(rng.sample(range(-2, 3), 2)),
                )
                for k in [3, 4]
            ]
            n, hit = trials(
                panels, product(partitions(3, 3), partitions(4, 3)), mode, clip
            )
            checked += n
            matched += hit
            sets += 1
        print(mode, "clipped" if clip else "unclipped", checked, flush=True)
    print(
        f"{checked:,} direction-specific checks across {sets} settings. {matched:,} exact fits."
    )


if __name__ == "__main__":
    main()
