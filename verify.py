"""Compare fixed numerical recipes to the exact files released with the papers.

Run with uv run --locked verify.py. Use --offline after the public files are cached.
"""

import argparse

import numpy as np

import replay_advertising as ads
import replay_buying as buy
import replay_buying_original as original
import replay_teacher as teacher
from audit_routing import raw_replay
from audit_surveys import ads_check, buying_check
from audit_usage import compare as compare_usage
from replay_advertising import digest
from replay_usage import log_digest
from sources import book, fetch, source


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    for k in (
        "ads_paper",
        "ads_raw",
        "ads_clean",
        "buy_paper",
        "buy_old",
        "buy_new",
        "teach",
    ):
        if not args.offline:
            fetch(k)
        source(k)
    a_stats = ads_check()[0]["paper"]
    print(
        "ads_clean    4,504 profile fields and 2,815 constant eligibility fields verified"
    )
    print(f"All 49 columns    {digest(ads.cleaned())}")
    if a_stats["2 frequency"] != [40, 40]:
        raise ValueError("Profile table changed")
    full = raw_replay()
    print(
        f"Raw item grid    {full['raw_ratings']:,} ratings and {full['raw_blank']:,} blanks verified"
    )
    print(
        f"Exclusions    {full['selected_rows']} rows, {full['quality_nonmissing']:,} ratings, {full['quality_blank']} blanks"
    )
    print(full["raw_digest"])
    b_stats = buying_check()[0]["paper"]["buy_v2"]
    print(
        f"Both buying files    all 4,123 common profile cells verified\n{digest(original.profiles())}"
    )
    print(
        f"All 34 V1 columns    {original.EXPECTED_ALL}\nAll 38 V2 columns    {original.EXPECTED_REVISED}"
    )
    for mod, k, sheet, sl in [
        (ads, "ads_clean", 0, slice(5, 41)),
        (original, "buy_old", 0, slice(7, None)),
        (buy, "buy_new", 0, slice(7, None)),
        (teacher, "teach", 3, slice(1, None)),
    ]:
        simulated = mod.reproduce()
        data = np.asarray([t[sl] for t in book(k, sheet)[1:]], float)
        if not np.array_equal(simulated, data) or digest(data) != mod.EXPECTED:
            raise ValueError(f"Comparison failed for {k}")
        print(
            f"{k}    {simulated.shape[0]} x {simulated.shape[1]}    {data.size:,} cells verified\n{digest(simulated)}"
        )
    expected = [("ads", a_stats, 9, 36), ("buy", b_stats, 8, 28)]
    for k, t, a, h in expected:
        if t["3 standardized alpha"] != [a, a] or t["4 HTMT"] != [h, h]:
            raise ValueError(f"Article check failed for {k}")
        print(f"{k}    {a}/{a} standardized alphas    {h}/{h} HTMT ratios")
    demo = book("teach", "PARTICIPANTS")[1:]
    _, levels, place, institution = teacher.demographics(11)
    if not all(
        q[5] == levels[j] and q[6] == place[j] and int(q[7][-2:]) == institution[j]
        for j, q in enumerate(demo)
    ):
        raise ValueError("Teacher strata or institution labels changed")
    print("Teacher administrative columns    360 cells verified")
    logs = compare_usage()
    print(
        f"Teacher logs    {sum(len(x) for x, _ in logs)} positions and {sum(y.size for _, y in logs):,} session fields verified\n{log_digest(logs)}"
    )


if __name__ == "__main__":
    main()
