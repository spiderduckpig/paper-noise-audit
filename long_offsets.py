"""Scan long contiguous windows for shifted statistical RNG signatures.

This is a screening tool. It outputs positions, never cell values. Review the
purpose of a matched field before trying to reproduce or interpret a hit.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft

from structure import draw
from tables import READ_ERRORS, columns, sheets


def sweep(x, stream, directions=(1, -1), batch=12):
    """Largest absolute rolling Pearson correlation in each column and orientation."""
    n, d = x.shape
    if not np.isfinite(x).all() or (x.std(0) == 0).any() or len(stream) < n:
        raise ValueError(
            "Choose finite, varying columns, with at least as many draws as rows"
        )
    s = np.r_[0, stream.cumsum()]
    ss = np.r_[0, (stream**2).cumsum()]
    length = len(stream)
    denom = np.maximum(1e-30, ss[n:] - ss[:-n] - (s[n:] - s[:-n]) ** 2 / n) ** 0.5
    # Circular convolution without end padding is exact on the fully overlapping region.
    nf = next_fast_len(length, real=True)
    st = rfft(stream.astype(np.float32), n=nf)
    for start in range(0, d, batch):
        y = x[:, start : start + batch].T
        y = y - y.mean(1, keepdims=True)
        y = y / np.linalg.norm(y, axis=1, keepdims=True)
        for direction in directions:
            w = y[:, ::-direction].astype(np.float32)
            r = irfft(rfft(w, n=nf) * st, n=nf)[:, n - 1 : length]
            r /= denom
            loc = abs(r).argmax(1)
            for j, k in enumerate(loc):
                yield start + j, direction, int(k), float(r[j, k])


def test_file(path, seeds, families, limit, minimum, threshold, both=True):
    count = 0
    hits = []
    for sheet, rows in sheets(path):
        n = len(rows) - 1
        if n < minimum or n > limit:
            continue
        data = [(j, x) for j, x, _ in columns(rows) if np.isfinite(x).all()]
        if not data:
            continue
        x = np.stack([v for _, v in data], axis=1)
        count += len(data)
        size = min(limit, max(n, 4096, n * 90))
        for seed in seeds:
            for family in families:
                stream = draw(seed, family, size)
                for j, d, k, r in sweep(x, stream, (1, -1) if both else (1,)):
                    if abs(r) < threshold:
                        continue
                    a = x[::d, j]
                    b = stream[k : k + n]
                    mid = n // 2
                    r0, r1 = [
                        np.corrcoef(a[i], b[i])[0, 1]
                        for i in (slice(0, mid), slice(mid, None))
                    ]
                    hits.append(
                        {
                            "sheet": sheet,
                            "column": data[j][0],
                            "n": n,
                            "seed": seed,
                            "family": family,
                            "orientation": d,
                            "offset": k,
                            "r": round(r, 7),
                            "first": float(r0) if np.isfinite(r0) else None,
                            "second": float(r1) if np.isfinite(r1) else None,
                        }
                    )
    return {"file": path.name, "columns": count, "hits": hits}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", nargs="+", type=Path)
    p.add_argument("--seeds", nargs="+", type=int, default=[42, 123, 0, 7, 2025, 2026])
    p.add_argument(
        "--families", nargs="+", default=["legacy-U", "pcg-U", "legacy", "pcg"]
    )
    p.add_argument("--limit", type=int, default=65536)
    p.add_argument("--minimum", type=int, default=100)
    p.add_argument("--threshold", type=float, default=0.72)
    p.add_argument("--forward-only", action="store_true")
    options = p.parse_args()
    names = []
    for f in options.inputs:
        if f.is_dir():
            names.extend(
                sorted(
                    t
                    for t in f.iterdir()
                    if t.suffix.lower() in {".csv", ".tsv", ".xlsx"}
                )
            )
        else:
            names.append(f)
    total = 0
    for i, f in enumerate(names):
        try:
            data = test_file(
                f,
                options.seeds,
                options.families,
                options.limit,
                options.minimum,
                options.threshold,
                not options.forward_only,
            )
            print(json.dumps(data), flush=True)
            total += data["columns"]
        except READ_ERRORS as ex:
            print(json.dumps({"file": f.name, "error": type(ex).__name__}), flush=True)
        if i % 50 == 0:
            print(
                f"{i + 1} files processed, {total} columns", file=sys.stderr, flush=True
            )
    print(f"{len(names)} files attempted, {total} complete columns", file=sys.stderr)
