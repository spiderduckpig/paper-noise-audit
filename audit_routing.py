"""Profile reconstruction, survey paths and a second reading of the raw workbook."""

import random
import re
from datetime import date, timedelta
from zipfile import ZipFile

import numpy as np
from defusedxml.ElementTree import fromstring
from scipy.signal import fftconvolve

import replay_advertising as ads
import replay_screening as screening
from output import save_csv, save_obj
from sources import book, doc_text, source


def read_xml():
    """Independently parse all numeric cells of the raw sheet, including blanks."""
    with ZipFile(source("ads_raw")) as z:
        tree = fromstring(z.read("xl/worksheets/sheet1.xml"))
    tag = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    rows = [[None] * 50 for _ in range(1003)]
    for cell in tree.iter(tag + "c"):
        col, row = re.fullmatch(r"([A-Z]+)(\d+)", cell.attrib["r"]).groups()
        r = int(row) - 2
        x = cell.findtext(tag + "v")
        if r < 0 or x is None:
            continue
        c = 0
        for letter in col:
            c = 26 * c + ord(letter) - 64
        rows[r][c - 1] = int(x)
    return [tuple(r) for r in rows]


def routing():
    sheet = book("ads_raw")
    rows = sheet[1:]
    assert rows == read_xml()
    assert list(sheet[0][:6]) == ["CONSENT AGREEMENT"] + [
        "SQ" + str(k) for k in range(1, 6)
    ]
    assert (
        sheet[0][43] == "AGE_GROUP"
        and sheet[0][48] == "FMCG CATEGORY"
        and sheet[0][49] == "SOCIAL MEDIA TIME"
    )
    # Confirm the location of the stop instructions and later questions.
    q = doc_text("ads_items")
    before, rest = q.split("SCREENING QUESTIONS", 1)
    instructions, parts = rest.split("PART I.", 1)
    profile = parts.split("PART III.", 1)[1]
    assert "survey ends here" in before
    assert len(re.findall(r"No\s*\(The survey ends here", instructions)) == 5
    assert (
        "FMCG product category" in profile
        and "Education" in profile
        and "Gender" in profile
    )
    assert "recall" in instructions and "recalled" in profile
    assert "AGE_GROUP" in doc_text("ads_codes")
    groups = []
    for j in range(6):
        v = [r for r in rows if r[j] == 0]
        assert all(all(z == 1 for z in r[:j]) for r in v)
        groups.append(
            {
                "exit": sheet[0][j],
                "rows": len(v),
                "later_screeners_or_items_filled": sum(
                    any(z is not None for z in r[j + 1 : 42]) for r in v
                ),
                "profile_fields_complete": sum(
                    all(z is not None for z in r[42:]) for r in v
                ),
                "filled_profile_cells": sum(z is not None for r in v for z in r[42:]),
                "age_code_zero": sum(r[43] == 0 for r in v),
                "product_category_given": sum(r[48] in range(1, 7) for r in v),
                "at_least_one_hour_social_media": sum(r[49] in range(2, 6) for r in v),
            }
        )
    save_csv("ads_routing", groups)
    rejected = [r for r in rows if r[0] == 1 and 0 in r[1:6]]
    assert len(rejected) == sum(g["rows"] for g in groups[1:]) == 329
    return {
        "exits_in_instrument": 5,
        "failed_screen": len(rejected),
        "all_profiles": sum(g["profile_fields_complete"] for g in groups[1:]),
        "post_exit_cells": sum(g["filled_profile_cells"] for g in groups[1:]),
        "response_cells_after_screen_before_profile": sum(
            z is not None for r in rejected for z in r[r[:6].index(0) + 1 : 42]
        ),
        "sq1_zero_age": groups[1]["age_code_zero"],
        "sq2_usage_code_2_5": groups[2]["at_least_one_hour_social_media"],
        "sq5_product_category": groups[5]["product_category_given"],
    }


def peak(stream, col):
    n = len(col)
    s = np.r_[0, stream.cumsum()]
    squares = np.r_[0, (stream**2).cumsum()]
    ss = squares[n:] - squares[:-n] - (s[n:] - s[:-n]) ** 2 / n
    y = col - col.mean()
    cor = fftconvolve(stream, y[::-1], mode="valid") / np.sqrt(ss * (y @ y))
    k = int(np.abs(cor).argmax())
    return k, float(cor[k])


