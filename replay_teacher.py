"""Recreate teacher strata and all 120 x 24 BASELINE answers from seed 11 alone.

The two offsets refer to the beginning of a normal stream after the three
administrative columns have been drawn. Offsets and constants are empirical.
This does not reconstruct the post-test changes.
"""

import numpy as np

from replay_advertising import digest

EXPECTED = "92e90053bc59d191446bddd2363ffbbc37da9746cd7bedad43cc6c4a620cf39d"
PRIMARY = np.repeat([0, 2, 1, 0, 2, 1], 4)
OTHER = np.array([[k for k in range(3) if k != p] for p in PRIMARY])


def demographics(seed):
    rng = np.random.RandomState(seed)
    level = np.where(rng.random(120) < 0.5, "Primary", "Secondary")
    area = np.where(rng.random(120) < 0.5, "Populated_Center", "Remote_Rural_Hamlet")
    institution = rng.randint(1, 9, 120)
    return rng, level, area, institution


def group(offset, seed=11):
    rng = demographics(seed)[0]
    rng.standard_normal(offset)
    return draw_group(rng)


def draw_group(rng):
    factors = rng.standard_normal((60, 3))
    rng.standard_normal(360)
    u = rng.random((24, 3))
    sigma = 0.35 + 0.20 * rng.random(24)
    e = rng.standard_normal((60, 24))
    main = (0.70 + 0.15 * u[:, 0]) * factors[:, PRIMARY]
    others = (factors[:, OTHER] * (0.05 + 0.13 * u[:, 1:])).sum(axis=2)
    score = main + others + sigma * e
    s = (score - score.mean(0)) / score.std(0, ddof=1)
    return 1 + np.digitize(s, [-0.84, -0.25, 0.25, 0.84])


def reproduce(seed=11):
    return np.vstack([group(offset, seed) for offset in [0, 3574]])


if __name__ == "__main__":
    x = reproduce()
    assert digest(x) == EXPECTED
    print("Baseline replay passed.", x.shape, digest(x))
