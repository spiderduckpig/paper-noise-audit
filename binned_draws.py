"""Exact fit of one candidate draw sequence to one or more histograms.

All panels use the same location, positive scale, sign, grid and clipping.
Cuts are internal boundaries. An observation exactly on a cut goes right.
See BINNED_DRAWS.md for the derivation and the limits on interpretation.
"""

import argparse
import json
import math
from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
from itertools import accumulate, pairwise
from pathlib import Path

MODES = ("continuous", "floor", "ceil", "nearest", "even", "truncate")
ZERO = Fraction(0)
ONE = Fraction(1)


def _ratio(x):
    """Use exact decimals for printed inputs and exact binary values for draw arrays."""
    if isinstance(x, Fraction):
        return x
    if type(x) in (int, float, str):
        try:
            return Fraction(x)
        except (OverflowError, ValueError, ZeroDivisionError):
            pass
    raise ValueError("Expected a finite number, decimal string or fraction")


def _natural(k, field):
    if type(k) is not int or k < 0:
        raise ValueError(f"{field} must be a nonnegative integer")
    return k


def _generated(spec, n):
    """Generate an explicit simulation candidate."""
    import numpy as np

    if (
        not isinstance(spec, dict)
        or set(spec) - {"engine", "law", "shape", "seed", "skip", "skip_uniforms"}
        or "seed" not in spec
    ):
        raise ValueError(
            "Use a generator with seed, engine, law and optional shape, skip, skip_uniforms"
        )
    engine = spec.get("engine", "legacy")
    if engine not in ("legacy", "default"):
        raise ValueError("Choose legacy or default")
    seed = _natural(spec["seed"], "seed")
    rng = (
        np.random.RandomState(seed)
        if engine == "legacy"
        else np.random.default_rng(seed)
    )
    law = spec.get("law", "normal")
    if law != "gamma" and "shape" in spec:
        raise ValueError("Shape applies only to gamma")
    if law == "gamma":
        shape = float(_ratio(spec.get("shape", 1)))
        if shape <= 0 or not math.isfinite(shape):
            raise ValueError("Use a positive gamma shape")

        def take(m):
            return rng.gamma(shape, size=m)
    else:
        laws = {
            "normal": rng.standard_normal,
            "uniform": rng.random,
            "exponential": rng.standard_exponential,
        }
        if law not in laws:
            raise ValueError("Use normal, uniform, exponential or gamma")
        take = laws[law]
    for key, fn in (("skip_uniforms", rng.random), ("skip", take)):
        skip = _natural(spec.get(key, 0), key)
        while skip:
            block = min(65536, skip)
            fn(block)
            skip -= block
    return take(n).tolist()


@dataclass(frozen=True)
class Rule:
    mode: str
    step: Fraction
    origin: Fraction
    low: Fraction | None
    high: Fraction | None

    @classmethod
    def parse(cls, data):
        mode = data.get("rounding", "continuous")
        if mode not in MODES:
            raise ValueError("Unknown rounding rule")
        if mode == "continuous" and ("step" in data or "origin" in data):
            raise ValueError("Continuous measurements do not use a grid")
        step = _ratio(data.get("step", 1))
        origin = _ratio(data.get("origin", 0))
        if step <= 0:
            raise ValueError("Step must be positive")
        clip = data.get("clip", [None, None])
        if not isinstance(clip, list) or len(clip) != 2:
            raise ValueError("Clip needs [lower, upper] with null for an open end")
        low, high = (None if q is None else _ratio(q) for q in clip)
        if low is not None and high is not None and low > high:
            raise ValueError("Clip limits out of order")
        return cls(mode, step, origin, low, high)

    def threshold(self, cut):
        """Preimage of the region left of cut, as (upper endpoint, includes endpoint)."""
        if self.mode == "continuous":
            return cut, False
        k = math.ceil((cut - self.origin) / self.step)
        edge = self.origin + self.step * k
        if self.mode == "ceil" or (self.mode == "truncate" and k <= 0):
            return edge - self.step, True
        if self.mode in ("nearest", "even"):
            return edge - self.step / 2, self.mode == "even" and k % 2 == 1
        return edge, False

    def apply(self, y):
        """Forward calculation independent of the threshold-based solver."""
        if self.mode != "continuous":
            r = (y - self.origin) / self.step
            if self.mode == "floor":
                k = math.floor(r)
            elif self.mode == "ceil":
                k = math.ceil(r)
            elif self.mode == "nearest":
                k = math.floor(r + ONE / 2)
            elif self.mode == "even":
                k = round(r)
            else:
                k = int(r)
            y = self.origin + k * self.step
        if self.low is not None:
            y = max(self.low, y)
        if self.high is not None:
            y = min(self.high, y)
        return y


