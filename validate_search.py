"""Planted examples and row-shuffled controls for the exploratory screen."""

import numpy as np
from scipy.stats import rankdata

from output import save_csv, save_obj
from sources import book
from structure import draw, layouts, locate_noise

BANK = (0, 1, 7, 11, 16, 42, 123)
APIS = ("legacy", "pcg", "R")
WIDTHS = range(1, 9)


def planted(family, seed, reverse, mode, gap=1, skip=13):
    n, p, d = 353, 12, 4
    start = n * d + skip
    z = draw(seed, family, start + p * (n + gap))
    factors = z[: n * d].reshape(n, d)
    noise = z[start:].reshape(p, n + gap)[:, :n].T
    w = np.random.default_rng(42398).standard_normal((d, p))
    w /= np.linalg.norm(w, axis=0)
    sign = np.where(np.arange(p) % 3 == 1, -1, 1)
    data = (factors @ w + 0.68 * noise) * sign
    if mode == "affine":
        data = 16.1 - 3.4 * data
    elif mode == "clipped":
        data = np.clip(np.round(3 + data), 1, 5)
    elif mode == "rank":
        data = np.ceil(5 * rankdata(data, axis=0) / n)
    elif mode == "exponential":
        data = np.exp(0.45 * data + 1)
    elif mode == "monotone":
        data = np.tanh(data)
    if reverse:
        data = data[::-1]
    return data, start + np.arange(p) * (n + gap), d


def main():
    output = []
    for family, seed, reverse in [
        ("legacy", 123, False),
        ("pcg", 16, True),
        ("R", 11, True),
    ]:
        for mode in ["affine", "clipped", "rank", "exponential", "monotone"]:
            data, expected, d = planted(family, seed, reverse, mode)
            top = layouts(data, BANK, APIS, WIDTHS)[0]
            loc = locate_noise(data, top["seed"], top["family"], top["width"])
            count = sum(a["start"] == q for a, q in zip(loc, expected))
            output.append(
                {
                    "planted": family,
                    "seed": seed,
                    "reverse": reverse,
                    "mode": mode,
                    "detected": top["family"],
                    "chosen_seed": top["seed"],
                    "width": top["width"],
                    "row_order": top["row_order"],
                    "adjusted_R2": top["adjusted"],
                    "correct_starts": int(count),
                    "items": len(loc),
                }
            )
            assert top["family"] == family and top["seed"] == seed and d == top["width"]
            assert top["row_order"] == (-1 if reverse else 1)
    save_csv("planted", output)
    # Two difficult alternatives. Whole-row shuffles preserve every inter-item
    # covariance and exact marginal. Unrelated seed preserves construction.
    data, _, _ = planted("pcg", 16, False, "rank")
    rng = np.random.default_rng(151201)
    permuted = []
    for i in range(50):
        q = data[rng.permutation(len(data))]
        permuted.append(layouts(q, BANK, APIS, WIDTHS)[0]["adjusted"])
    unsearched = []
    for i in range(30):
        q, _, _ = planted("pcg", 31800 + i, False, "rank")
        unsearched.append(layouts(q, BANK, APIS, WIDTHS)[0]["adjusted"])
    # Reconstruct the second search pass on two empirical discoveries.
    ads = np.array(book("ads_clean")[1:], float)[:, 5:29]
    buy = np.array(book("buy_new")[1:], float)[:, 7:]
    real = []
    for tag, q in [
        ("ads 1 to 8", ads[:, :8]),
        ("ads 9 to 24", ads[:, 8:]),
        ("buy 1 to 8", buy[:, :8]),
    ]:
        winner = layouts(q, BANK, APIS, WIDTHS)[0]
        real.append(dict(block=tag, **winner))
    save_csv("mixtures", real)
    starts = locate_noise(ads, 16, "pcg", 6)
    assert all(t["start"] == 5067 + 564 * j for j, t in enumerate(starts))
    save_csv("ads_noise", starts)
    out = {
        "number_plant": len(output),
        "planted_min_adjusted_R2": min(x["adjusted_R2"] for x in output),
        "correct_offsets": sum(x["correct_starts"] for x in output),
        "total_offsets": sum(x["items"] for x in output),
        "shuffled_controls": len(permuted),
        "maximum_shuffled_adjusted_R2": max(permuted),
        "absent_seed_controls": len(unsearched),
        "maximum_absent_adjusted_R2": max(unsearched),
    }
    print(out)
    save_obj("search_validation", out)


if __name__ == "__main__":
    main()
