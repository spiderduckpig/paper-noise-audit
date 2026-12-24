"""Refits, decoys and controlled changes to the two survey replay recipes.

All checks are retrospective. None of the rates below is a corrected p-value.
"""

import numpy as np
from scipy.optimize import linprog
from scipy.special import gammaln

import replay_advertising as ads
import replay_buying as buy
from output import save_csv, save_obj
from sources import book


def fit_ordinal(y, design):
    """Linear ordinal fit with unit weight on the first predictor and ordered cutpoints.

    The optimal signed margin is positive only when there is strict separation.
    A negative value describes a failed exact fit, not a calibrated predictor.
    """
    lv, v = np.unique(y, return_inverse=True)
    m = len(lv) - 1
    _n, p = design.shape
    assert m >= 1
    rows = []
    for side in [1, -1]:
        ix = np.flatnonzero(v < m) if side == 1 else np.flatnonzero(v > 0)
        a = np.zeros((len(ix), p + m + 1))
        a[:, :p] = design[ix] * side
        a[np.arange(len(ix)), p + v[ix] - (side == -1)] = -side
        a[:, -1] = 1
        rows.append(a)
    a = np.zeros((m - 1, p + m + 1))
    for i in range(m - 1):
        a[i, p + i : p + i + 2] = [1, -1]
    rows.append(a)
    A = np.vstack(rows)
    objective = np.zeros(p + m + 1)
    objective[-1] = -1
    bounds = [(1, 1)] + [(-100, 100)] * (p + m - 1) + [(None, None)]
    sol = linprog(
        objective, A_ub=A, b_ub=np.zeros(len(A)), bounds=bounds, method="highs"
    )
    if not sol.success:
        raise RuntimeError(sol.message)
    return sol.x[:p], sol.x[p:-1], lv, sol.x[-1]


def fit_many(y, f, e, n):
    pred = np.zeros_like(y)
    positive = 0
    for i in range(y.shape[1]):
        d = np.c_[e[:, i], f]
        w, cut, lv, m = fit_ordinal(y[:n, i], d[:n])
        pred[:, i] = lv[((d @ w)[:, None] > cut).sum(1)]
        if m > 1e-7:
            assert (pred[:n, i] == y[:n, i]).all()
            positive += 1
    return pred, positive


def inputs(s1, s2, s3):
    rng = np.random.default_rng(s1)
    a = rng.standard_normal((563, 6))
    rng.standard_normal(3 * 563)
    b = rng.standard_normal((24, 564))[:, :563].T
    z = np.random.default_rng(s2).standard_normal((15, 563)).T
    rng = np.random.RandomState(s3)
    c = np.c_[rng.standard_normal((589, 5)), rng.standard_normal((3, 589)).T]
    d = rng.standard_normal((31, 589)).T
    return a, b, z[:, :3], z[:, np.r_[3:7, 11:15, 7:11]], c, d


def refit(x, y, tag, s1=16, s2=7, s3=123, shuffle=False, n=300, full=False):
    A, B, F, E, J, K = inputs(s1, s2, s3)
    if shuffle:
        rng = np.random.default_rng(66000 + s1 + s2 + s3)
        i = rng.permutation(563)
        A, B, F, E = A[i], B[i], F[i], E[i]
        j = rng.permutation(589)
        J, K = J[j], K[j]
    cut1, cut2 = (563, 589) if full else (n, n)
    out = []

    def line(label, val, pred, count, n):
        total = val[n:].size
        mode = np.array([np.bincount(t).argmax() for t in val[:n].T])
        out.append(
            {
                "test": tag,
                "block": label,
                "fitting_rows": n,
                "columns": val.shape[1],
                "strictly_separated": count,
                "fitting_misses": int(np.sum(pred[:n] != val[:n])),
                "test_cells": total,
                "test_correct": int(np.sum(pred[n:] == val[n:])),
                "mode_correct": int(np.sum(mode == val[n:])),
            }
        )

    p, q = fit_many(x[:, :24], A, B, cut1)
    line("ads first 24", x[:, :24], p, q, cut1)

    def last(first, name):
        means = first.reshape(563, 6, 4).mean(2)
        sc = (means - means[:cut1].mean(0)) / means[:cut1].std(0)
        u, t = fit_many(x[:, 24:], np.c_[F, sc], E, cut1)
        line(name, x[:, 24:], u, t, cut1)

    last(x[:, :24], "ads last 12 observed inputs")
    if not full and tag == "aligned":
        last(np.vstack([x[:cut1, :24], p[cut1:]]), "ads last 12 predicted inputs")
        u, t = fit_many(x[:, 24:], F, E, cut1)
        line("ads last 12 omit first 24", x[:, 24:], u, t, cut1)
    p, q = fit_many(y, J, K, cut2)
    line("buy 31 linear", y, p, q, cut2)
    return out


def residual_score(y, z, width=4):
    y = y.astype(float)
    for j in range(0, y.shape[1], width):
        y[:, j : j + width] -= y[:, j : j + width].mean(1, keepdims=True)
    return float(np.corrcoef(y.ravel(), z.ravel())[0, 1])


def alpha(y):
    k = y.shape[1]
    r = np.corrcoef(y.T)[np.triu_indices(k, 1)].mean()
    return k * r / (1 + (k - 1) * r)


