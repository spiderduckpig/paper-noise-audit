"""Baseline, reverse coding, paired tests and figure alignment in the teacher paper."""

import io
from itertools import combinations

import numpy as np
from PIL import Image
from pypdf import PdfReader
from scipy.ndimage import distance_transform_edt
from scipy.stats import mannwhitneyu, rankdata, spearmanr, wilcoxon

from output import save_csv, save_obj
from replay_teacher import EXPECTED, demographics, digest, reproduce
from sources import book, source

# Transcribed from the embedded raster and the typeset table on page 182.
FIG7 = [
    0.11,
    0.04,
    -0.02,
    0.15,
    0.08,
    0.20,
    0.41,
    0.82,
    0.17,
    0.29,
    0.29,
    0.70,
    0.48,
    0.27,
    0.21,
]
TABLE3 = [
    0.14,
    0.06,
    -0.05,
    0.07,
    0.14,
    0.19,
    0.41,
    0.82,
    0.17,
    0.16,
    0.26,
    0.70,
    0.53,
    0.32,
    0.28,
]
TABLE2 = [[50.12, 11.38, 55.05, 12.04], [49.86, 11.45, 50.28, 13.81]]
REVERSE = [1, 3, 5, 10, 20]  # zero-based
CAL = {
    # PDF page and image indices (zero-based), x centers, y intercept and slope
    4: (7, 0, 254.3, 638.1, 465.4 + 20 * 7.332, -7.332),
    5: (7, 1, 229.73, 746.75, 325.58, -20.17),
    6: (8, 0, 248.3, 623.8, 453.9 + 20 * 6.275, -6.275),
}


def alpha(x):
    return 4 / 3 * (1 - x.var(0).sum() / x.sum(1).var())


def recode(x):
    x = x.copy()
    x[:, REVERSE] = 6 - x[:, REVERSE]
    return x


def compare_correlations(x, post):
    ix = np.triu_indices(6, 1)
    records = []
    for time, data in [("baseline", x), ("post", post)]:
        for i, b in enumerate(data.reshape(-1, 6, 4).transpose(1, 0, 2)):
            v = recode(data)[:, 4 * i : 4 * i + 4]
            records.append(
                {
                    "time": time,
                    "scale": "S" + str(1 + i),
                    "raw_alpha": alpha(b),
                    "scored_alpha": alpha(v),
                    "reversed_items": sum(i * 4 <= k < i * 4 + 4 for k in REVERSE),
                }
            )
    save_csv("teacher_reliability", records)

    def rho(v):
        return spearmanr(v.reshape(-1, 6, 4).mean(2), axis=0).statistic[ix]

    baseline = rho(recode(x)).round(2)
    assert np.array_equal(baseline, FIG7)
    rpost = rho(recode(post)).round(2)
    rraw = rho(x).round(2)
    out = []
    for j, (a, b) in enumerate(combinations(range(6), 2)):
        out.append(
            {
                "pair": f"S{a + 1} S{b + 1}",
                "figure7": FIG7[j],
                "table3": TABLE3[j],
                "scored_baseline": baseline[j],
                "raw_baseline": rraw[j],
                "scored_post": rpost[j],
                "disagreement": int(FIG7[j] != TABLE3[j]),
            }
        )
    save_csv("teacher_correlations", out)
    return {
        "figure_matches": int(np.sum(baseline == FIG7)),
        "table_matches": int(np.sum(baseline == TABLE3)),
        "post_table_matches": int(np.sum(rpost == TABLE3)),
        "below_point70": sum(
            row["scored_alpha"] < 0.7 for row in records if row["time"] == "baseline"
        ),
    }


def tests(p, raw, post, saved):
    delta = p[:, 1] - p[:, 0]
    records = []
    summary = []
    for g, (label, sl) in enumerate(
        [("experimental", slice(0, 60)), ("control", slice(60, 120))]
    ):
        v = p[sl]
        summary.append(
            {
                "group": label,
                "mean_pre": v[:, 0].mean(),
                "sd_pre": v[:, 0].std(ddof=1),
                "mean_post": v[:, 1].mean(),
                "sd_post": v[:, 1].std(ddof=1),
                "printed_pre": TABLE2[g][0],
                "printed_sd_pre": TABLE2[g][1],
                "printed_post": TABLE2[g][2],
                "printed_sd_post": TABLE2[g][3],
            }
        )
    save_csv("teacher_table2", summary)
    between = {}
    for label, q in [
        ("subtract saved scores", delta),
        ("stored two decimal delta", saved),
        ("scored integer totals", (recode(post) - recode(raw)).sum(1)),
        ("unreversed integer totals", (post - raw).sum(1)),
    ]:
        for group, a in [("experimental", q[:60]), ("control", q[60:])]:
            t = wilcoxon(
                a,
                alternative="two-sided",
                zero_method="wilcox",
                correction=False,
                method="asymptotic",
            )
            nn = a[a != 0]
            rank = rankdata(abs(nn))
            plus, minus = rank[nn > 0].sum(), rank[nn < 0].sum()
            assert t.statistic == min(plus, minus)
            records.append(
                {
                    "input": label,
                    "group": group,
                    "n_nonzero": len(nn),
                    "W": t.statistic,
                    "p": t.pvalue,
                    "positive_ranks": plus,
                    "negative_ranks": minus,
                }
            )
        u = mannwhitneyu(q[:60], q[60:], alternative="two-sided")
        between[label] = {
            "U_experimental": u.statistic,
            "p": u.pvalue,
            "A": u.statistic / 3600,
        }
    save_csv("teacher_wilcoxon", records)
    return between


