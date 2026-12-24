"""Check provenance, the complete advertising replay, two versions and article tables."""

import itertools
import math
import re
import statistics
from collections import Counter
from zipfile import ZipFile

import numpy as np
from defusedxml.ElementTree import fromstring, parse

import replay_advertising
import replay_buying
import replay_buying_original
from output import save_csv, save_obj
from replay_advertising import EXPECTED, digest, reproduce
from sources import book, doc_text, source


def article_tables(name):
    root = parse(source(name))
    tables = []
    for wrap in root.findall(".//table-wrap"):
        tables.append(
            [
                ["".join(el.itertext()).strip() for el in row]
                for row in wrap.findall(".//tr")
            ]
        )
    assert len(tables) == 5 and "alpha" in tables[3][0][2]
    return tables


def xml_check(name, firstcol, ncols, rows):
    """Independent integer reader for contiguous numeric fields on the first worksheet."""

    def col(i):
        s = ""
        while i:
            i, v = divmod(i - 1, 26)
            s = chr(65 + v) + s
        return s

    with ZipFile(source(name)) as f:
        root = fromstring(f.read("xl/worksheets/sheet1.xml"))
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    values = {c.attrib["r"]: c.findtext(ns + "v") for c in root.iter(ns + "c")}
    return np.array(
        [
            [int(values[col(firstcol + k) + str(i + 2)]) for k in range(ncols)]
            for i in rows
        ],
        dtype=int,
    )


def compare_statistics(label, names, y, paper, demographics):
    records = []

    def record(stat, field, reported, actual, places=3):
        printed = float(reported)
        records.append(
            {
                "workbook": label,
                "table": stat,
                "fields": field,
                "reported": printed,
                "computed": round(float(actual), 9),
                "matched": int(abs(printed - actual) < 0.5 * 10 ** (-places)),
            }
        )

    groups = {}
    for i, name in enumerate(names):
        groups.setdefault(re.sub("[0-9]+$", "", name), []).append(i)
    arr = np.corrcoef(y.T)
    # Recompute every Pearson coefficient by a separate implementation.
    cols = [list(map(int, v)) for v in y.T]
    verify = np.array([[statistics.correlation(i, j) for j in cols] for i in cols])
    assert np.allclose(arr, verify, atol=1e-12, rtol=0)

    def within(name):
        return statistics.mean(
            abs(float(verify[i, j])) for i, j in itertools.combinations(groups[name], 2)
        )

    # Table 2. In these workbooks the category code is one-based and in print order.
    seq = -1
    for row in paper[2][1:]:
        if len(row) == 4 and row[0]:
            seq += 1
            idx = 1
        lab = row[-3]
        n = (demographics[:, seq] == idx).sum()
        record("2 frequency", str(seq + 1) + " " + lab, row[-2], n, 0)
        idx += 1
    assert seq + 1 == demographics.shape[1]
    # Table 3. Check both common ways to define alpha.
    for row in paper[3][1:]:
        name = row[0]
        if name not in groups:
            continue
        v = groups[name]
        k = len(v)
        mean_r = statistics.mean(
            float(verify[i, j]) for i, j in itertools.combinations(v, 2)
        )
        std = k * mean_r / (1 + (k - 1) * mean_r)
        raw = k / (k - 1) * (1 - y[:, v].var(axis=0).sum() / y[:, v].sum(1).var())
        record("3 standardized alpha", name, row[2], std)
        record("3 raw alpha", name, row[2], raw)
    # Table 4. Mean absolute cross-scale correlations over the geometric
    # mean of each scale's mean absolute off-diagonal within-scale correlation.
    for row in paper[4][1:]:
        for name, reported in zip(paper[4][0][1:], row[1:]):
            a = row[0]
            if not reported or name not in groups or a not in groups:
                continue
            cross = statistics.mean(
                float(abs(verify[i, j])) for i in groups[name] for j in groups[a]
            )
            h = cross / math.sqrt(within(a) * within(name))
            record("4 HTMT", a + " / " + name, reported, h)
    return records


