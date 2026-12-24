"""Reproduce the 36 measurement columns in all 1,003 raw advertising rows.

Zero is a missing-value sentinel and never an observed rating. This does not
reconstruct every profile or each individual consent and screen indicator.
No file is read. Only aggregate counts and fingerprints are printed.
"""

import random

import numpy as np

from replay_advertising import digest
from replay_advertising import reproduce as retained

DATE = 20260319
RAW = 1003
QUALIFIED = 617
NREMOVED = 54
EXPECTED = "eb136b763a7d6cac85c5d03e0b80c07821027f41adfcb8651265c64841ed5087"
EXPECTED_QUALIFIED = "d9f2d23879bdb786b93be85d9850a9520947505a012765310d0d198643612e03"
EXPECTED_REMOVED = "13b1eb0e14dc43a172a4685fbf3edf8c2293e1284138e551b834ca6f50528322"
# The sixth entry (zero-based index 5) is never selected for the matching seed.
# Its value is an arbitrary completion of a seven-element choice set.
FLAT = (1, 2, 3, 4, 5, 3, 4)
TEMPLATES = ((1, 5), (5, 1), (1, 2, 3, 4, 5, 4), (2, 2, 3, 3, 4, 4), (5, 4, 3, 2, 1, 2))


def source_order(seed=99):
    pos = list(range(RAW))
    random.Random(seed).shuffle(pos)
    return np.asarray(pos)


def qualified_mask(seed=99):
    return source_order(seed) < QUALIFIED


def exclusions(seed=DATE):
    rng = random.Random(seed)
    positions = sorted(rng.sample(range(QUALIFIED), NREMOVED))
    kinds = ["constant"] * 15 + ["extreme"] * 13 + ["partial"] * 13 + ["pattern"] * 13
    rng.shuffle(kinds)
    return np.array(positions), kinds, rng


def generate_exclusions(seed=DATE):
    positions, kinds, rng = exclusions(seed)
    noise = np.random.RandomState(seed)
    ratings = []
    for mode in kinds:
        if mode == "constant":
            v = np.full(36, rng.choice(FLAT))
        elif mode == "extreme":
            v = noise.randint(1, 6, size=36)
            for j in rng.sample(range(36), 6):
                v[j] = rng.choice((1, 5))
        elif mode == "partial":
            v = noise.randint(1, 6, size=36)
            k = rng.randint(14, 22)
            v[rng.sample(range(36), k)] = 0
        else:
            v = np.resize(rng.choice(TEMPLATES), 36)
            for j in rng.sample(range(36), 3):
                v[j] = rng.randint(1, 5)
        ratings.append(v)
    return positions, kinds, np.array(ratings)


def qualified():
    where, _, block = generate_exclusions()
    keep = np.ones(QUALIFIED, bool)
    keep[where] = False
    output = np.empty((QUALIFIED, 36), int)
    output[where] = block
    output[keep] = retained()
    return output


def reproduce():
    output = np.zeros((RAW, 36), int)
    output[qualified_mask()] = qualified()
    return output


if __name__ == "__main__":
    for name, x, expected in [
        ("Quality exclusions", generate_exclusions()[2], EXPECTED_REMOVED),
        ("Qualified", qualified(), EXPECTED_QUALIFIED),
        ("Raw grid", reproduce(), EXPECTED),
    ]:
        assert digest(x) == expected
        print(
            name,
            x.shape,
            "filled",
            np.count_nonzero(x),
            "blank",
            np.sum(x == 0),
            digest(x),
        )
