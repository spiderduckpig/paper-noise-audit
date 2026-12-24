"""Secondary leads. The student record is deposit-only. CKD is a split demonstration."""

import csv

import numpy as np
from imblearn.over_sampling import RandomOverSampler
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, eye, hstack
from sklearn.model_selection import train_test_split

from checks import fit_many, fit_ordinal
from output import save_csv, save_obj
from sources import book, source
from structure import locate_noise


def risk(train, test, features, y):
    found = {features[k] for k in train}
    seen = np.array([features[k] in found for k in test])
    truth = y[test]
    rule = (~seen).astype(int)
    return {
        "train": len(train),
        "test": len(test),
        "distinct_test_source_rows": len(np.unique(test)),
        "negative_test": int(sum(truth == 0)),
        "positive_test": int(sum(truth == 1)),
        "negatives_in_train": int(sum(seen & (truth == 0))),
        "positives_in_train": int(sum(seen & (truth == 1))),
        "rule_correct": int(np.sum(rule == truth)),
        "majority_correct": int(sum(truth == 1)),
    }


def ckd():
    with source("ckd").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    y = np.array([int(row["Diagnosis"]) for row in rows])
    ii = np.arange(len(rows))
    features = [
        tuple(
            v
            for k, v in t.items()
            if k not in ["Diagnosis", "PatientID", "DoctorInCharge"]
        )
        for t in rows
    ]
    assert len(set(features)) == len(ii) == 1659 and np.bincount(y).tolist() == [
        135,
        1524,
    ]

    def simple(seed):
        neg = ii[y == 0]
        expanded = np.r_[ii, np.random.RandomState(seed).choice(neg, 1524 - 135)]
        order = np.random.RandomState(seed).permutation(len(expanded))
        return expanded[order[610:]], expanded[order[:610]]

    def over(pool):
        return (
            RandomOverSampler(random_state=42)
            .fit_resample(pool[:, None], y[pool])[0]
            .ravel()
        )

    expanded = over(ii)
    train, test = train_test_split(expanded, test_size=0.2, random_state=42)
    assert all(np.array_equal(x, y) for x, y in zip(simple(42), (train, test)))
    leaky = risk(train, test, features, y)
    original, hold = train_test_split(ii, test_size=0.2, stratify=y, random_state=42)
    clean = risk(over(original), hold, features, y)
    trace = []
    for s in range(1000):
        a, b = simple(s)
        if sum(y[b] == 0) == 297:
            vals = risk(a, b, features, y)
            trace.append(dict(seed=s, **vals))
    save_csv("ckd_matching_splits", trace)
    return {
        "source_negative": 135,
        "source_positive": 1524,
        "source_predictors": len(features[0]),
        "before_split": leaky,
        "split_first": clean,
        "seeds_matching_counts": len(trace),
        "min_matching_overlap": min(item["negatives_in_train"] for item in trace),
        "max_matching_overlap": max(item["negatives_in_train"] for item in trace),
    }


def soft_weights(y, x):
    """Minimize sum of slack violations of adjacent ordered thresholds."""
    levels, v = np.unique(y, return_inverse=True)
    _n, p = x.shape
    m = len(levels) - 1
    A = []
    for sign in [1, -1]:
        ix = np.flatnonzero(v < m) if sign == 1 else np.flatnonzero(v > 0)
        block = np.zeros((len(ix), p + m))
        block[:, :p] = sign * x[ix]
        block[np.arange(len(ix)), p + v[ix] - (sign == -1)] = -sign
        A.append(block)
    a = np.vstack(A)
    sol = linprog(
        np.r_[np.zeros(p + m), np.ones(len(a))],
        A_ub=hstack([csr_matrix(a), -eye(len(a))]),
        b_ub=np.full(len(a), -0.001),
        bounds=[(1, 1)] + [(-10, 10)] * (p + m - 1) + [(0, None)] * len(a),
        method="highs",
    )
    assert sol.success
    w, cut = sol.x[:p], sol.x[p : p + m]
    assert (np.diff(cut) >= 0).all()
    return w, cut, levels