@dataclass(frozen=True)
class Panel:
    cuts: tuple
    counts: tuple
    draws: tuple

    @classmethod
    def parse(cls, p):
        if not isinstance(p, dict) or set(p) not in (
            {"cuts", "counts", "draws"},
            {"cuts", "counts", "generator"},
        ):
            raise ValueError(
                "Every panel needs cuts, counts and either draws or generator"
            )
        if not isinstance(p["cuts"], list) or not isinstance(p["counts"], list):
            raise TypeError("Use lists for cuts and counts")
        cuts = tuple(_ratio(t) for t in p["cuts"])
        counts = tuple(_natural(v, "counts") for v in p["counts"])
        n = sum(counts)
        if not n or len(counts) != 1 + len(cuts) or not cuts:
            raise ValueError(
                "Use at least one cut, one more count than cuts and a positive total"
            )
        if any(a >= b for a, b in pairwise(cuts)):
            raise ValueError("Cuts must increase strictly")
        draws = p["draws"] if "draws" in p else _generated(p["generator"], n)
        if not isinstance(draws, list) or len(draws) != n:
            raise ValueError("One draw is needed for each observation")
        return cls(cuts, counts, tuple(sorted(map(_ratio, draws))))

    def forward(self, rule, slope, offset):
        bins = [0] * len(self.counts)
        for z in self.draws:
            bins[bisect_right(self.cuts, rule.apply(offset + slope * z))] += 1
        return bins


@dataclass(frozen=True)
class Line:
    # A bound on the location is intercept - z * scale.
    intercept: Fraction
    z: Fraction
    closed: bool
    source: tuple

    def at(self, s):
        return self.intercept - self.z * s


@dataclass(frozen=True)
class End:
    value: Fraction
    closed: bool
    source: tuple

    def describe(self):
        return {
            "value": str(self.value),
            "inclusive": self.closed,
            "from": list(self.source),
        }


def _interval(lo, hi):
    return {
        "lower": lo.describe() if lo else None,
        "upper": hi.describe() if hi else None,
    }


def _empty(lo, hi):
    if lo is None or hi is None:
        return False
    return lo.value > hi.value or (
        lo.value == hi.value and not (lo.closed and hi.closed)
    )


def _choose(lo, hi):
    if lo is None:
        return hi.value - ONE if hi else ZERO
    if hi is None:
        return lo.value + ONE
    return (lo.value + hi.value) / 2


def _lines(panels, rule, sign, eps):
    lower = []
    upper = []
    for g, p in enumerate(panels, 1):
        n = len(p.draws)
        z = p.draws

        def order(i, z=z):
            return z[i] if sign == 1 else -z[-i - 1]

        for j, (cut, count) in enumerate(zip(p.cuts, accumulate(p.counts)), 1):
            fixed = None
            if rule.low is not None and cut <= rule.low:
                fixed = 0
            if rule.high is not None and cut > rule.high:
                fixed = n
            if fixed is not None:
                if abs(fixed - count) > eps:
                    return (
                        [],
                        [],
                        {
                            "reason": "clip",
                            "panel": g,
                            "cut": j,
                            "forced": fixed,
                            "requested": count,
                        },
                    )
                continue
            t, inclusive = rule.threshold(cut)
            if count + eps < n:
                lower.append(Line(t, order(count + eps), not inclusive, (g, j)))
            if count > eps:
                upper.append(Line(t, order(count - eps - 1), inclusive, (g, j)))
    return lower, upper, None


