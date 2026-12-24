"""Forward reconstruction of the revised 589 x 31 buying survey, given item counts.

No cell input or respondent-level parameters. COUNTS are observed frequencies,
and other constants were fitted retrospectively. The intermediate values are
one compatible explanation. Several nearby choices also work.
"""

import numpy as np

from replay_advertising import digest, standard

EXPECTED = "86ff161fdf464783b5c86ab03630c3460921e941b57a39bd286736e37cfe5fe0"
N = 589
COV = np.array(
    [
        [1, 0.45, 0.25, 0.35, 0.30],
        [0.45, 1, 0.20, 0.30, 0.28],
        [0.25, 0.20, 1, 0.25, 0.20],
        [0.35, 0.30, 0.25, 1, 0.35],
        [0.30, 0.28, 0.20, 0.35, 1],
    ]
)
# Workbook order PE, HM, SS, SI, IG, PSV, IB and FOMO
LOAD = np.array(
    [
        0.83,
        0.78,
        0.85,
        0.74,
        0.81,
        0.77,
        0.79,
        0.75,
        0.76,
        0.81,
        0.73,
        0.79,
        0.84,
        0.77,
        0.86,
        0.75,
        0.85,
        0.80,
        0.84,
        0.76,
        0.82,
        0.75,
        0.84,
        0.77,
        0.79,
        0.83,
        0.74,
        0.80,
        0.84,
        0.79,
        0.82,
    ]
)
COUNTS = np.array(
    [
        [4, 82, 0, 417, 86],
        [0, 72, 138, 267, 112],
        [30, 17, 1, 462, 79],
        [0, 89, 134, 254, 112],
        [5, 94, 16, 410, 64],
        [0, 53, 239, 175, 122],
        [21, 103, 37, 428, 0],
        [0, 68, 238, 162, 121],
        [45, 106, 180, 247, 11],
        [12, 50, 405, 11, 111],
        [0, 197, 227, 104, 61],
        [56, 1, 220, 312, 0],
        [10, 21, 174, 278, 106],
        [0, 40, 210, 291, 48],
        [26, 18, 55, 436, 54],
        [0, 128, 0, 461, 0],
        [36, 10, 3, 472, 68],
        [0, 58, 145, 279, 107],
        [9, 29, 67, 361, 123],
        [0, 64, 181, 222, 122],
        [1, 60, 206, 223, 99],
        [0, 107, 180, 221, 81],
        [0, 16, 133, 440, 0],
        [0, 37, 325, 98, 129],
        [11, 121, 127, 271, 59],
        [17, 39, 210, 240, 83],
        [0, 132, 190, 178, 89],
        [0, 49, 116, 424, 0],
        [59, 0, 273, 227, 30],
        [0, 193, 151, 197, 48],
        [31, 74, 137, 347, 0],
    ]
)
# Column index, one feasible intermediate distribution, weight, secondary seed.
EXTRA = [
    (13, [0, 0, 403, 30, 156], 0.30, 11),
    (22, [51, 6, 0, 532, 0], 0.15, 22),
    (27, [27, 65, 0, 497, 0], 0.25, None),
]


def assign(score, counts, check=True):
    """Fill categories in score order. Verify that no category boundary splits a tie."""
    order = np.argsort(score, kind="stable")
    y = np.empty(len(score), int)
    y[order] = np.repeat(np.arange(1, 6), counts)
    if check:
        steps = np.diff(y[order]) != 0
        assert np.all(np.diff(score[order])[steps] > 1e-10)
    return y


def factors(seed=123, interactions=True, displacement=0):
    rng = np.random.RandomState(seed)
    rng.standard_normal(displacement)
    u = standard(rng.standard_normal((N, 5)) @ np.linalg.cholesky(COV).T)
    extra = rng.standard_normal((3, N)).T
    g = standard(u[:, :4] @ [18, 17, 10, 10] + 11 * extra[:, 0])
    p = standard(85 * u[:, 3] + 32 * extra[:, 1])
    f = u[:, 4]
    h = standard(
        46 * g + 26 * p + 34 * extra[:, 2] + interactions * (10 * f * g + 7 * f * p)
    )
    eps = rng.standard_normal((31, N)).T
    return np.column_stack([u[:, :4], g, p, h, f]), eps


def continuous(seed=123, interactions=True, displacement=0):
    latent, eps = factors(seed, interactions, displacement)
    return latent.repeat(4, axis=1)[:, :31] * LOAD + np.sqrt(1 - LOAD**2) * eps


def reproduce(
    seed=123, interactions=True, second=True, secondary_offset=0, displacement=0
):
    x = continuous(seed, interactions, displacement)
    exact = seed == 123 and interactions and secondary_offset == 0 and displacement == 0
    y = np.column_stack(
        [assign(x[:, i], counts, check=exact) for i, counts in enumerate(COUNTS)]
    )
    if second:
        for j, hist, weight, s in EXTRA:
            v = assign(x[:, j], hist, check=exact)
            k = (j // 4) * 4
            siblings = np.delete(y[:, k : k + 4], j - k, axis=1).mean(1)
            noise = (
                0
                if s is None
                else 0.15
                * np.random.default_rng(s + secondary_offset).standard_normal(N)
            )
            y[:, j] = assign(
                weight * v + (1 - weight) * siblings + noise, COUNTS[j], check=exact
            )
    return y


if __name__ == "__main__":
    y = reproduce()
    assert digest(y) == EXPECTED
    print("Conditional replay passed.", y.shape, digest(y))
