"""Row-order-independent screening of a proposed seeded measurement model.

Only grouped, complete numeric items are supported. A typical application is a
questionnaire with four questions per scale. Results are leads, never verdicts.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import block_diag, helmert
from scipy.optimize import linear_sum_assignment
from scipy.special import ndtr, ndtri

from structure import draw
from tables import sheets


def center(x, axis=0):
    y = x - x.mean(axis=axis, keepdims=True)
    return y / np.maximum(np.linalg.norm(y, axis=axis, keepdims=True), 1e-15)


def geometry(k, width=4):
    sizes = [min(width, k - j) for j in range(0, k, width)]
    if len(sizes) < 3 or min(sizes) < 2:
        raise ValueError("At least three groups with two or more items are needed.")
    h = block_diag(*[helmert(n) for n in sizes])
    label = np.repeat(np.arange(len(sizes)), np.array(sizes) - 1)
    return h, label[:, None] > label[None, :]


def fingerprint(y, width=4):
    """Within-scale differences remove a shared level. Compare *between* scales."""
    h, select = geometry(y.shape[1], width)
    q = center(y) @ h.T
    return center(np.corrcoef(q.T)[select]), select, h


def scan(y, seeds, families=("legacy", "pcg"), max_skip=24, width=4, gaps=(0,)):
    """Search item-by-item error blocks after 0..max_skip blocks of n normals."""
    if not np.isfinite(y).all() or (np.ptp(y, axis=0) == 0).any():
        raise ValueError("Use complete, nonconstant columns")
    n, k = y.shape
    target, select, h = fingerprint(y, width)
    if not np.isfinite(target).all():
        raise ValueError("Degenerate scale contrast")
    trials = []
    if max_skip < 0 or not len(gaps) or min(gaps) < 0:
        raise ValueError("Offsets and skips must be nonnegative")
    # The gap is the number of additional draws between neighboring items.
    starts = {
        gap: np.arange(max_skip + 1)[:, None] * n + np.arange(k)[None, :] * (n + gap)
        for gap in gaps
    }
    for fam in families:
        for seed in seeds:
            z = draw(seed, fam, n * (k + max_skip) + (k - 1) * max(gaps))
            # Unscaled centered Gaussian contrasts have unit population variance.
            # Use their sample covariances for a fast score.
            windows = np.lib.stride_tricks.sliding_window_view(z, n)
            for gap, ix in starts.items():
                candidates = windows[ix]
                a = h @ candidates
                a -= a.mean(2, keepdims=True)
                patterns = (a @ a.transpose(0, 2, 1))[:, select]
                similarity = center(patterns, axis=1) @ target
                for j, v in enumerate(similarity):
                    trials.append(
                        {
                            "family": fam,
                            "seed": int(seed),
                            "skip_blocks": j,
                            "gap": int(gap),
                            "score": float(v),
                        }
                    )
    return sorted(trials, key=lambda r: -r["score"])


def thresholds(y):
    lo = np.empty_like(y, dtype=float)
    hi = np.empty_like(lo)
    for j, col in enumerate(y.T):
        _, index, num = np.unique(col, return_inverse=True, return_counts=True)
        cut = np.r_[-8.0, ndtri(num.cumsum()[:-1] / len(y)), 8.0]
        lo[:, j] = cut[index]
        hi[:, j] = cut[index + 1]
    return lo, hi


def match(y, eps, weight=0.81, slack=0.115, width=4):
    """Estimate a permutation from a chosen subset of complete scales.

    Treat category frequencies as approximate normal cutpoints. For each
    proposed pair of observed and generated rows, intersect the compatible
    latent-value intervals across a scale. A soft penalty accommodates
    deviations from the working normal and equal-loading assumptions.
    """
    n, k = y.shape
    if n > 1800 or eps.shape != y.shape or not 0 < weight < 1 or slack <= 0:
        raise ValueError("Use the same shape for both arrays, up to 1,800 rows")
    lo, hi = thresholds(y)
    noise = np.sqrt(1 - weight**2) * eps
    distance = np.zeros((n, n))
    for i in range(0, k, width):
        r = slice(i, i + width)
        left = np.max((lo[:, None, r] - noise[None, :, r]) / weight, axis=2)
        right = np.min((hi[:, None, r] - noise[None, :, r]) / weight, axis=2)
        probability = ndtr(right + 1.5 * slack) - ndtr(left - 1.5 * slack)
        distance += (
            -np.log(np.maximum(1e-4, probability))
            + 0.5 * (np.maximum(0, left - right) / slack) ** 2
        )
    return linear_sum_assignment(distance)[1]


def within(x, width=4):
    out = np.asarray(x, float).copy()
    for j in range(0, x.shape[1], width):
        out[:, j : j + width] -= out[:, j : j + width].mean(1, keepdims=True)
    return out / np.linalg.norm(out)


def contrast_r(y, noise, width=4):
    return float(np.sum(within(y, width) * within(noise, width)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--fields", required=True, help="Zero-based range, e.g. 7:34")
    p.add_argument("--sheet", type=int, default=0)
    p.add_argument("--width", type=int, default=4)
    p.add_argument("--max-skip", type=int, default=24)
    p.add_argument("--gaps", type=int, nargs="+", default=[0, 1])
    p.add_argument("--seeds", type=int, nargs="+", default=list(range(256)))
    p.add_argument("--families", nargs="+", default=["legacy", "pcg"])
    args = p.parse_args()
    fields = slice(*(int(v) if v else None for v in args.fields.split(":")))
    raw = next(rows for sheet, rows in sheets(args.file) if sheet == args.sheet)
    x = np.array([r[fields] for r in raw[1:]], float)
    print(
        json.dumps(
            scan(x, args.seeds, args.families, args.max_skip, args.width, args.gaps)[
                :6
            ],
            indent=2,
        )
    )