def _feasible(panels, rule, sign, eps):
    lower, upper, failed = _lines(panels, rule, sign, eps)
    if failed:
        return None, failed
    # Eliminate the common location. Every lower line must be below every upper line.
    lo = End(ZERO, False, ())
    hi = None
    for a in lower:
        for b in upper:
            dz = a.z - b.z
            diff = a.intercept - b.intercept
            closed = a.closed and b.closed
            pair = (a.source, b.source)
            if dz == 0:
                if diff > 0 or (diff == 0 and not closed):
                    return None, {
                        "reason": "parallel",
                        "from": pair,
                        "gap": str(diff),
                        "allows_equality": closed,
                    }
                continue
            t = diff / dz
            if dz > 0:
                if t > lo.value or (t == lo.value and not closed and lo.closed):
                    lo = End(t, closed, pair)
            elif (
                hi is None
                or t < hi.value
                or (t == hi.value and not closed and hi.closed)
            ):
                hi = End(t, closed, pair)
            if _empty(lo, hi):
                return None, {"reason": "incompatible_scales", **_interval(lo, hi)}
    s = _choose(lo, hi)
    bot = max(
        (End(a.at(s), a.closed, a.source) for a in lower),
        key=lambda e: (e.value, not e.closed),
        default=None,
    )
    top = min(
        (End(a.at(s), a.closed, a.source) for a in upper),
        key=lambda e: (e.value, e.closed),
        default=None,
    )
    assert not _empty(bot, top)
    m = _choose(bot, top)
    return {
        "s": s,
        "m": m,
        "scale_interval": _interval(lo, hi),
        "location_at_scale": _interval(bot, top),
    }, None


def _best(panels, rule, sign):
    # Try exact agreement first. Then find the smallest uniform tolerance.
    ans, why = _feasible(panels, rule, sign, 0)
    eps = 0
    if ans is None:
        low = 0
        high = max(len(p.draws) for p in panels)
        while high - low > 1:
            mid = (low + high) // 2
            if _feasible(panels, rule, sign, mid)[0] is None:
                low = mid
            else:
                high = mid
        eps = high
        ans, _ = _feasible(panels, rule, sign, eps)
        _, why = _feasible(panels, rule, sign, eps - 1)
    s = ans.pop("s")
    m = ans.pop("m")
    panels_out = []
    largest = 0
    for p in panels:
        actual = p.forward(rule, s * sign, m)
        residual = list(accumulate(a - c for a, c in zip(actual, p.counts)))[:-1]
        largest = max(largest, max(map(abs, residual)))
        panels_out.append({"reproduced": actual, "cumulative_difference": residual})
    if largest != eps:
        raise ArithmeticError("Forward check disagrees with feasibility calculation")
    return dict(
        direction="increasing" if sign == 1 else "decreasing",
        exact=eps == 0,
        max_cumulative_error=eps,
        scale=str(s),
        location=str(m),
        panels=panels_out,
        conflict_at_one_less=why,
        **ans,
    )


def analyze(data):
    """Return exact rational witnesses and conflicts at one count less tolerance."""
    if not isinstance(data, dict):
        raise TypeError("Supply a JSON object")
    common = {"rounding", "step", "origin", "clip", "reflect"}
    if "panels" in data:
        if (
            set(data) - common - {"panels"}
            or not isinstance(data["panels"], list)
            or not data["panels"]
        ):
            raise ValueError("Use a nonempty panels list and shared transform options")
        raw = data["panels"]
    else:
        raw = [{k: v for k, v in data.items() if k not in common}]
    reflect = data.get("reflect", False)
    if type(reflect) is not bool:
        raise ValueError("Reflect must be a boolean")
    rule = Rule.parse(data)
    panels = [Panel.parse(p) for p in raw]
    options = [_best(panels, rule, 1)]
    if reflect:
        options.append(_best(panels, rule, -1))
    options.sort(key=lambda x: x["max_cumulative_error"])
    return {
        "exact": options[0]["exact"],
        "min_max_cumulative_error": options[0]["max_cumulative_error"],
        "fits": options,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON input, e.g. binned_example.json")
    args = parser.parse_args()
    try:
        source = json.loads(args.input.read_text(encoding="utf-8-sig"), parse_float=str)
        print(json.dumps(analyze(source), indent=2))
    except (ValueError, TypeError, OSError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
