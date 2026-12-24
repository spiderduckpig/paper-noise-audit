"""Verify the continuous teacher stream, session values and published summaries."""

from copy import deepcopy
from zipfile import ZipFile

import numpy as np
from defusedxml.ElementTree import fromstring
from pypdf import PdfReader
from scipy.ndimage import distance_transform_edt, maximum_filter
from scipy.stats import kendalltau, linregress, t

from output import save_csv, save_obj
from replay_teacher import EXPECTED, digest
from replay_usage import EXTRAS, LOG_HASH, generate_week, log_digest, prepare, reproduce
from sources import book, source


def observed_sessions():
    group = book("teach", "PARTICIPANTS")[1:61]
    assert all(r[1] == "Experimental" for r in group)
    positions = {r[0]: i for i, r in enumerate(group)}
    rows = book("teach", "SESSION_LOGS_EXPERIMENTAL")[1:]
    assert len(rows) == 459 and len(positions) == 60
    assert all(group[positions[r[2]]][6] == r[3] for r in rows)
    assert [r[1] for r in rows] == sorted(r[1] for r in rows)
    # Verify the independent numerical read directly against the Office XML.
    with ZipFile(source("teach")) as f:
        tree = fromstring(f.read("xl/worksheets/sheet14.xml"))
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    v = {c.attrib["r"]: c.findtext(ns + "v") for c in tree.iter(ns + "c")}
    xml = np.array(
        [[float(v[ch + str(i)]) for ch in "FGHIJKLMNO"] for i in range(2, 461)]
    )
    np.testing.assert_array_equal(xml, np.array([r[5:] for r in rows], float))
    out = []
    for k in range(1, 17):
        wk = [r for r in rows if r[1] == k]
        out.append(
            (
                np.array([positions[r[2]] for r in wk]),
                np.array([r[5:] for r in wk], float),
            )
        )
    return out


def compare():
    _, baseline, simulated = reproduce()
    assert digest(baseline) == EXPECTED
    actual = observed_sessions()
    for (p, d), (x, y) in zip(simulated, actual, strict=True):
        np.testing.assert_array_equal(p, x)
        np.testing.assert_array_equal(d, y)
    assert log_digest(actual) == log_digest(simulated) == LOG_HASH
    return actual


def score(weeks, observed):
    records = durations = 0
    for (_, a), (_, b) in zip(weeks, observed, strict=True):
        k = min(len(a), len(b), 10)
        records += np.all(a[:k] == b[:k], axis=1).sum()
        durations += (a[:k, 0] == b[:k, 0]).sum()
    return {"same_duration": int(durations), "same_ten_fields": int(records)}


def controls(observed):
    wrong = [score(reproduce(seed=k)[2], observed) for k in range(256) if k != 11]
    base = score(reproduce()[2], observed)
    return {
        "slots": 160,
        "seed_11": base,
        "alternatives": len(wrong),
        "alternative_max": {k: max(o[k] for o in wrong) for k in base},
        "one_uniform_late": score(reproduce(shift=1)[2], observed),
    }


def trial_extras(observed):
    """Given each correct week start, compare possible repeat counts using only three durations."""
    q, (_, area, _), _ = prepare()
    remote = area[:60] == "Remote_Rural_Hamlet"
    by_week = []
    for i, (p, y) in enumerate(observed, 1):
        h = []
        for k in range(26):
            _, a = generate_week(deepcopy(q), remote, k)
            if np.array_equal(a[:3, 0], y[:3, 0]):
                h.append(k)
        assert EXTRAS.get(i, 0) in h
        sel, a = generate_week(q, remote, EXTRAS.get(i, 0))
        np.testing.assert_array_equal(p, sel)
        by_week.append(
            {
                "week": i,
                "generated_active": len(set(sel)),
                "extra": EXTRAS.get(i, 0),
                "sessions": len(p),
                "three_duration_candidates": " ".join(map(str, h)),
                "correct_later_fields": int((a[3:] == y[3:]).sum()),
                "later_fields": y[3:].size,
            }
        )
    return by_week


