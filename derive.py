"""Independently re-estimate the mixtures behind the survey reproductions.

This describes the fitting route, not an automated inverse that works on arbitrary
data. Stream selection and several simple-coefficient choices were exploratory.
"""

import numpy as np
from scipy.optimize import linprog

import replay_advertising as ads
import replay_buying as buy
import replay_teacher as teach
from checks import inputs
from output import save_obj
from sources import book


def group_fit(y, x, e):
    """Shared latent score x @ w plus a positive item-specific noise multiple.

    Separate free cutpoints for each response category transition in each item.
    Fix the first noise multiple to one. Only positive-margin solutions are used.
    """
    p = x.shape[1]
    k = y.shape[1]
    labels = [np.unique(a, return_inverse=True) for a in y.T]
    offsets = np.cumsum([0] + [len(l) - 1 for l, v in labels])
    size = p + k + offsets[-1] + 1
    blocks = []
    for j, (levels, v) in enumerate(labels):
        for side in [1, -1]:
            i = (
                np.flatnonzero(v < len(levels) - 1)
                if side == 1
                else np.flatnonzero(v > 0)
            )
            M = np.zeros((len(i), size))
            M[:, :p] = x[i] * side
            M[:, p + j] = e[i, j] * side
            M[np.arange(len(i)), p + k + offsets[j] + v[i] - (side == -1)] = -side
            M[:, -1] = 1
            blocks.append(M)
    A = np.vstack(blocks)
    c = np.zeros(size)
    c[-1] = -1
    bounds = (
        [(-50, 50)] * p
        + [(1, 1)]
        + [(0.1, 10)] * (k - 1)
        + [(-100, 100)] * offsets[-1]
        + [(None, None)]
    )
    opt = linprog(c, A_ub=A, b_ub=np.zeros(len(A)), bounds=bounds, method="highs")
    assert opt.success and -opt.fun > 1e-8
    w = opt.x[:p]
    g = opt.x[p : p + k]
    return w, g, float(-opt.fun)


def estimate_advertising(q, features, e):
    W = []
    sds = []
    margins = []
    for i in range(0, 24, 4):
        w, g, m = group_fit(q[:, i : i + 4], features, e[:, i : i + 4])
        W.append(w / np.linalg.norm(w))
        sds.extend(g / np.std(features @ w))
        margins.append(m)
    gram = np.array(W) @ np.array(W).T
    load = 1 / np.sqrt(1 + np.array(sds) ** 2)
    assert np.allclose(gram.round(2), ads.COV)
    assert np.allclose(load.round(2), ads.LOAD)
    return {
        "gram": gram,
        "loading": load,
        "minimum_margin": min(margins),
        "max_correlation_rounding_error": np.max(abs(ads.COV - gram)),
        "max_loading_rounding_error": np.max(abs(ads.LOAD - load)),
    }


def standardized_fit(M, Y, thresholds, start, bounds):
    """Linearize the group-wise standard deviations, then maximize the margin.

    M has shape group x row x item x predictor. For every candidate verify
    the original, nonlinear inequalities on every row after fitting.
    """
    M = M - M.mean(axis=1, keepdims=True)
    w = np.array(start, float)
    for _ in range(30):
        g = M @ w
        sd = g.std(axis=1)
        grad = np.einsum("gijp,gij->gjp", M, g) / (sd[:, :, None] * g.shape[1])
        blocks = []
        for side in [-1, 1]:
            ix = np.where(Y > 1) if side == -1 else np.where(Y <= len(thresholds))
            group, _i, j = ix
            h = Y[ix] - 1 - (side == -1)
            blocks.append((M[ix] - grad[group, j] * thresholds[h, None]) * side)
        A = np.vstack(blocks)
        c = np.zeros(len(w) + 1)
        c[-1] = -1
        sol = linprog(
            c,
            A_ub=np.c_[A, np.ones(len(A))],
            b_ub=np.zeros(len(A)),
            bounds=bounds + [(None, None)],
            method="highs",
        )
        assert sol.success
        new = sol.x[:-1]
        diff = np.linalg.norm(new - w)
        w = new
        if diff < 1e-8:
            break
    pred = M @ w
    pred /= pred.std(1, keepdims=True)
    assert np.all(Y == 1 + np.digitize(pred, thresholds))
    return w, np.min(abs(pred[:, :, :, None] - thresholds))


