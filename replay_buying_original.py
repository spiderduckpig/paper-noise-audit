"""Replay the first buying release and the common profiles, given category counts.

This forward model stores no permutation, observed row or respondent-specific
coefficients. It needs no workbooks. All parameter choices are retrospective.
"""

import numpy as np

from replay_advertising import digest, standard
from replay_buying import assign

N = 589
EXPECTED = "779d83e908429076f37d6d9549234da97df1421628309515f84a31d2b1d9abcc"
EXPECTED_PROFILES = "a99d7e8572d3bdfd7d7e69339b5fc85ee55403095bd44a87a11ff3981e314a13"
EXPECTED_ALL = "3ec5bdb9b740cff56b59e53759618f8d459d21eb309883c62a957f6c451c02f9"
EXPECTED_REVISED = "f477eefa1788b0bed7df98b09cbb412e8c535c2d4e78b78d233ff94b713c9553"

# Also independently reported by the article in Table 2.
BACKGROUND = [
    [183, 377, 29],
    [177, 242, 118, 52],
    [71, 112, 318, 88],
    [259, 224, 106],
    [141, 183, 41, 35, 189],
    [94, 218, 165, 112],
    [171, 141, 82, 77, 59, 41, 18],
]
COUNTS = np.array(
    [
        [11, 29, 119, 314, 116],
        [0, 61, 171, 235, 122],
        [10, 22, 99, 326, 132],
        [0, 75, 175, 214, 125],
        [28, 120, 242, 151, 48],
        [19, 86, 255, 175, 54],
        [0, 201, 213, 119, 56],
        [33, 68, 154, 334, 0],
        [10, 30, 145, 310, 94],
        [0, 65, 208, 225, 91],
        [9, 27, 129, 326, 98],
        [0, 126, 0, 463, 0],
        [10, 27, 108, 317, 127],
        [0, 50, 169, 254, 116],
        [9, 21, 89, 336, 134],
        [0, 66, 176, 228, 119],
        [12, 42, 190, 265, 80],
        [0, 99, 202, 200, 88],
        [51, 6, 0, 532, 0],
        [0, 76, 209, 214, 90],
        [20, 70, 217, 207, 75],
        [15, 47, 199, 249, 79],
        [0, 129, 197, 173, 90],
        [36, 37, 30, 486, 0],
        [21, 84, 245, 181, 58],
        [0, 173, 211, 137, 68],
        [33, 66, 146, 344, 0],
    ]
)

COV = np.array(
    [
        [1, 0.15, 0.25, 0.18],
        [0.15, 1, 0.10, 0.20],
        [0.25, 0.10, 1, 0.30],
        [0.18, 0.20, 0.30, 1],
    ]
)
SIGMA = np.array(
    [
        0.637092,
        0.768503,
        0.590819,
        0.864896,
        0.792460,
        0.676156,
        0.872752,
        0.729578,
        0.602941,
        0.776639,
        0.555173,
        0.824790,
        1.088501,
        1.300550,
        1.124455,
        1.493756,
        0.885164,
        1.124568,
        0.385177,
        1.065095,
        2.298368,
        2.021433,
        2.717709,
        1.157388,
        0.612534,
        0.731785,
        0.670236,
    ]
)
BETA = np.array(
    [0.575367, 0.750232, 0.979947, 0.871768, 0.914090, 1.472549, 0.188008, 0.262841]
)


def order(seed=321, total=631):
    """A precise fit to the 589 surviving positions. Excluded records unknown."""
    if total < N:
        raise ValueError("The pool must contain at least 589 entries")
    p = np.random.RandomState(seed).permutation(total)
    return p[p < N]


def profiles(seed=42, shuffle=321, total=631):
    rng = np.random.RandomState(seed)
    columns = [
        rng.permutation(np.repeat(np.arange(1, len(c) + 1), c)) for c in BACKGROUND
    ]
    return np.column_stack(columns)[order(shuffle, total)]


def draws(seed=100):
    rng = np.random.RandomState(seed)
    z = rng.standard_normal((N, 4))
    ex = standard(z @ np.linalg.cholesky(COV).T)
    extra = rng.standard_normal((3, N)).T
    item = rng.standard_normal((27, N)).T
    return ex, extra, item


def continuous(seed=100, interactions=True):
    ex, err, eps = draws(seed)
    pe, ss, si, f = ex.T
    a, b, c, d, w, s, u, v = BETA
    g = pe + a * ss + b * si + c * err[:, 0]
    p = si + d * err[:, 1]
    h = g + w * p + s * err[:, 2] + interactions * (u * f * g + v * f * p)
    latent = np.column_stack([pe, ss, si, g, p, h, f])
    return latent.repeat(4, axis=1)[:, :27] + eps * SIGMA


def reproduce(seed=100, shuffle=321, total=631, interactions=True):
    score = continuous(seed, interactions)
    y = np.column_stack([assign(t, c) for t, c in zip(score.T, COUNTS, strict=True)])
    return y[order(shuffle, total)]


def complete():
    return np.column_stack([profiles(), reproduce()])


if __name__ == "__main__":
    y = reproduce()
    old = complete()
    assert digest(y) == EXPECTED
    assert digest(profiles()) == EXPECTED_PROFILES
    assert digest(old) == EXPECTED_ALL
    print("V1 conditional replay.", y.shape, digest(y))
    print("All seven profiles.", profiles().shape, digest(profiles()))
    print("Complete V1 conditional replay.", old.shape, digest(old))