def centers(image, x):
    """Locate markers by the centers of colored disks, ignoring the thinner connecting lines."""
    mask = np.max(abs(image - [31, 119, 180]), axis=2) < 60
    dist = distance_transform_edt(mask)
    yy, xx = np.where((maximum_filter(dist, 7) == dist) & (dist > 3))
    groups = [yy[abs(xx - k) < 3] for k in x]
    assert all(len(g) > 0 and np.ptp(g) <= 2 for g in groups)
    return np.array([np.median(g) for g in groups])


def plots():
    pdf = PdfReader(source("teach_paper"))

    def fig(i, j):
        return np.array(pdf.pages[i].images[j].image.convert("RGB"), dtype=int)

    # Figure 9. Find the week locations from the tick marks on the x axis.
    f = fig(10, 0)
    assert f.shape[:2] == (410, 662)
    dark = f.max(2) < 80
    x = np.flatnonzero(dark[355, :])
    y = np.flatnonzero(dark[:, 58])
    assert len(x) == 16 and len(y) == 6
    marker = centers(f, x)
    scale = np.polyfit(y, [36, 34, 32, 30, 28, 26], 1)
    values = np.polyval(scale, marker)
    nearest = np.rint(values).astype(int)
    assert np.max(abs(nearest - values)) < 0.05
    # Figure 8. Fit the vertical scale only to the plotted axis labels.
    f8 = fig(9, 1)
    yy = np.flatnonzero(f8.max(2)[:, 45] < 200)
    assert np.array_equal(yy, [27, 28, 76, 124, 172, 220, 269])
    y8 = np.r_[27.5, yy[2:]]
    pix = centers(f8, np.linspace(57, 504, 24))
    levels = np.polyval(np.polyfit(y8, [10, 8, 6, 4, 2, 0], 1), pix)
    pred = {}
    for name, sheet in [("baseline", 3), ("post", 4)]:
        a = np.array([r[1:25] for r in book("teach", sheet)[1:]], float)
        eigen = np.linalg.eigvalsh(np.corrcoef(a.T))[::-1]
        yy_pred = np.polyval(np.polyfit([10, 8, 6, 4, 2, 0], y8, 1), eigen)
        pred[name] = {
            "max_abs_error_pixels": float(np.max(abs(pix - yy_pred))),
            "within_one_pixel": int(np.sum(abs(pix - yy_pred) <= 1)),
            "first_three": eigen[:3],
        }
    return nearest, {
        "fig9_max_rounding": max(abs(values - nearest)),
        "fig8_estimated_first_three": levels[:3],
        "fig8_check": pred,
    }


def trend(x):
    weeks = np.arange(1, 17)
    m = linregress(weeks, x)
    tau = kendalltau(weeks, x)
    # Closed-form OLS as a separate numerical check.
    sxy = (weeks - weeks.mean()) @ (x - x.mean())
    sxx = ((weeks - weeks.mean()) ** 2).sum()
    assert abs(m.slope - sxy / sxx) < 1e-14
    assert abs(m.pvalue - 2 * t.sf(abs(m.slope / m.stderr), 14)) < 1e-12

    # Ordinary OLS slope, sample SD and a two-sided t test using the 16 weeks.
    def slope_p(b, sd):
        r = b * weeks.std(ddof=1) / sd
        return 2 * t.sf(r * np.sqrt(14 / (1 - r * r)), 14)

    return {
        "n": len(x),
        "mean": np.mean(x),
        "sd": x.std(ddof=1),
        "slope": m.slope,
        "se": m.stderr,
        "p": m.pvalue,
        "kendall_tau_b": tau.statistic,
        "kendall_p": tau.pvalue,
        "printed": {
            "mean": 28.9,
            "sd": 3.1,
            "slope": 0.34,
            "p": 0.41,
            "tau": 0.09,
            "kendall_p": 0.65,
        },
        "p_given_printed_inputs": slope_p(0.34, 3.1),
        "p_bounds_with_rounding": [slope_p(0.345, 3.05), slope_p(0.335, 3.15)],
    }


