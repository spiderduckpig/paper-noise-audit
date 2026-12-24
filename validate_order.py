"""Order-invariant discovery, transfer and falsification checks.

No matching or fitting step here writes out an individual row assignment.
Seeds were originally selected after exploratory data analysis.
"""

from collections import Counter

import numpy as np

import replay_buying as revised
import replay_buying_original as old
from output import save_csv, save_obj
from row_order import contrast_r, match, scan
from sources import book
from structure import draw


def planted(expanded=False):
    """Cross strong/weak loading, width and hidden gaps, always with a common row shuffle."""
    gen = np.random.default_rng(510226 + expanded)
    results = []
    for k in [16, 28]:
        for loading in [0.65, 0.84, 0.94]:
            for gap in [0, 1]:
                for j in range(8):
                    n = (304, 589)[j % 2]
                    seed = int(gen.integers(64))
                    family = ("legacy", "pcg")[j // 2 % 2]
                    skip = int(gen.integers(1, 13))
                    shared = gen.normal(size=(n, 1))
                    latent = 0.5 * shared + np.sqrt(0.75) * gen.normal(size=(n, k // 4))
                    w = loading + gen.uniform(-0.04, 0.04, size=k)
                    e = (
                        draw(seed, family, n * skip + k * (n + gap))[n * skip :]
                        .reshape(k, n + gap)[:, :n]
                        .T
                    )
                    score = w * latent.repeat(4, axis=1) + np.sqrt(1 - w**2) * e
                    a = (
                        np.digitize(
                            score + gen.uniform(-0.35, 0.35, k), [-1, -0.37, 0.37, 1]
                        )
                        + 1
                    )
                    y = a[gen.permutation(n)]
                    ranking = scan(
                        y, range(64), max_skip=12, gaps=(0, 1, 2) if expanded else (0,)
                    )
                    index = next(
                        i
                        for i, r in enumerate(ranking)
                        if (r["seed"], r["family"], r["skip_blocks"], r["gap"])
                        == (seed, family, skip, gap if expanded else 0)
                    )
                    other = next(r for r in ranking if r["seed"] != seed)
                    results.append(
                        {
                            "items": k,
                            "loading": loading,
                            "gap": gap,
                            "n": n,
                            "seed": seed,
                            "family": family,
                            "skip": skip,
                            "rank": index + 1,
                            "top": int(index == 0),
                            "true_score": ranking[index]["score"],
                            "best_absent": other["score"],
                        }
                    )
    save_csv("order_expanded" if expanded else "order_planted", results)
    counts = Counter((r["items"], r["loading"], r["gap"]) for r in results if r["top"])
    return {
        "cases": len(results),
        "per_configuration": 8,
        "candidates_per_test": len(ranking),
        "rank_one": [
            {"items": k, "loading": w, "gap": gap, "success": counts[k, w, gap]}
            for k in (16, 28)
            for w in (0.65, 0.84, 0.94)
            for gap in (0, 1)
        ],
        "max_score_with_seed_removed": max(r["best_absent"] for r in results),
    }


def recognition(a, b):
    rng = np.random.default_rng(90099)
    records = []
    for name, y, seed, skip in [
        ("v1", a, 100, 7),
        ("v2", b, 123, 8),
        ("v2 scrambled", b[rng.permutation(len(b))], 123, 8),
    ]:
        for k in [20, y.shape[1]]:
            res = scan(y[:, :k], range(256))
            j = next(
                i
                for i, r in enumerate(res)
                if (r["family"], r["seed"], r["skip_blocks"]) == ("legacy", seed, skip)
            )
            rival = next(r for i, r in enumerate(res) if i != j)
            records.append(
                {
                    "file": name,
                    "questions": k,
                    "candidates": len(res),
                    "seed": seed,
                    "skip": skip,
                    "score": res[j]["score"],
                    "rank": j + 1,
                    "best_other": rival["score"],
                    "rival_seed": rival["seed"],
                    "rival_skip": rival["skip_blocks"],
                    "rival_generator": rival["family"],
                }
            )
    save_csv("order_search", records)
    return records


def position_checks(a):
    e = old.draws()[2]
    shuffle = old.order()
    rng = np.random.default_rng(82003)
    fits = []
    for col in [12, 16, 20, 27]:
        p = match(a[:, :col], e[:, :col])
        ok = int(np.sum(p == shuffle))
        if col == 27:
            if ok != old.N:
                raise ValueError(
                    "Fitted permutation differs from the 631-position rule"
                )
            continue
        # Check scales after the fitted block, against independently reassigned noise rows.
        for j in range(col, 27, 4):
            sl = slice(j, j + 4)
            scores = [
                contrast_r(a[:, sl], e[rng.permutation(len(p)), sl])
                for _ in range(1000)
            ]
            fits.append(
                {
                    "fit_items": col,
                    "order_matches": ok,
                    "tested_from": j + 1,
                    "tested_to": min(j + 4, 27),
                    "contrast_r": contrast_r(a[:, sl], e[p, sl]),
                    "identity_r": contrast_r(a[:, sl], e[:, sl]),
                    "wrong_order_mean": np.mean(scores),
                    "wrong_order_max": max(scores),
                }
            )
    save_csv("order_transfer", fits)
    sizes = range(589, 1589)
    observed = np.array([np.sum(old.order(total=total) == p) for total in sizes])
    save_csv(
        "order_sizes",
        [
            {"pool": s, "positions": int(v), "out_of": old.N}
            for s, v in zip(sizes, observed, strict=True)
        ],
    )
    wrong = [np.sum(old.order(seed=s) == p) for s in range(1000) if s != 321]
    no_products = old.reproduce(interactions=False)
    return {
        "full_order_matches": int(np.sum(shuffle == p)),
        "unshuffled_identity_matches": int(np.sum(shuffle == np.arange(len(shuffle)))),
        "total_range": [sizes.start, sizes.stop - 1],
        "top_sizes": [
            [sizes[int(i)], int(observed[i])] for i in np.argsort(-observed)[:5]
        ],
        "pool_589": int(observed[0]),
        "pool_631": int(observed[631 - 589]),
        "wrong_shuffle_seed_trials": len(wrong),
        "wrong_shuffle_seed_max_positions": max(wrong),
        "ib_changes_no_interactions": np.sum(
            a[:, 20:24] != no_products[:, 20:24], axis=0
        ),
        "profile_max_fraction_wrong_seed": max(
            np.mean(old.profiles(s) == old.profiles()) for s in range(256) if s != 42
        ),
        "v1_items_max_fraction_wrong_seed": max(
            np.mean(old.reproduce(s) == a) for s in range(256) if s != 100
        ),
    }


def main():
    a = np.asarray(book("buy_old")[1:], int)
    b = np.asarray(book("buy_new")[1:], int)
    if not np.array_equal(a, old.complete()) or not np.array_equal(
        b, np.column_stack([old.profiles(), revised.reproduce()])
    ):
        raise ValueError("Survey mismatch")
    info = position_checks(a[:, 7:])
    print("Order comparison", info, flush=True)
    info["recognition"] = recognition(a[:, 7:], b[:, 7:])
    print("Ranks", [r["rank"] for r in info["recognition"]], flush=True)
    info["simulation"] = planted()
    print(info["simulation"], flush=True)
    info["expanded"] = planted(True)
    print(info["expanded"], flush=True)
    a = np.asarray(book("ads_clean")[1:], int)[:, 5:29]
    p = np.random.default_rng(10101).permutation(len(a))
    test = scan(a[p], range(256), gaps=(0, 1, 2))
    i = next(
        i
        for i, r in enumerate(test)
        if (r["seed"], r["family"], r["skip_blocks"], r["gap"]) == (16, "pcg", 9, 1)
    )
    info["advertising_scrambled"] = {
        "candidates": len(test),
        "true_rank": i + 1,
        "true": test[i],
        "top": test[:3],
    }
    print(info["advertising_scrambled"], flush=True)
    save_obj("order", info)


if __name__ == "__main__":
    main()
