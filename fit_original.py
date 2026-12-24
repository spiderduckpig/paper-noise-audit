"""Independently refit v1 from the old workbook once the candidate layout is known."""

import numpy as np
from scipy.optimize import linprog

import replay_buying_original as model
from checks import fit_ordinal
from derive import group_fit
from output import save_obj
from replay_buying import assign
from sources import book


def scores_and_gradient(w, a, b, f, err, items):
    """Shared scores G and P, and a third score containing products with F."""
    n = len(a)
    g = a @ np.r_[1, w[:3]]
    p = b @ np.r_[1, w[3]]
    h = g + w[4] * p + w[5] * err + w[6] * g * f + w[7] * p * f
    values = np.stack([g, p, h], axis=1).repeat(4, 1) + items * w[8:]
    jac = np.zeros((n, 12, 20))
    jac[:, :4, :3] = a[:, None, 1:]
    jac[:, 4:8, 3] = b[:, None, 1]
    jac[:, 8:, :3] = a[:, None, 1:] * (1 + w[6] * f[:, None, None])
    jac[:, 8:, 3] = b[:, None, 1] * (w[4] + w[7] * f[:, None])
    jac[:, 8:, 4:8] = np.stack([p, err, g * f, p * f], axis=1)[:, None, :]
    for j in range(12):
        jac[:, j, 8 + j] = items[:, j]
    return values, jac


def joint(y, ex, extra, items):
    """Maximize the minimum threshold margin across 12 items by local linearization."""
    a = np.c_[ex[:, :3], extra[:, 0]]
    b = np.c_[ex[:, 2], extra[:, 1]]

    def evaluate(w):
        return scores_and_gradient(w, a, b, ex[:, 3], extra[:, 2], items)

    w0 = np.r_[0.58, 0.76, 0.98, 0.87, 0.9, 1.0, 0.2, 0.18, np.ones(12)]
    nparam = len(w0)
    labels = [np.unique(v, return_inverse=True) for v in y.T]
    offs = np.cumsum([0] + [len(l) - 1 for l, v in labels])
    size = nparam + offs[-1] + 1
    for _ in range(24):
        value, gradient = evaluate(w0)
        intercept = value - gradient @ w0
        blocks = []
        rhs = []
        for j, (levels, v) in enumerate(labels):
            for side in [1, -1]:
                idx = np.flatnonzero((v < len(levels) - 1) if side == 1 else (v > 0))
                block = np.zeros((len(idx), size))
                block[:, :nparam] = gradient[idx, j] * side
                block[
                    np.arange(len(idx)), nparam + offs[j] + v[idx] - (side == -1)
                ] = -side
                block[:, -1] = 1
                blocks.append(block)
                rhs.append(-intercept[idx, j] * side)
        sol = linprog(
            [0] * (size - 1) + [-1],
            A_ub=np.vstack(blocks),
            b_ub=np.concatenate(rhs),
            bounds=[(-4, 4)] * 8 + [(0.05, 10)] * 12 + [(None, None)] * (1 + offs[-1]),
            method="highs",
        )
        assert sol.success
        w = sol.x[:nparam]
        if np.max(np.abs(w - w0)) < 1e-8:
            break
        w0 = w
    score = evaluate(w)[0]
    return score, w


def recover():
    data = np.array(book("buy_old")[1:], int)[:, 7:]
    y = data[np.argsort(model.order())]
    ex, err, item = model.draws()
    rng = np.random.RandomState(100)
    x0 = rng.standard_normal((len(y), 4))
    directions = []
    scales = []
    errors = []
    fitted = np.empty_like(item)
    for j, index in enumerate([0, 4, 8, 24]):
        sl = slice(index, index + 4)
        w, _, _ = group_fit(y[:, sl], x0[:, : j + 1], item[:, sl])
        vec = np.zeros(4)
        vec[: j + 1] = w / np.linalg.norm(w)
        directions.append(vec)
        w, g, _ = group_fit(y[:, sl], ex[:, [j]], item[:, sl])
        sc = g / w[0]
        fitted[:, sl] = ex[:, [j]] + sc * item[:, sl]
        scales.extend(sc)
    gram = np.array(directions) @ np.array(directions).T
    assert np.allclose(gram.round(2), model.COV)
    sl = slice(12, 24)
    fitted[:, sl], w = joint(y[:, sl], ex, err, item[:, sl])
    # Check exact category assignments under the original nonlinear scores.
    for q, col in zip(fitted.T, y.T, strict=True):
        hist = np.bincount(col, minlength=6)[1:]
        errors.append(int(np.sum(assign(q, hist) != col)))
    assert sum(errors) == 0
    additive = [
        fit_ordinal(y[:, j], np.c_[item[:, j], ex, err])[-1] for j in range(20, 24)
    ]
    assert max(additive) < 0
    return {
        "gram": gram,
        "exogenous_noise": scales,
        "structural": w[:8],
        "endogenous_noise": w[8:],
        "item_errors": errors,
        "additive_margins": additive,
    }


if __name__ == "__main__":
    out = recover()
    save_obj("original_fit", out)
    print(
        "Refit errors",
        sum(out["item_errors"]),
        "additive IB margins",
        out["additive_margins"],
    )
