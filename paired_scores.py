"""Check rounded summaries against pairs of aligned integer score files.

A truth-seeking experiment in scientific literature review. A contradiction
concerns the supplied inputs and assumptions. It does not establish intent.
The built-in example uses only invented values.
"""

from __future__ import annotations

import itertools
import math
import operator
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Literal

# Each triple gives a nonnegative row position and two possible scores.
Observation = tuple[int, int, int]


def _integer(x: int) -> int:
    if isinstance(x, bool):
        raise TypeError("Expected an integer score or row position")
    return operator.index(x)


def rounding_interval(display: str) -> tuple[Fraction, Fraction]:
    """Closed interval for nearest rounding, including either tie convention."""
    if not isinstance(display, str) or not re.fullmatch(
        r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", display
    ):
        raise ValueError("Supply a decimal string exactly as displayed, e.g. '1.20'")
    places = len(display.partition(".")[2])
    center = Fraction(display)
    half = Fraction(1, 2 * 10**places)
    return center - half, center + half


@dataclass(frozen=True)
class Summary:
    """One printed mean and optional sample SD, for one fixed group and score.

    Use the same row positions for all summaries. Scores may change across
    outcomes, but a single row must use the same file throughout the analysis.
    """

    label: str
    observations: tuple[Observation, ...] = field(repr=False)
    mean: str
    sd: str | None = None
    _sums: tuple[int, int] = field(init=False, repr=False)
    _spread: tuple[int, int] | None = field(init=False, repr=False)

    def __post_init__(self):
        obs = tuple(
            (_integer(i), _integer(a), _integer(b)) for i, a, b in self.observations
        )
        object.__setattr__(self, "observations", obs)
        n = len(obs)
        if not n or len({i for i, _, _ in obs}) != n or any(i < 0 for i, _, _ in obs):
            raise ValueError("A group requires distinct, nonnegative row positions")
        lo, hi = rounding_interval(self.mean)
        object.__setattr__(self, "_sums", (math.ceil(n * lo), math.floor(n * hi)))
        spread = None
        if self.sd is not None:
            lo, hi = rounding_interval(self.sd)
            if n < 2 or lo + hi < 0:
                raise ValueError(
                    "A sample SD requires two or more rows and a nonnegative value"
                )
            scale = n * (n - 1)
            spread = math.ceil(scale * max(0, lo) ** 2), math.floor(scale * hi**2)
        object.__setattr__(self, "_spread", spread)

    def _possible(self, slo: int, shi: int, qlo: int, qhi: int) -> bool:
        lo = max(slo, self._sums[0])
        hi = min(shi, self._sums[1])
        if lo > hi:
            return False
        if self._spread is None:
            return True
        n = len(self.observations)
        # n*Q - S**2 = n*(n-1)*s**2. S and Q need not reach their
        # respective extrema together. Independent ranges only loosen the test.
        smallest = 0 if lo <= 0 <= hi else min(lo * lo, hi * hi)
        largest = max(lo * lo, hi * hi)
        low, high = self._spread
        return max(low, n * qlo - largest) <= min(high, n * qhi - smallest)

    def _prune(self, choices: dict[int, int], updates: dict[int, int]) -> bool:
        slo = shi = qlo = qhi = 0
        pending = []
        for i, a, b in self.observations:
            mask = choices.get(i, 3)
            if mask == 1 or a == b:
                b = a
            elif mask == 2:
                a = b
            lo, hi = min(a, b), max(a, b)
            low_sq, high_sq = min(a * a, b * b), max(a * a, b * b)
            slo += lo
            shi += hi
            qlo += low_sq
            qhi += high_sq
            if a != b:
                pending.append((i, a, b, lo, hi, low_sq, high_sq))
        if not self._possible(slo, shi, qlo, qhi):
            return False
        for i, a, b, lo, hi, low_sq, high_sq in pending:
            for mask, score in ((1, a), (2, b)):
                if not self._possible(
                    slo - lo + score,
                    shi - hi + score,
                    qlo - low_sq + score * score,
                    qhi - high_sq + score * score,
                ):
                    updates[i] &= 3 ^ mask
                    if not updates[i]:
                        return False
        return True


@dataclass(frozen=True)
class ChoiceCheck:
    """Masks 1, 2 and 3 allow A alone, B alone and either respectively.

    Rows with equal scores in all summaries are omitted. Counts describe
    the tested alternatives. No contributor information is printed.
    """

    status: Literal["impossible", "feasible", "unresolved"]
    masks: tuple[tuple[int, int], ...] = field(repr=False)
    passes: tuple[int, ...]
    solutions: int | None

    @property
    def counts(self) -> dict[str, int]:
        """If impossible, no choice counts are returned."""
        if self.status == "impossible":
            return {}
        return {
            label: sum(1 for _, v in self.masks if v == m)
            for m, label in ((1, "requires_A"), (2, "requires_B"), (3, "open"))
        }


def check_choices(summaries: Iterable[Summary], *, exact_limit: int = 0) -> ChoiceCheck:
    """Prune impossible row choices, optionally testing all remaining mixtures.

    The default skips enumeration unless no alternatives remain. An impossible
    result is a contradiction under the assumptions. An unresolved result
    identifies necessary choices only, without certifying a common solution.
    """
    groups = tuple(summaries)
    exact_limit = _integer(exact_limit)
    if not groups or not 0 <= exact_limit <= 16:
        raise ValueError("Supply summaries and an enumeration limit from 0 to 16")
    masks = {i: 3 for g in groups for i, a, b in g.observations if a != b}
    counts = []
    while True:
        trial = masks.copy()
        if not all(g._prune(masks, trial) for g in groups):
            return ChoiceCheck("impossible", (), tuple(counts), 0)
        changed = sum(v != masks[i] for i, v in trial.items())
        if not changed:
            break
        counts.append(changed)
        masks = trial
    open_rows = [i for i, m in masks.items() if m == 3]
    if len(open_rows) > exact_limit:
        return ChoiceCheck(
            "unresolved", tuple(sorted(masks.items())), tuple(counts), None
        )
    union = dict.fromkeys(masks, 0)
    solutions = 0
    for vector in itertools.product((1, 2), repeat=len(open_rows)):
        trial = masks.copy()
        trial.update(zip(open_rows, vector, strict=True))
        if all(g._prune(trial, trial) for g in groups):
            solutions += 1
            for i, v in trial.items():
                union[i] |= v
    if not solutions:
        return ChoiceCheck("impossible", (), tuple(counts), 0)
    return ChoiceCheck(
        "feasible", tuple(sorted(union.items())), tuple(counts), solutions
    )


def example() -> dict[str, ChoiceCheck]:
    """Four invented rows, two grouping variables and an outcome."""
    first = (8, 5, 6, 4)
    second = (6, 7, 5, 5)

    def group(label, ix, mean, sd=None):
        return Summary(label, tuple((i, first[i], second[i]) for i in ix), mean, sd)

    left = [group("North", (0, 1), "6.50"), group("South", (2, 3), "5.00")]
    across = [group("Morning", (0, 2), "7.00"), group("Afternoon", (1, 3), "4.50")]
    # Both files have the same total and regional means. B has sample SD sqrt(11/12).
    overall = group("All", range(4), "5.75", "0.957")
    return {
        "Subgroups": check_choices([*left, *across], exact_limit=4),
        "Overall": check_choices([overall], exact_limit=4),
        "Together": check_choices([*left, *across, overall], exact_limit=4),
    }


if __name__ == "__main__":
    print("Invented scores for testing consistency under a two-file assumption.")
    for name, check in example().items():
        print(name, check.status, check.counts, "solutions", check.solutions)
