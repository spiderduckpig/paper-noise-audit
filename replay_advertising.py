"""Generate the entire cleaned advertising workbook. Requires only NumPy.

No survey file is read. All constants were inferred retrospectively. They give
one exact reconstruction, not a claim to have recovered the original code.
"""

import hashlib

import numpy as np

N = 563
EXPECTED = "db0a6c007599905e6ae9b38d3d96b9ab1e1a2c2ce720a32e99b5a758ab2665e7"
EXPECTED_ALL = "5c798c087d26290bc0a84472416933ef2cbaf95a3f14092b862415f93a324673"
# Cumulative probabilities in whole percentage points for the eight profile columns.
PERCENT = (
    (46, 96, 98),
    (24, 57, 77, 91),
    (18, 45, 85),
    (18, 52, 70, 81, 87),
    (32, 59, 77, 92),
    (23, 56, 78, 93),
    (20, 42, 62, 76, 92),
    (7, 25, 59, 83),
)
COV = np.array(
    [
        [1, 0.45, 0.35, 0.40, 0.38, 0.42],
        [0.45, 1, 0.40, 0.35, 0.33, 0.34],
        [0.35, 0.40, 1, 0.38, 0.36, 0.37],
        [0.40, 0.35, 0.38, 1, 0.39, 0.40],
        [0.38, 0.33, 0.36, 0.39, 1, 0.43],
        [0.42, 0.34, 0.37, 0.40, 0.43, 1],
    ]
)
# Four questions per construct in the order CRED EXP CONG AUTH ENT INF.
LOAD = np.array(
    [
        0.87,
        0.84,
        0.81,
        0.82,
        0.86,
        0.86,
        0.87,
        0.85,
        0.87,
        0.85,
        0.82,
        0.81,
        0.84,
        0.85,
        0.85,
        0.82,
        0.86,
        0.85,
        0.84,
        0.82,
        0.85,
        0.85,
        0.83,
        0.84,
    ]
)
BETA = np.array([0.2148, 0.1484, 0.2818, 0.2404, 0.2034, 0.3173])
SIGMA = np.array(
    [
        0.6984,
        0.7502,
        0.7870,
        0.8263,
        0.9973,
        1.0706,
        1.0249,
        1.0372,
        1.0863,
        1.0651,
        1.1005,
        1.1580,
    ]
)


def standard(x):
    return (x - x.mean(0)) / x.std(0)


def digest(x):
    return hashlib.sha256(np.asarray(x, dtype=np.uint8).tobytes(order="C")).hexdigest()


def phase_one(seed=16, skip=3 * N, gap=1):
    rng = np.random.default_rng(seed)
    # Equivalent to drawing six correlated normals by SVD. Stabilize the
    # arbitrary eigenvector signs so this works across different LAPACK builds.
    _, s, vt = np.linalg.svd(COV)
    vt *= (np.sign(vt[:, 0]) * np.array([-1, 1, -1, -1, 1, 1]))[:, None]
    latent = standard(rng.standard_normal((N, 6)) @ (np.sqrt(s)[:, None] * vt))
    rng.standard_normal(skip)
    item = rng.standard_normal((24, N + gap))[:, :N].T
    score = latent.repeat(4, axis=1) * LOAD + item * np.sqrt(1 - LOAD**2)
    cuts = np.quantile(score, [0.15, 0.35, 0.65, 0.85], axis=0)
    return 1 + (score[None, :, :] > cuts[:, None, :]).sum(axis=0)


def phase_two(first, seed=7):
    rng = np.random.default_rng(seed)
    z = rng.standard_normal((15, N)).T
    means = first.reshape(N, 6, 4).mean(axis=2)
    cx = standard(means) @ BETA + z[:, 0]
    bas = cx + 0.9149 * z[:, 1] + 1.1810 * z[:, 2]
    eng = cx + 1.6891 * z[:, 1]
    # The order of BAS and ENG in the workbook differs from the draw order.
    noise = z[:, np.r_[3:7, 11:15, 7:11]]
    score = np.column_stack([cx, bas, eng]).repeat(4, axis=1) + SIGMA * noise
    return 1 + np.digitize(standard(score), [-1, -0.2, 0.2, 1])


def reproduce():
    first = phase_one()
    return np.column_stack([first, phase_two(first)])


def profiles(seed=42):
    rng = np.random.RandomState(seed)
    # For seed 42 this advances to the same position as 32,796 uniform draws.
    rng.standard_normal(46 * N)
    u = rng.random_sample((8, N))
    return np.column_stack(
        [1 + np.digitize(v * 100, c) for v, c in zip(u, PERCENT, strict=True)]
    )


def cleaned():
    # The five eligibility answers are constant by selection. Count them separately.
    return np.column_stack([np.ones((N, 5), int), reproduce(), profiles()])


if __name__ == "__main__":
    x = reproduce()
    assert x.shape == (563, 36) and digest(x) == EXPECTED
    print("Forward replay passed.", x.shape, digest(x))
    full = cleaned()
    assert full.shape == (N, 49) and digest(full) == EXPECTED_ALL
    print("Profiles and five constant screeners included.", full.shape, digest(full))