def changes(y):
    no_mix = buy.reproduce(second=False)
    no_product = buy.reproduce(interactions=False)
    shifted = buy.reproduce(secondary_offset=1)
    stats = []
    for j, name in [(13, "SI2"), (22, "PSV3"), (27, "IB4")]:
        s = slice((j // 4) * 4, (j // 4) * 4 + 4)
        assert np.all(np.sort(y[:, s], axis=0) == np.sort(no_mix[:, s], axis=0))
        stats.append(
            {
                "item": name,
                "changes_no_mix": int(np.sum(no_mix[:, j] != y[:, j])),
                "seed_plus_one": int(np.sum(shifted[:, j] != y[:, j])),
                "alpha_no_mix": float(alpha(no_mix[:, s])),
                "alpha_replay": float(alpha(y[:, s])),
            }
        )
    ib = y[:, 24:27]
    g, e = buy.factors()
    reduced = np.c_[g[:, 4:6], inputs(16, 7, 123)[4][:, -1], g[:, 7]]
    extra = np.c_[reduced, g[:, 4] * g[:, 7], g[:, 5] * g[:, 7]]
    _, count0 = fit_many(ib, reduced, e[:, 24:27], 589)
    _, count1 = fit_many(ib, extra, e[:, 24:27], 589)
    assert count0 == 0 and count1 == 3
    save_csv("buy_effects", stats)
    return {
        "ib_cells_changed_no_interactions": np.sum(
            no_product[:, 24:28] != y[:, 24:28], 0
        ),
        "ib_items_1_to_3_exact_additive": count0,
        "ib_items_1_to_3_exact_with_products": count1,
    }


def decoys(x, y):
    def rate(a, b):
        return float(np.mean(a == b))

    rec = []
    for seed in range(256):
        _A, B, _F, E, _J, K = inputs(seed, seed, seed)
        first = ads.phase_one(seed)
        last = ads.phase_two(x[:, :24], seed)
        new = buy.reproduce(seed)
        rec.append(
            {
                "seed": seed,
                "ads_first_rate": rate(first, x[:, :24]),
                "ads_last_rate": rate(last, x[:, 24:]),
                "buy_rate": rate(y, new),
                "ads_first_r": residual_score(x[:, :24], B),
                "ads_last_r": residual_score(x[:, 24:], E),
                "buy_r": residual_score(y, K),
            }
        )
    save_csv("decoy_seeds", rec)
    info = {}
    for tag, correct in [("ads_first", 16), ("ads_last", 7), ("buy", 123)]:
        info[tag] = {
            "r": rec[correct][tag + "_r"],
            "max_wrong_abs_r": max(
                abs(t[tag + "_r"]) for t in rec if t["seed"] != correct
            ),
            "max_wrong_accuracy": max(
                t[tag + "_rate"] for t in rec if t["seed"] != correct
            ),
        }
    rng = np.random.default_rng(918170)
    for name, v in [("ads", x), ("buy", y)]:
        rates = [rate(v[rng.permutation(len(v))], v) for _ in range(1000)]
        info[name + "_shuffled_rows"] = {
            "count": len(rates),
            "mean": np.mean(rates),
            "max": max(rates),
        }
    info["ads_correct_seed_without_skips"] = rate(ads.phase_one(gap=0), x[:, :24])
    info["ads_correct_seed_first_offset_plus_one"] = rate(
        ads.phase_one(skip=3 * 563 + 1), x[:, :24]
    )
    info["buy_correct_seed_first_offset_plus_one"] = rate(
        buy.reproduce(displacement=1), y
    )
    return info


def order_bound():
    # Any strict ordering from seven real predictors lies in one region of a
    # central hyperplane arrangement, one plane for every pair of rows.
    # This is a deliberately narrow conditional calculation for one column.
    n = 563
    m = n * (n - 1) // 2
    from math import comb, log10

    patterns = 2 * sum(comb(m - 1, i) for i in range(7))
    assignments = (
        gammaln(n + 1) - sum(gammaln(k + 1) for k in [85, 112, 169, 112, 85])
    ) / np.log(10)
    return {
        "log10_max_orderings": log10(patterns),
        "log10_unique_assignments": assignments,
        "log10_conditional_upper_bound": log10(patterns) - assignments,
    }


def main():
    x = np.asarray(book("ads_clean")[1:], int)[:, 5:41]
    y = np.asarray(book("buy_new")[1:], int)[:, 7:]
    assert np.array_equal(x, ads.reproduce()) and np.array_equal(y, buy.reproduce())
    res = changes(y)
    res["fixed_replays"] = decoys(x, y)
    res["one_column_condition"] = order_bound()
    save_obj("checks", res)
    fits = []
    for tag, kwargs in [
        ("aligned", {}),
        ("aligned full", {"full": True}),
        ("shuffled", {"shuffle": True}),
    ] + [
        (f"wrong {s}", {"s1": s, "s2": s, "s3": s})
        for s in (0, 1, 11, 15, 17, 41, 42, 43, 122, 124, 2025, 2026)
    ]:
        rows = refit(x, y, tag, **kwargs)
        fits += rows
        print(
            tag,
            [
                (r["strictly_separated"], r["test_correct"], r["test_cells"])
                for r in rows
            ],
            flush=True,
        )
    assert all(
        r["strictly_separated"] == 0
        for r in fits
        if not r["test"].startswith("aligned")
    )
    save_csv("refits", fits)
    print(res["fixed_replays"])


if __name__ == "__main__":
    main()
