"""Exploratory rank and correlation screen. A candidate is not a verified match."""

import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from rng_catalog import r_normal, r_uniform
from tables import READ_ERRORS, columns, sheets

PRIMARY = (42, 0, 123, 1, 7, 1234, 12345, 2024, 2025, 2026)
EXTRA = (
    2,
    3,
    4,
    5,
    6,
    8,
    9,
    10,
    11,
    12,
    13,
    15,
    17,
    20,
    21,
    22,
    23,
    24,
    25,
    30,
    32,
    37,
    40,
    41,
    43,
    44,
    45,
    50,
    69,
    77,
    99,
    100,
    101,
    111,
    222,
    321,
    456,
    777,
    999,
    1000,
    123456,
    1234567,
    12345678,
    123456789,
    314,
    31415,
    314159,
    271828,
    2019,
    2020,
    2021,
    2022,
    2023,
    2027,
)


def generate(seed, k, expanded=False):
    r = np.random.RandomState(seed)
    p = np.random.default_rng(seed)
    yield "legacy.U", r.random_sample(k)
    yield "pcg.U", p.random(k)
    yield "legacy.Z", np.random.RandomState(seed).standard_normal(k)
    yield "pcg.Z", np.random.default_rng(seed).standard_normal(k)
    rs = np.random.RandomState(seed)
    rs.randint(0, 2)
    yield "legacy.odd.U", rs.random_sample(k)
    py = random.Random(seed)
    yield "py.U", np.fromiter((py.random() for _ in range(k)), float)
    for b in [2, 3, 4, 5, 6, 7, 10]:
        yield "legacy.i" + str(b), np.random.RandomState(seed).randint(0, b, k)
        yield "pcg.i" + str(b), np.random.default_rng(seed).integers(0, b, k)
    if expanded:
        yield "R.U", r_uniform(seed, k)
        yield "R.Z", r_normal(seed, k)
        py = random.Random(str(seed))
        yield "py.string.U", np.fromiter((py.random() for _ in range(k)), float)
        for b in [2, 3, 4, 5, 6, 7, 10]:
            py = random.Random(seed)
            yield (
                "py.i" + str(b),
                np.fromiter((py.randrange(b) for _ in range(k)), float),
            )
        py = random.Random(seed)
        yield "py.Z", np.fromiter((py.gauss(0, 1) for _ in range(k)), float)


def standard(x):
    y = x - x.mean(axis=-1, keepdims=True)
    return y / np.maximum(np.sqrt((y * y).sum(axis=-1, keepdims=True)), 1e-12)


def have(data):
    return np.isfinite(data).all() and np.ptp(data) > 0


def variants(a, text, wide=False):
    # Transform only the numeric fields. Categorical labels are never reported.
    u = np.unique(a[np.isfinite(a)])
    if not 2 <= len(u):
        return
    if len(u) > 10 and not text:
        yield "value", a
        yield "rank", rankdata(a, nan_policy="omit")
        if wide:
            yield "dif", np.diff(a)
            if np.nanmin(a) > 0:
                yield "log", np.log(a)
            if np.isfinite(a).all() and len(a) > 50:
                t = np.linspace(-1, 1, len(a))
                trend = np.polyval(np.polyfit(t, a, 2), t)
                yield "poly2res", a - trend
    else:
        yield "value", a
        if 2 < len(u) <= 6:
            yield "rank", rankdata(a, nan_policy="omit")
            for j, c in enumerate(u):
                if 0.18 < np.mean(a == c) < 0.82 and (text or wide):
                    yield "cat" + str(j), np.where(np.isfinite(a), a == c, np.nan)


def nearby(seeds):
    """Small, explicit seed variants. Does not infer arbitrary hidden transformations."""
    out = []
    for value in seeds:
        s = int(value)
        out.extend([s, s - 1, s + 1, int(str(s)[::-1]), (2**32 - 1) ^ s])
    return tuple(dict.fromkeys(x for x in out if 0 <= x < 2**32))