def match_summary(records):
    output = {}
    for metric in dict.fromkeys(row["table"] for row in records):
        selected = [q["matched"] for q in records if q["table"] == metric]
        output[metric] = [sum(selected), len(selected)]
    return output


def ads_check():
    # Generate without consulting the workbooks.
    simulated = reproduce()
    full = replay_advertising.cleaned()
    assert digest(simulated) == EXPECTED
    assert digest(full) == replay_advertising.EXPECTED_ALL
    clean, raw = book("ads_clean"), book("ads_raw")
    assert raw[0][1:] == clean[0]
    clean_array = np.array(clean[1:], int)
    assert np.array_equal(full, clean_array)
    items = clean_array[:, 5:41]
    assert len(set(clean[1:])) == 563
    keys = set(clean[1:])
    # Restrict matching to rows with consent and all screening conditions passed.
    accepted = [i for i, r in enumerate(raw[1:]) if r[:6] == (1,) * 6 and r[1:] in keys]
    assert [raw[i + 1][1:] for i in accepted] == clean[1:]
    assert np.array_equal(full, xml_check("ads_clean", 1, 49, range(563)))
    assert np.array_equal(full, xml_check("ads_raw", 2, 49, accepted))
    assert np.array_equal(items, simulated)
    assert len(set(map(tuple, items))) == 563
    qual = sum(r[:6] == (1,) * 6 for r in raw[1:])
    no_consent = sum(r[0] == 0 for r in raw[1:])
    hist = np.array([np.bincount(t, minlength=6)[1:] for t in items.T])
    assert np.all(hist[:24] == [85, 112, 169, 112, 85])
    records = compare_statistics(
        "advertising",
        clean[0][5:41],
        simulated,
        article_tables("ads_paper"),
        full[:, 41:],
    )
    res = {
        "raw": len(raw) - 1,
        "no_consent": no_consent,
        "screen_out": len(raw) - 1 - qual - no_consent,
        "qualified": qual,
        "quality_removed": qual - len(accepted),
        "retained": len(accepted),
        "matched_ordered_rows": len(accepted),
        "unique_item_vectors": len(set(map(tuple, items))),
        "category_counts_first_24": hist[0],
        "first_stage": int(np.sum(simulated[:, :24] == items[:, :24])),
        "second_stage": int(np.sum(simulated[:, 24:] == items[:, 24:])),
        "grid_size": items.size,
        "profile_cells": full[:, 41:].size,
        "profile_sha256": digest(full[:, 41:]),
        "varying_cells": full[:, 5:].size,
        "varying_sha256": digest(full[:, 5:]),
        "constant_screeners": full[:, :5].size,
        "full_sha256": digest(full),
        "grid_sha256": digest(items),
        "paper": match_summary(records),
    }
    return res, records