def second_stage(q, z, e):
    m = q[:, :24].reshape(-1, 6, 4).mean(2)
    X = np.zeros((len(q), 12, 22))
    X[:, :, :6] = ads.standard(m)[:, None, :]
    X[:, :, 6] = z[:, 0, None]
    X[:, 4:8, 7:9] = z[:, None, 1:3]
    X[:, 8:, 9] = z[:, 1, None]
    for j in range(12):
        X[:, j, j + 10] = e[:, j]
    # Start at generic coefficients, no fitted cutpoints retained.
    w, d = standardized_fit(
        X[None, :, :, :],
        q[None, :, 24:],
        np.array([-1, -0.2, 0.2, 1]),
        [0.2] * 6 + [1, 1, 1, 1.5] + [1] * 12,
        [(-5, 5)] * 6 + [(1, 1)] + [(0.05, 4)] * 15,
    )
    return {"weights": w, "smallest_distance": d}


def estimate_buy(q, x, e):
    names = ["PE", "HM", "SS", "SI", "FOMO", "IG", "PSV"]
    dirs = []
    margins = []
    for j, features in zip(
        [0, 4, 8, 12, 28, 16, 20],
        [
            [0],
            [0, 1],
            [0, 1, 2],
            [0, 1, 2, 3],
            [0, 1, 2, 3, 4],
            [0, 1, 2, 3, 5],
            [0, 1, 2, 3, 6],
        ],
    ):
        ix = [h for h in range(j, min(j + 4, 31)) if h not in (13, 22)]
        w, g, m = group_fit(q[:, ix], x[:, features], e[:, ix])
        margins.append(m)
        u = np.zeros(8)
        u[features] = w / np.linalg.norm(w)
        dirs.append(u)
    gram = np.array(dirs) @ np.array(dirs).T
    assert np.max(abs(gram[:5, :5] - buy.COV)) < 0.006
    t = ads.standard(x @ np.array(dirs).T)
    f, g, p = t[:, 4], t[:, 5], t[:, 6]
    w, _h, m = group_fit(q[:, 24:27], np.c_[g, p, x[:, 7], g * f, p * f], e[:, 24:27])
    return {
        "order": names,
        "gram": gram,
        "common_margins": margins,
        "ib_margin": m,
        "ib_ratios": w / w[0],
    }


def teacher_check():
    x = np.array([i[1:] for i in book("teach", "ITEMS_BASELINE_RAW")[1:]], int)
    out = []
    for offset in [0, 3574]:
        rng = teach.demographics(11)[0]
        rng.normal(size=offset)
        F = rng.normal(size=(60, 3))
        rng.normal(size=360)
        R = rng.random((24, 3))
        S = rng.random(24)
        E = rng.normal(size=(60, 24))
        P = F[:, teach.PRIMARY]
        L = F[:, teach.OTHER]
        out.append(
            np.stack(
                [P, P * R[:, 0], L.sum(2), (L * R[:, 1:]).sum(2), E, E * S], axis=-1
            )
        )
    D = np.array(out)
    y = x.reshape(2, 60, 24)
    # Rescale sample-SD cutoffs to the population SD used in standardized_fit.
    cuts = np.array([-0.84, -0.25, 0.25, 0.84]) * np.sqrt(60 / 59)
    w, dist = standardized_fit(
        D, y, cuts, [1, 0.15, 0.06, 0.18, 0.48, 0.26], [(1, 1)] + [(-3, 3)] * 5
    )
    return {
        "coefficients_relative_to_primary": w,
        "scaled_to_point70": w * 0.7,
        "min_distance": dist,
    }


def main():
    q = np.array(book("ads_clean")[1:], int)[:, 5:41]
    v = np.array(book("buy_new")[1:], int)[:, 7:]
    a, b, z, e, x, u = inputs(16, 7, 123)
    out = {
        "advertising": estimate_advertising(q, a, b),
        "ads_last": second_stage(q, z, e),
        "buying": estimate_buy(v, x, u),
        "teachers": teacher_check(),
    }
    save_obj("derivation", out)
    print("Estimated last-stage coefficients", out["ads_last"]["weights"].round(4))
    print("Teacher coefficients", out["teachers"]["scaled_to_point70"].round(3))


if __name__ == "__main__":
    main()