class Bank:
    def __init__(self, wide=False, seeds=None):
        self.wide = wide
        self.banks = []
        groups = (
            [(PRIMARY, 65536 if wide else 36000), (EXTRA, 2048 if wide else 384)]
            if seeds is None
            else [(seeds, 16384 if wide else 5000)]
        )
        for subset, k in groups:
            names = []
            arr = []
            for seed in subset:
                for fam, z in generate(
                    seed, k, wide and (seed in PRIMARY or seeds is not None)
                ):
                    names.append((seed, fam))
                    arr.append(z.astype(np.float32))
            self.banks.append((names, np.stack(arr)))

    def probe(self, n, fields):
        # Split the evidence. The discovery window and confirmation tail never overlap.
        w = min(80, n // 2 - 2)
        if w < 16:
            return []
        tmp = []
        for v, z, tx in fields:
            for tag, t in variants(z, tx, self.wide):
                for direction in (1, -1):
                    y = t[::direction]
                    if len(y) < 2 * w or not have(y[:w]) or not have(y[w : 2 * w]):
                        continue
                    tmp.append((v, tag, direction, y))
        if not tmp:
            return []
        a = standard(np.stack([f[3][:w] for f in tmp])).astype(np.float32)
        b = standard(np.stack([f[3][w : 2 * w] for f in tmp])).astype(np.float32)
        candidates = []
        for names, seq in self.banks:
            # Conventional contiguous column generation, common small offsets and strides.
            m = seq.shape[1]
            starts = set(range(48 if self.wide else 8)) | set(
                range(0, min(m, 96 * n), n)
            )
            if self.wide:
                for shift in (-2, -1, 1, 2):
                    starts.update(range(n + shift, min(m, 32 * (n + shift)), n + shift))
                starts |= {
                    50,
                    100,
                    128,
                    150,
                    200,
                    256,
                    300,
                    400,
                    500,
                    512,
                    600,
                    700,
                    800,
                    900,
                    1000,
                    1024,
                    1200,
                    1500,
                    2000,
                }
            off = np.array(sorted(t for t in starts if t + 2 * w <= m))
            data = seq[:, off[:, None] + np.arange(w)].reshape(-1, w)
            rho = standard(data) @ a.T
            i, j = np.where(np.abs(rho) > (0.76 if w >= 32 else 0.88))
            if len(i) == 0:
                continue
            src = i // len(off)
            where = off[i % len(off)]
            test = standard(seq[src[:, None], where[:, None] + np.arange(w, 2 * w)])
            check = np.sum(test * b[j], axis=1)
            for ix in np.flatnonzero(
                check * np.sign(rho[i, j]) > (0.73 if w >= 32 else 0.875)
            ):
                v, tag, direction, y = tmp[j[ix]]
                off0 = int(where[ix])
                s = int(src[ix])
                seed, fam = names[s]
                ns = min(len(y), m - off0)
                if ns < 0.98 * len(y):
                    continue
                x = seq[s, off0 : off0 + ns].astype(float)
                mask = np.isfinite(y[:ns])
                if not have(x[mask]):
                    continue
                corr = float(standard(x[mask]) @ standard(y[:ns][mask]))
                if abs(corr) < (0.76 if w >= 32 else 0.89):
                    continue
                candidates.append(
                    {
                        "column": v,
                        "transform": tag,
                        "direction": direction,
                        "seed": seed,
                        "kind": fam,
                        "offset": off0,
                        "n": int(mask.sum()),
                        "r": round(corr, 7),
                        "r1": round(float(rho[i[ix], j[ix]]), 5),
                        "r2": round(float(check[ix]), 5),
                    }
                )
        return candidates


def scan(files, wide=False, seeds=None):
    bank = Bank(wide, seeds)
    seen = 0
    fields = 0
    for f in files:
        rowscreen = []
        try:
            for sheet, rows in sheets(f):
                if len(rows) < 42:
                    continue
                cols = list(columns(rows))
                if not cols:
                    continue
                seen += 1
                fields += len(cols)
                hits = bank.probe(len(rows) - 1, cols)
                rowscreen.append(
                    {
                        "sheet": sheet,
                        "n": len(rows) - 1,
                        "cols": len(cols),
                        "hits": hits,
                    }
                )
            print(json.dumps({"file": f.name, "sheets": rowscreen}), flush=True)
        except READ_ERRORS as e:
            print(json.dumps({"file": f.name, "error": type(e).__name__}), flush=True)
    print(f"{seen} sheets, {fields} columns", file=sys.stderr)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", nargs="+", type=Path)
    p.add_argument("--wide", action="store_true")
    p.add_argument(
        "--seeds", nargs="+", type=int, help="Optional small bank of integer seeds"
    )
    p.add_argument(
        "--nearby",
        action="store_true",
        help="Also try adjacent, digit-reversed and 32-bit complemented seeds",
    )
    args = p.parse_args()
    fs = []
    for f in args.inputs:
        if f.is_dir():
            fs.extend(
                sorted(
                    t
                    for t in f.iterdir()
                    if t.suffix.lower() in {".tsv", ".csv", ".xlsx"}
                )
            )
        else:
            fs.append(f)
    seeds = nearby(args.seeds or PRIMARY) if args.nearby else args.seeds
    scan(fs, args.wide, seeds)