def buying_check():
    conditional = replay_buying.reproduce()
    first = replay_buying_original.complete()
    profiles = replay_buying_original.profiles()
    second = np.column_stack([profiles, conditional])
    assert digest(first) == replay_buying_original.EXPECTED_ALL
    assert digest(second) == replay_buying_original.EXPECTED_REVISED
    assert digest(conditional) == replay_buying.EXPECTED
    old, new = book("buy_old"), book("buy_new")
    u, v = np.array(old[1:], int), np.array(new[1:], int)
    assert u.shape == (589, 34) and v.shape == (589, 38)
    assert np.array_equal(u, xml_check("buy_old", 1, 34, range(589)))
    assert np.array_equal(v, xml_check("buy_new", 1, 38, range(589)))
    assert np.array_equal(v[:, 7:], conditional)
    assert np.array_equal(u, first) and np.array_equal(v, second)
    aligned = v[:, [new[0].index(x) for x in old[0]]]
    assert np.array_equal(u[:, :7], aligned[:, :7])
    a, b = u[:, 7:], aligned[:, 7:]
    rows = []
    for j, k in enumerate(old[0][7:]):
        hist1 = np.bincount(a[:, j], minlength=6)[1:]
        hist2 = np.bincount(b[:, j], minlength=6)[1:]
        rows.append(
            {
                "question": k,
                "changed": int(np.sum(a[:, j] != b[:, j])),
                "same_hist": int(np.array_equal(hist1, hist2)),
                "old_counts": " ".join(map(str, hist1)),
                "new_counts": " ".join(map(str, hist2)),
                "old_mean": round(a[:, j].mean(), 6),
                "new_mean": round(b[:, j].mean(), 6),
                "old_SD": round(a[:, j].std(ddof=1), 6),
                "new_SD": round(b[:, j].std(ddof=1), 6),
            }
        )
    save_csv("buy_versions", rows)
    x = np.corrcoef(np.c_[a, b].T)
    records = []
    paper = article_tables("buy_paper")
    part = {}
    for label, y, names in [
        ("buy_v1", first, old[0]),
        ("buy_v2", second, new[0]),
    ]:
        r = compare_statistics(label, names[7:], y[:, 7:], paper, y[:, :7])
        part[label] = match_summary(r)
        records += r
    res = {
        "grid_sha256": digest(v[:, 7:]),
        "v1_items_sha256": digest(first[:, 7:]),
        "v1_items": first[:, 7:].size,
        "profiles_sha256": digest(profiles),
        "v1_full_sha256": digest(first),
        "v2_full_sha256": digest(second),
        "v1_full": first.size,
        "v2_full": second.size,
        "grid_size": conditional.size,
        "same_profiles": int(np.sum(np.all(u[:, :7] == v[:, :7], 1))),
        "distinct_profiles": len(set(map(tuple, u[:, :7]))),
        "same_background_cells": int(np.sum(u[:, :7] == v[:, :7])),
        "added_fields": [i for i in new[0] if i not in old[0]],
        "shared_answer_cells": a.size,
        "changed_cells": int(np.sum(a != b)),
        "changed_positions": int(np.sum(np.any(a != b, 1))),
        "unchanged_question_histograms": sum(r["same_hist"] for r in rows),
        "shared_response_vectors": len(set(map(tuple, a)) & set(map(tuple, b))),
        "max_abs_cross_version_corr": float(np.abs(x[:27, 27:]).max()),
        "max_abs_item_mean_change": float(np.abs(a.mean(0) - b.mean(0)).max()),
        "SD_change_under_002": int(
            np.sum(np.abs(a.std(0, ddof=1) - b.std(0, ddof=1)) < 0.02)
        ),
        "SD_change_at_least_002": [
            old[0][7 + i]
            for i in np.flatnonzero(np.abs(a.std(0, ddof=1) - b.std(0, ddof=1)) >= 0.02)
        ],
        "paper": part,
    }
    return res, records


def disclosure_search():
    terms = r"\b(?:syntheti\w*|simulat\w*|imput\w*|reconstruct\w*|fabricat\w*|artificial\w*|nois[ey]\w*|jitter\w*|generated data|dummy data|mock data|masked data|perturb\w*)\b"
    records = []
    for case in ["ads", "buy"]:
        for k in ["paper", "readme", "codes", "items", "consent"]:
            label = case + "_" + k
            if k == "paper":
                root = parse(source(label))
                # Exclude XML accessibility labels such as "dummy alt text".
                txt = " ".join("".join(p.itertext()) for p in root.findall(".//p"))
            else:
                txt = doc_text(label)
            found = Counter(re.findall(terms, txt.lower()))
            records.append(
                {
                    "document": label,
                    "terms_seen": " ".join(sorted(found)),
                    "instances": sum(found.values()),
                }
            )
    return records


if __name__ == "__main__":
    ads, r1 = ads_check()
    buy, r2 = buying_check()
    for k, v in [("advertising", ads["paper"]), ("buying", buy["paper"])]:
        print(k, v)
    print("Forward and independently read grid", ads["grid_sha256"])
    print({k: v for k, v in buy.items() if k != "paper"})
    save_obj("surveys", {"ads": ads, "buy": buy})
    save_csv("article_tables", r1 + r2)
    save_csv("disclosures", disclosure_search())