def flags(observed):
    a = np.vstack([v for _, v in observed])
    m = a[:, 7:].sum(1)
    assert len(a) == 459
    out = {"none": sum(m == 0), "several": sum(m >= 2)}
    for i, (label, rate) in enumerate(
        [("adaptive", 48.7), ("analytics", 35.4), ("toolkit", 15.9)]
    ):
        compatible = [j for j in range(460) if abs(j * 100 / 459 - rate) <= 0.05]
        out[label] = {
            "flagged": int(a[:, i + 7].sum()),
            "actual_percent": a[:, i + 7].mean() * 100,
            "reported_percent": rate,
            "compatible_session_counts": compatible,
        }
    return out


def themes():
    """Check Figure 10 bar widths and quote-link semantics in aggregate."""
    f = np.array(
        PdfReader(source("teach_paper")).pages[11].images[0].image.convert("RGB"), int
    )
    assert f.shape[:2] == (476, 878)
    xi = np.flatnonzero(f.max(2)[433] < 220)
    x = [g.mean() for g in np.split(xi, np.flatnonzero(np.diff(xi) > 1) + 1)]
    scale = np.polyfit(x, np.arange(0, 121, 20), 1)
    rgb = np.array(
        [
            [31, 119, 180],
            [255, 127, 14],
            [44, 160, 44],
            [214, 39, 40],
            [148, 103, 189],
            [140, 86, 75],
            [227, 119, 194],
            [127, 127, 127],
            [188, 189, 34],
            [23, 190, 207],
        ]
    )
    bars = [
        (60, [9, 0, 1], ["Transparency", "Fairness", "Privacy"], 121),
        (165, [6, 7, 8], ["Classroom practice", "Co-design", "Assessment"], 113),
        (265, [3, 4, 5], ["Training support", "Leadership", "Maintenance"], 98),
        (370, [0, 1, 2], ["Infrastructure", "Connectivity", "Time/workload"], 91),
    ]
    codes = book("teach", "QUAL_CODES")[1:]
    excerpts = {r[0]: r for r in book("teach", "QUAL_EXCERPTS")[1:]}
    matches = []
    for y, palette, names, total in bars:
        edges = [x[0]]
        for color in palette:
            z = np.flatnonzero((abs(f[y] - rgb[color]) < 15).all(1))
            regions = np.split(z, np.flatnonzero(np.diff(z) > 1) + 1)
            edges.append(max(regions, key=len)[-1] + 0.5)
        vals = np.diff(np.polyval(scale, edges))
        assert round(sum(vals)) == total
        for name, v in zip(names, vals, strict=True):
            n = sum(row[6] for row in codes if row[5] == name)
            assert n == round(v)
            matches.append(
                {
                    "subcode": name,
                    "workbook": n,
                    "pixel_estimate": v,
                    "rounded_bar": round(v),
                }
            )
    save_csv("teacher_themes", matches)
    refs = [(r, excerpts[r[7]]) for r in codes if r[7] is not None]
    return {
        "figure10_subcodes": len(matches),
        "nonempty_references": len(refs),
        "codes": len(codes),
        "theme": sum(row[4] == quote[5] for row, quote in refs),
        "participant": sum(row[0] == quote[1] for row, quote in refs),
        "group": sum(row[1] == quote[2] for row, quote in refs),
        "subcode": sum(row[5] == quote[6] for row, quote in refs),
    }


def main():
    obs = compare()
    stats = trial_extras(obs)
    plotted, info = plots()
    np.testing.assert_array_equal(plotted, [len(a) for a, _ in obs])
    np.testing.assert_array_equal(
        plotted, [r[3] for r in book("teach", "USAGE_WEEKLY")[1:]]
    )
    for row, n in zip(stats, plotted, strict=True):
        row["figure9"] = int(n)
    res = {
        "positions": int(sum(plotted)),
        "metrics": int(sum(d.size for _, d in obs)),
        "sha256": log_digest(obs),
        "controls": controls(obs),
        "plots": info,
        "trend": trend(plotted),
        "session_flags": flags(obs),
        "theme_check": themes(),
    }
    save_csv("teacher_weeks", stats)
    save_obj("teacher_usage", res)
    print(res)


if __name__ == "__main__":
    main()