def percent_cuts(x, y):
    """All compatible integer percentages, excluding the endpoint 0 and 100."""
    cuts = []
    for level in range(1, int(y.max())):
        lo = int(np.floor(100 * x[y <= level].max())) + 1
        hi = int(np.floor(100 * x[y > level].min()))
        cuts.append((lo, hi))
    return np.array(cuts)


def raw_replay():
    """Compare the independent XML reader, raw measurements, retained file and date seed."""
    rows = read_xml()
    if rows != book("ads_raw")[1:]:
        raise ValueError("The two readers disagree")
    if not all(x is None or x in (1, 2, 3, 4, 5) for r in rows for x in r[6:42]):
        raise ValueError("The zero sentinel would be ambiguous")
    raw = np.array([[x if x is not None else 0 for x in r[6:42]] for r in rows])
    qualify = np.array([r[:6] == (1,) * 6 for r in rows])
    reference = screening.reproduce()
    assert np.array_equal(reference, raw)
    assert np.array_equal(qualify, screening.qualified_mask())
    assert ads.digest(raw) == screening.EXPECTED
    qual = [r[1:] for r, ok in zip(rows, qualify, strict=True) if ok]
    clean = book("ads_clean")[1:]
    keys = set(clean)
    removed = np.array([i for i, r in enumerate(qual) if r not in keys])
    assert [r for r in qual if r in keys] == clean
    sel, kinds, generated = screening.generate_exclusions()
    observed = raw[qualify][removed]
    assert np.array_equal(sel, removed)
    assert np.array_equal(generated, observed)
    assert ads.digest(observed) == screening.EXPECTED_REMOVED
    assert ads.digest(raw[qualify]) == screening.EXPECTED_QUALIFIED
    # The status labels here only compare the observed grid to the documented stop paths.
    route = np.array(
        [next((j for j, v in enumerate(r[:6]) if v == 0), 6) for r in rows]
    )
    before = np.repeat([6, 1, 2, 3, 4, 5, 0], [617, 20, 36, 110, 90, 80, 50])
    proposed = before[screening.source_order()]
    disagree = route != proposed
    assert np.all(route[disagree] == 0)
    # Workbook properties are editable metadata, not a timestamp of actual collection.
    times = {}
    for name in ["ads_raw", "ads_clean"]:
        with ZipFile(source(name)) as f:
            prop = fromstring(f.read("docProps/core.xml"))
            times[name] = {
                v: prop.findtext("{http://purl.org/dc/terms/}" + v)
                for v in ["created", "modified"]
            }
    start = date(2024, 1, 1)
    days = [start + timedelta(days=i) for i in range((date(2027, 1, 1) - start).days)]
    seeds = [int(t.strftime("%Y%m%d")) for t in days]
    overlap = {}
    wrong = []
    wrong_placement = []
    for s in seeds:
        # Compare the locations separately from the assigned answers.
        choice = set(random.Random(s).sample(range(len(qual)), len(removed)))
        overlap[s] = len(choice.intersection(removed))
        if s != screening.DATE:
            alt = screening.generate_exclusions(s)[2]
            wrong.append(np.mean(alt == observed))
    for seed in range(1000):
        if seed == 99:
            continue
        wrong_placement.append(int(np.sum(qualify == screening.qualified_mask(seed))))
    group = []
    for label in ["constant", "partial", "pattern", "extreme"]:
        y = observed[np.array(kinds) == label]
        group.append(
            {
                "rule": label,
                "rows": len(y),
                "nonmissing": int(np.count_nonzero(y)),
                "blank": int(np.sum(y == 0)),
                "matched_positions": y.size,
            }
        )
    save_csv("ads_exclusions", group)
    return {
        "raw_measures": raw.size,
        "raw_ratings": np.count_nonzero(raw),
        "raw_blank": np.sum(raw == 0),
        "raw_digest": ads.digest(raw),
        "qualified_digest": ads.digest(raw[qualify]),
        "qualification_matches": np.sum(qualify == screening.qualified_mask()),
        "best_other_shuffle_matches": max(wrong_placement),
        "screen_category_approx_matches": np.sum(~disagree),
        "screen_category_exceptions": np.bincount(proposed[disagree], minlength=7),
        "selected_rows": len(removed),
        "quality_grid": observed.size,
        "quality_digest": ads.digest(observed),
        "quality_nonmissing": np.count_nonzero(observed),
        "quality_blank": np.sum(observed == 0),
        "properties": times,
        "date_seeds": len(seeds),
        "date_overlap": {str(s): overlap[s] for s in (20260318, 20260319, 20260320)},
        "other_date_max": max(v for k, v in overlap.items() if k != screening.DATE),
        "other_date_max_grid_fraction_on_fixed_positions": max(wrong),
    }