def students():
    x = np.array(book("students")[1:], float)
    y = np.array(book("students_later")[1:], float)
    assert np.array_equal(x[:, :23], y)
    z = np.random.RandomState(42).standard_normal((38, len(x))).T

    def center(mat):
        g = mat.reshape(len(mat), 2, 4)
        return (g - g.mean(2, keepdims=True)).reshape(len(mat), 8)

    def item_corr(sel):
        u = center(x[sel, 27:35])
        v = center(z[sel, 30:38])
        t = np.corrcoef(np.c_[u, v].T)[:8, 8:]
        return {
            "top_blocks": (np.argmax(t, 1) + 30),
            "diagonal": t.diagonal(),
            "mean": t.diagonal().mean(),
        }

    gpa = x[:, 4]
    records = []
    for n in [270, 540]:
        w, _, _, margin = fit_ordinal(gpa[:n], z[:n, :3])
        test = slice(270, None) if n == 270 else slice(None)
        vals = gpa[test]
        eta = z[test, :3] @ w
        i, j = np.triu_indices(len(vals), 1)
        dif = (vals[i] - vals[j]) * (eta[i] - eta[j])
        out = np.empty_like(eta)
        out[eta.argsort()] = np.sort(vals)
        records.append(
            {
                "fit": n,
                "evaluate": len(vals),
                "weights": w,
                "margin": margin,
                "orderable": int(sum(vals[i] != vals[j])),
                "discordant": int(sum(dif < 0)),
                "correct_given_sorted_GPA": int(sum(out == vals)),
            }
        )
    pred = []
    for i in range(28):
        X = z[:, ([0] if i < 16 else [0, 1]) + [3 + i // 4, 10 + i]]
        w, cut, lev = soft_weights(x[:270, i + 7], X[:270])
        pred.append(lev[((X[270:] @ w)[:, None] > cut).sum(1)])
    return {
        "matching_cells": y.size,
        "items_held_correct": np.sum(x[270:, 7:] == np.column_stack(pred)),
        "items_held_total": x[270:, 7:].size,
        "ordering": records,
        "last_8_all": item_corr(slice(None)),
        "last_8_second_half": item_corr(slice(270, None)),
    }


def firms():
    y = np.asarray([r[6:] for r in book("firms")[1:]], int)
    n, k = y.shape
    assert (n, k) == (308, 29)
    # Windows found by the residual scan, in GFMP GDC GMI GBE CA PMV order.
    starts = np.arange(6, 35) * n + np.repeat([3, 3, 5, 8, 12, 13], [5, 5, 5, 5, 5, 4])
    hits = locate_noise(y, 2026, "pcg", width=6, stream_length=60000)
    assert [h["start"] for h in hits] == list(starts)
    save_csv("firms_noise", hits)
    res = {
        "items": k,
        "cells": y.size,
        "min_residual_r": min(h["correlation"] for h in hits),
    }
    for label, seed, loc, cut in [
        ("contiguous", 2026, np.arange(6, 35) * n, 308),
        ("gapped", 2026, starts, 308),
        ("gapped_split", 2026, starts, 150),
        ("wrong_seed", 2025, starts, 308),
    ]:
        z = np.random.default_rng(seed).standard_normal(12000)
        f = z[: 6 * n].reshape(n, 6)
        e = np.column_stack([z[i : i + n] for i in loc])
        p, c = fit_many(y, f, e, cut)
        res[label] = {
            "separated": c,
            "training_rows": cut,
            "test_correct": int(np.sum(y[cut:] == p[cut:])),
            "test_size": y[cut:].size,
        }
    return res


if __name__ == "__main__":
    out = {"students": students(), "ckd": ckd(), "firms": firms()}
    print(out["firms"])
    print(
        out["students"]["ordering"], out["students"]["items_held_correct"], out["ckd"]
    )
    save_obj("secondary", out)