def figures(p, iters=10000):
    """Check pixel support, not bijection between rows and visible point centers.

    Calibration constants come from the axes of the embedded PNGs. Shuffle the
    same pre/post pairs within groups across all three figures. The decoys are
    descriptive because even the jitter type and seed were found retrospectively.
    """
    reader = PdfReader(source("teach_paper"))
    rng = np.random.default_rng(821531)
    ix = rng.random((iters, 2, 60)).argsort(axis=2)
    decoy = np.zeros(iters, int)
    decoy0 = np.zeros(iters, int)
    n = n0 = 0
    out = []
    for j, (page, k, x1, x2, b, a) in CAL.items():
        im = reader.pages[page].images[k].data
        pic = np.asarray(Image.open(io.BytesIO(im)).convert("RGB")).astype(int)
        red, green, blue = pic.transpose(2, 0, 1)
        control = (red < 100) & (green < 158) & (blue > 145)
        experimental = (red > 226) & (green < 180) & (blue < 95)
        control[control.sum(axis=1) > 70] = False
        control[:, int(x1 + 128) :] = False
        dist = np.stack([distance_transform_edt(~m) for m in [control, experimental]])
        yy = p[:, 0] if j == 4 else p[:, 1] if j == 6 else p[:, 1] - p[:, 0]
        ys = np.rint(a * np.stack([yy[60:], yy[:60]]) + b).astype(int)
        q = np.random.default_rng(7)
        offsets = (
            q.normal(0, 0.06, (2, 60)) if j == 5 else q.uniform(-0.08, 0.08, (2, 60))
        )
        xs = np.rint(np.array([[x1], [x2]]) + (x2 - x1) * offsets).astype(int)
        d = dist[np.arange(2)[:, None], ys, xs]
        yperm = ys[np.arange(2)[:, None], ix]
        alt = dist[np.arange(2)[:, None], yperm, xs]
        radius = np.sqrt(5)
        c = (alt <= radius).sum((1, 2))
        decoy += c
        decoy0 += (alt == 0).sum((1, 2))
        n += int((d <= radius).sum())
        n0 += int((d == 0).sum())
        out.append(
            {
                "figure": j,
                "direct": int((d == 0).sum()),
                "within_radius": int((d <= radius).sum()),
                "n": 120,
                "max_pixels": d.max(),
                "shuffles": iters,
                "mean_shuffle_within": c.mean(),
                "max_shuffle_within": c.max(),
            }
        )
    save_csv("teacher_figure_checks", out)
    return {
        "total": 360,
        "radius": np.sqrt(5),
        "within_radius": n,
        "direct": n0,
        "shuffles": iters,
        "shuffle_mean_within": decoy.mean(),
        "shuffle_max_within": decoy.max(),
        "shuffle_max_direct": decoy0.max(),
    }


def logs():
    log = book("teach", "SESSION_LOGS_EXPERIMENTAL")
    ix = log[0].index
    sessions = log[1:]
    weeks = np.bincount([v[ix("week_index")] for v in sessions])[1:]
    totals = {}
    for name, t in [
        ("all", sessions),
        ("toolkit_flagged", [r for r in sessions if r[ix("used_iot_toolkit")] == 1]),
    ]:
        totals[name] = dict(
            sessions=len(t),
            **{
                k: sum(r[ix(k)] for r in t)
                for k in ["events_total", "events_offline", "events_lost"]
            },
        )
    return {
        "weeks": len(weeks),
        "mean": weeks.mean(),
        "sd": weeks.std(ddof=1),
        "totals": totals,
    }