def exact_profile_copies():
    """Compare the number of whole-profile duplicates with independent column shuffles."""
    rows = book("ads_raw")[1:]
    qual = screening.qualified_mask()
    excluded = screening.exclusions()[0]
    fields = np.array([r[42:50] for r, ok in zip(rows, qual, strict=True) if ok], int)
    retained = set(map(tuple, np.delete(fields, excluded, axis=0)))
    screens = np.array(
        [r[42:50] for r, ok in zip(rows, qual, strict=True) if not ok and r[0] == 1],
        int,
    )

    def count(y):
        return sum(tuple(t) in retained for t in y)

    result = {}
    for label, d in [("quality", fields[excluded]), ("screen", screens)]:
        rng = np.random.default_rng(513)
        ref = [count(rng.permuted(d, axis=0)) for _ in range(100)]
        result[label] = {
            "rows": len(d),
            "overlaps": count(d),
            "shuffles": len(ref),
            "mean": np.mean(ref),
        }
    return result


def profiles():
    data = book("ads_clean")
    n = ads.N
    m = 300
    names = data[0][41:]
    given = np.array(data[1:])[:, 41:]
    stream = np.random.RandomState(42).random_sample(40000)
    assert np.array_equal(given, ads.profiles())
    alt = np.random.RandomState(42)
    alt.standard_normal(46 * n)
    assert np.array_equal(alt.random_sample(n * 8), stream[32796 : 32796 + 8 * n])
    rec = []
    for j, (name, y) in enumerate(zip(names, given.T, strict=True)):
        k, corr = peak(stream, y)
        assert k == 32796 + j * n
        u = stream[k : k + n]
        # Cutoffs based on only the first 300 rows. Tie rule picked retrospectively.
        short = percent_cuts(u[:m], y[:m])
        full = percent_cuts(u, y)
        assert np.array_equal(full[:, 0], full[:, 1])
        cuts = short[:, 0]
        assert np.array_equal(full[:, 0], ads.PERCENT[j])
        pred = np.digitize(u * 100, cuts) + 1
        rec.append(
            {
                "field": name,
                "uniform_offset": k,
                "r": corr,
                "cut_percent": " ".join(map(str, full[:, 0])),
                "unique_cuts_first_300": int(np.sum(short[:, 0] == short[:, 1])),
                "total_cuts": len(full),
                "fit_correct": int(np.sum(pred[:m] == y[:m])),
                "remaining_correct": int(np.sum(pred[m:] == y[m:])),
                "remaining_n": n - m,
            }
        )
    save_csv("ads_profiles", rec)
    # Compare both ordinary ways of expressing the same skip.
    rates = []
    for seed in range(256):
        if seed == 42:
            continue
        u = (
            np.random.RandomState(seed)
            .random_sample(32796 + 8 * n)[32796:]
            .reshape(8, n)
        )
        p = np.column_stack(
            [np.digitize(100 * x, b) + 1 for x, b in zip(u, ads.PERCENT, strict=True)]
        )
        rates.append([np.mean(ads.profiles(seed) == given), np.mean(p == given)])

    def shifted(k):
        u = stream[k : k + 8 * n].reshape(8, n)
        return np.mean(
            np.column_stack(
                [
                    np.digitize(100 * x, b) + 1
                    for x, b in zip(u, ads.PERCENT, strict=True)
                ]
            )
            == given
        )

    return {
        "all_cells": given.size,
        "percent_thresholds": sum(r["total_cuts"] for r in rec),
        "unique_first_300": sum(r["unique_cuts_first_300"] for r in rec),
        "test_correct": sum(r["remaining_correct"] for r in rec),
        "test_n": sum(r["remaining_n"] for r in rec),
        "wrong_seed_best_same_normal_skip": max(v[0] for v in rates),
        "wrong_seed_best_same_uniform_skip": max(v[1] for v in rates),
        "one_uniform_late": shifted(32797),
        "no_skip": shifted(0),
        "uniform_start": 32796,
        "normal_skip": 46 * n,
    }


if __name__ == "__main__":
    stats = {
        "profiles": profiles(),
        "routing": routing(),
        "raw": raw_replay(),
        "profile_copies": exact_profile_copies(),
    }
    print(stats)
    save_obj("advertising", stats)
