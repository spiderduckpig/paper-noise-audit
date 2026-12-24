"""Screen a numeric item block for seeded mixtures and shifted noise.

Row and column slices use zero-based Python indexing after the header.
Ranked search scores are descriptive leads, not significance tests.
"""

import argparse
import json
import random
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

from rng_catalog import r_normal, r_uniform
from scan import PRIMARY, standard
from tables import sheets

SEEDS = tuple(
    dict.fromkeys(
        PRIMARY + (11, 16, 22, 33, 321, 456, 789, 555, 777, 999, 2023, 123456)
    )
)
FAMILIES = ("legacy", "pcg", "R")


def draw(seed, family, n):
    if family == "R":
        return r_normal(seed, n)
    if family == "R-U":
        return r_uniform(seed, n)
    if family == "python":
        r = random.Random(seed)
        return np.fromiter((r.gauss(0, 1) for _ in range(n)), float)
    if family == "legacy":
        return np.random.RandomState(seed).standard_normal(n)
    if family == "pcg":
        return np.random.default_rng(seed).standard_normal(n)
    if family == "legacy-U":
        return np.random.RandomState(seed).random_sample(n)
    if family == "pcg-U":
        return np.random.default_rng(seed).random(n)
    raise ValueError(family)


def layouts(block, seed_list=SEEDS, families=FAMILIES, dims=range(1, 10), reverse=True):
    """Rank mixture candidates via mean R-squared of projections, independent of signs."""
    n, _k = block.shape
    assert np.isfinite(block).all()
    y = standard(block.T).T
    live = np.ptp(block, axis=0) > 0
    if not live.any():
        return []
    y = y[:, live]
    results = []
    for fam in families:
        for s in seed_list:
            z = draw(s, fam, n * max(dims))
            for d in dims:
                if d >= n:
                    continue
                x = z[: n * d].reshape(n, d)
                Q = np.linalg.qr(x - x.mean(axis=0), mode="reduced")[0]
                for direction in [1, -1] if reverse else [1]:
                    r2 = np.sum((Q.T @ y[::direction]) ** 2, 0)
                    score = float(r2.mean())
                    results.append(
                        {
                            "seed": int(s),
                            "family": fam,
                            "width": d,
                            "row_order": direction,
                            "mean_R2": score,
                            "adjusted": float(1 - (1 - score) * (n - 1) / (n - 1 - d)),
                        }
                    )
    return sorted(results, key=lambda r: -r["adjusted"])


def locate_noise(block, seed, family, width=None, skip=0, stream_length=None):
    """Locate each item's residual in either direction, at any start, with either sign.

    The default projects out the chosen row-wise mixture. With no fitted mixture,
    specify width=None for centered items alone. No sample records are returned.
    """
    n, k = block.shape
    N = stream_length or (k + max(15, width or 0)) * n + skip
    z = draw(seed, family, N)
    basis = np.ones((n, 1))
    if width:
        basis = np.c_[basis, z[skip : skip + n * width].reshape(n, width)]
    hits = []
    rolling = np.r_[0, z.cumsum()]
    squares = np.r_[0, (z * z).cumsum()]
    norms = np.sqrt(
        np.maximum(
            1e-24, squares[n:] - squares[:-n] - (rolling[n:] - rolling[:-n]) ** 2 / n
        )
    )
    for direction in (1, -1):
        y = block[::direction]
        v = y - basis @ np.linalg.lstsq(basis, y, rcond=None)[0]
        v = standard(v.T)
        for j, a in enumerate(v):
            if not np.isfinite(a).all():
                continue
            r = fftconvolve(z, a[::-1], mode="valid") / norms
            b = int(abs(r).argmax())
            hits.append(
                {
                    "item": j,
                    "start": b,
                    "correlation": float(r[b]),
                    "row_order": direction,
                }
            )
    best = [
        max((r for r in hits if r["item"] == j), key=lambda r: abs(r["correlation"]))
        for j in range(k)
    ]
    return best


def output_layout(
    block, seed_list=SEEDS, families=FAMILIES, dims=range(1, 10), stream_length=None
):
    if (
        not 40 <= len(block) <= 6000
        or not 1 <= block.shape[1] <= 160
        or not np.isfinite(block).all()
    ):
        raise ValueError(
            "Choose a complete numeric rectangle, 40 to 6000 rows by 1 to 160 columns"
        )
    fit = layouts(block, seed_list, families, dims)
    w = fit[0]
    sel = locate_noise(
        block, w["seed"], w["family"], w["width"], stream_length=stream_length
    )
    return {
        "n": block.shape[0],
        "items": block.shape[1],
        "top": fit[:5],
        "strongest_windows": sel,
    }


def sliced(arg):
    return slice(*(int(x) if x else None for x in arg.split(":")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--sheet", type=int, default=0)
    parser.add_argument("--fields", type=sliced, default=slice(None))
    parser.add_argument("--rows", type=sliced, default=slice(None))
    parser.add_argument("--seeds", type=int, nargs="+", default=SEEDS)
    parser.add_argument("--families", nargs="+", default=FAMILIES)
    parser.add_argument("--max-width", default=9, type=int)
    parser.add_argument("--stream-length", type=int)
    args = parser.parse_args()
    raw = next(rows for sheet, rows in sheets(args.file) if sheet == args.sheet)
    block = np.array([r[args.fields] for r in raw[1:][args.rows]], float)
    print(
        json.dumps(
            output_layout(
                block,
                args.seeds,
                args.families,
                range(1, args.max_width + 1),
                args.stream_length,
            ),
            indent=2,
        )
    )