def diagnostic(x, independent=False):
    """Overall KMO and Bartlett's sphericity test. See METHODS.md for conventions."""
    n, k = x.shape
    m = (x - x.mean(0)) / np.linalg.norm(x - x.mean(0), axis=0)
    r = m.T @ m
    eigenvalues, axes = np.linalg.eigh(r)
    if eigenvalues[0] <= 0:
        raise ValueError("A positive definite correlation matrix is required")
    q = (axes / eigenvalues) @ axes.T
    partial = -q / np.sqrt(np.outer(q.diagonal(), q.diagonal()))
    pairs = np.triu_indices(k, 1)
    alpha = np.sum(r[pairs] ** 2)
    beta = np.sum(partial[pairs] ** 2)
    kmo = alpha / (alpha + beta)
    logdet = np.log(eigenvalues).sum()
    if independent:
        # Check partial correlations by directly residualizing each pair on all other columns.
        residual = []
        for i, j in combinations(range(k), 2):
            left = np.delete(m, [i, j], axis=1)
            v = m[:, [i, j]]
            t = v - left @ np.linalg.lstsq(left, v, rcond=None)[0]
            residual.append(np.corrcoef(t.T)[0, 1])
        assert np.allclose(residual, partial[pairs], atol=1e-10, rtol=0)
        assert (
            abs(2 * np.log(np.linalg.svd(m, compute_uv=False)).sum() - logdet) < 1e-10
        )
    return kmo, -(n - 1 - (2 * k + 5) / 6) * logdet, eigenvalues[::-1]


def factor_checks(raw, post):
    summary = book("teach", "EFA_SUMMARY")
    reported = dict(zip(summary[0], summary[1], strict=True))
    # Figure and text on journal page 182 were also visually checked.
    assert [
        reported[k]
        for k in [
            "item_count",
            "sample_size_n",
            "KMO_overall",
            "Bartlett_chi2_approx",
            "Bartlett_df",
        ]
    ] == [24, 120, 0.926, 2601.21, 276]
    records = []
    for name, a in [("baseline", raw), ("post", post)]:
        for method, x in [("Pearson", a), ("Spearman", rankdata(a, axis=0))]:
            kmo, chi, w = diagnostic(x, True)
            k2, c2, w2 = diagnostic(
                recode(a) if method == "Pearson" else rankdata(recode(a), axis=0)
            )
            assert np.allclose([k2, c2], [kmo, chi], rtol=1e-12)
            assert np.allclose(w, w2, rtol=1e-12)
            records.append(
                {
                    "time": name,
                    "correlation": method,
                    "kmo": kmo,
                    "printed_kmo": 0.926,
                    "bartlett": chi,
                    "printed_bartlett": 2601.21,
                    "df": 276,
                    "eigen_1": w[0],
                    "eigen_2": w[1],
                    "eigen_3": w[2],
                }
            )
    save_csv("teacher_diagnostics", records)
    # A deliberately simple rival to the reported extraction. It should match all loadings
    # up to signs, order and rounding if the table actually contains unrotated PCA.
    from itertools import permutations

    load = np.array([r[2:5] for r in book("teach", "EFA_LOADINGS_24ITEMS")[1:]], float)
    assert load.shape == (24, 3)
    metrics = []
    for x in [raw, recode(raw)]:
        w, V = np.linalg.eigh(np.corrcoef(x.T))
        pca = V[:, -3:] * np.sqrt(w[-3:])
        for perm in permutations(range(3)):
            candidate = pca[:, perm]
            signed = candidate * np.sign((candidate * load).sum(0))
            metrics.append(float(np.sqrt(np.mean((signed - load) ** 2))))
    return {"unrotated_PCA_best_RMSE": min(metrics), "diagnostics": records}


def main():
    demo = book("teach", "PARTICIPANTS")[1:]
    scores = book("teach", "DIGITAL_COMP_PREPOST")[1:]
    pre = book("teach", "ITEMS_BASELINE_RAW")[1:]
    post = book("teach", "ITEMS_POST_RAW")[1:]
    assert all(
        [r[0] for r in demo] == [r[0] for r in data] for data in [scores, pre, post]
    )
    assert [r[1] for r in scores] == ["Experimental"] * 60 + ["Control"] * 60
    _, l, a, i = demographics(11)
    assert all(
        q[5] == l[j] and q[6] == a[j] and int(q[7][-2:]) == i[j]
        for j, q in enumerate(demo)
    )
    x = reproduce()
    y = np.array(post)[:, 1:25].astype(int)
    assert digest(x) == EXPECTED and np.array_equal(
        x, np.array(pre)[:, 1:25].astype(int)
    )
    seed_rates = [np.mean(reproduce(s) == x) for s in range(256) if s != 11]
    p = np.array([t[8:10] for t in scores])
    stored_delta = np.array([t[10] for t in scores])
    assert np.allclose(stored_delta, (p[:, 1] - p[:, 0]).round(2))
    reconstructed = (np.c_[recode(x).mean(1), recode(y).mean(1)] - 1) * 25
    assert np.allclose(p, reconstructed, rtol=0, atol=0.0050001)
    out = {
        "administrative": 360,
        "baseline": x.size,
        "sha256": digest(x),
        "wrong_seed_max": max(seed_rates),
        "score_max_abs_difference": np.max(abs(p - reconstructed)),
        "correlations": compare_correlations(x, y),
        "between": tests(p, x, y, stored_delta),
        "marker_checks": figures(p),
        "factor_checks": factor_checks(x, y),
        "usage": logs(),
    }
    print(out)
    save_obj("teacher", out)


if __name__ == "__main__":
    main()
