"""Triage correlated item blocks without fitting a full generative model."""

import json
import sys
from pathlib import Path

import numpy as np

from scan import PRIMARY, standard
from tables import READ_ERRORS, columns, sheets


def block_hints(values, wide=False):
    work = np.stack(values).astype(np.float32)
    fields, n = work.shape
    if n < 80:
        return []
    if n > 4500:
        return []
    k = min(160, max(48, fields + 24))
    centered = work - np.nanmean(work, axis=1, keepdims=True)
    centered = np.nan_to_num(centered, nan=0.0)
    X = standard(centered)
    # Strided draws and one block for each field are both common in generated tables.
    seeds = PRIMARY + (21, 11, 100, 101, 123456, 2023, 24, 10, 99) if wide else PRIMARY
    hits = []
    threshold = max(0.24, 5.25 / np.sqrt(n))
    for seed in seeds:
        for name, gen in [
            ("legacy", np.random.RandomState),
            ("pcg", np.random.default_rng),
        ]:
            streams = [
                ("Z", gen(seed).standard_normal((k, n))),
                ("U", gen(seed).random((k, n))),
            ]
            if wide and seed in [42, 0, 123]:
                for d in sorted(
                    {fields - j for j in range(min(6, fields - 1))}
                    | {2, 3, 4, 5, 6, 7, 8, 10, 12, 16, 20}
                ):
                    streams.append(
                        ("Zt" + str(d), streams[0][1].ravel()[: n * d].reshape(n, d).T)
                    )
                    streams.append(
                        ("Ut" + str(d), streams[1][1].ravel()[: n * d].reshape(n, d).T)
                    )
            for kind, M in streams:
                A = standard(M.astype(np.float32))
                if not wide:
                    rho = A @ X.T
                    cc = np.abs(rho)
                else:
                    rho = A @ np.column_stack([X.T, X[:, ::-1].T])
                    cc = np.abs(rho)
                mx = float(cc.max())
                if mx < max(0.43, threshold) and np.sum(cc > threshold) < 4:
                    continue
                i, j = np.nonzero(cc >= threshold)
                if (
                    mx < max(0.54, threshold)
                    and len(set(j % fields)) < 3
                    and len(set(i)) < 3
                ):
                    continue
                keep = np.argsort(-cc[i, j])[:80]
                hits.append(
                    {
                        "seed": seed,
                        "stream": name + "." + kind,
                        "top": round(mx, 4),
                        "count": len(i),
                        "nf": len(set(j % fields)),
                        "nb": len(set(i)),
                        "pairs": [
                            (
                                int(i[z]),
                                int(j[z] % fields),
                                -1 if j[z] >= fields else 1,
                                round(float(rho[i[z], j[z]]), 4),
                            )
                            for z in keep
                        ],
                    }
                )
    return hits


def run(path, wide=False, existing=None):
    seen = {}
    if existing and path.is_dir():
        for l in Path(existing).read_text(encoding="utf-8-sig").splitlines():
            row = json.loads(l)
            seen[row["file"]] = row
    for f in sorted(path.iterdir()) if path.is_dir() else [path]:
        if f.suffix.lower() not in (".csv", ".xlsx", ".tsv"):
            continue
        if f.name in seen:
            print(json.dumps(seen[f.name]), flush=True)
            continue
        logs = []
        try:
            for idx, rows in sheets(f, cols=240):
                if len(rows) < 81 or len(rows) > 4501:
                    continue
                cols = list(columns(rows))
                if not cols:
                    continue
                hints = block_hints([v for _, v, _ in cols], wide)
                logs.append(
                    {
                        "sheet": idx,
                        "n": len(rows) - 1,
                        "fields": [i for i, v, t in cols],
                        "hits": hints,
                    }
                )
            print(json.dumps({"file": f.name, "sheets": logs}), flush=True)
        except READ_ERRORS as e:
            print(json.dumps({"file": f.name, "error": type(e).__name__}), flush=True)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        "--wide" in sys.argv,
        sys.argv[sys.argv.index("--resume") + 1] if "--resume" in sys.argv else None,
    )
