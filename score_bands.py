"""Sharp empirical rank-area bounds for grouped, equally weighted binary scores.

Use item count upper bounds by group. See SCORE_BANDS.md for the assumptions,
a proof of the bounds and limits on their interpretation. All rank counts are
integers in half-pair units. The only floating point arithmetic is for display.
"""

import argparse
import json
import re
from pathlib import Path


def _natural(n, field):
    if type(n) is not int or n < 0:
        raise ValueError(f"{field} must be a nonnegative integer")
    return n


def _inputs(data):
    if not isinstance(data, dict):
        raise TypeError("Supply a JSON object")
    fields = {"bands", "case_caps", "control_caps"}
    if fields - data.keys() or data.keys() - fields - {"auc"}:
        raise ValueError("Expected bands, case_caps, control_caps and optional auc")
    bands = data["bands"]
    if not isinstance(bands, list) or not bands:
        raise ValueError("Provide at least one score band")
    start = 0
    for row in bands:
        if not isinstance(row, dict) or set(row) != {
            "low",
            "high",
            "cases",
            "controls",
        }:
            raise ValueError("Each band needs low, high, cases and controls")
        for k, v in row.items():
            _natural(v, k)
        if row["low"] != start or row["high"] < start:
            raise ValueError("Use disjoint consecutive bands starting at zero")
        start = row["high"] + 1
    m = start - 1
    if not m:
        raise ValueError("At least one item is required")
    for name, field in (("cases", "case_caps"), ("controls", "control_caps")):
        count = sum(r[name] for r in bands)
        caps = data[field]
        if not count:
            raise ValueError(f"Need at least one record in {name}")
        if not isinstance(caps, list) or len(caps) != m:
            raise ValueError(f"{field} requires {m} item counts")
        if any(_natural(v, field) > count for v in caps):
            raise ValueError(f"No item can exceed the number of {name}")
    if "auc" in data:
        v = data["auc"]
        if not isinstance(v, str) or not re.fullmatch(r"(?:0?\.[0-9]+|1\.0+)", v):
            raise ValueError('Use a decimal string such as "0.900" for auc')
    return bands


def _side(bands, cap, group, other):
    """Construct one sharp endpoint with the opposite group at band floors."""
    ordered = sorted(cap, reverse=True)
    left = sum(cap)
    cuts = []
    for q, u in enumerate(ordered):
        required = sum(r[group] * max(0, r["low"] - q) for r in bands)
        cuts.append(
            {
                "omitted": q,
                "needed": required,
                "available": left,
                "slack": left - required,
            }
        )
        left -= u
    slack = [c["slack"] for c in cuts]
    if min(slack) < 0:
        return {"feasible": False, "cuts": cuts}
    lifts = [0] * len(bands)
    # Each promotion gains 'other' half-pairs and uses one slot in cuts 0,...,low.
    for i in sorted(range(len(bands)), key=lambda i: -bands[i][other]):
        r = bands[i]
        if r["low"] == r["high"] or not r[other]:
            continue
        stop = r["low"] + 1
        take = min(r[group], min(slack[:stop]))
        for q in range(stop):
            slack[q] -= take
        lifts[i] = take
    return {
        "feasible": True,
        "cuts": cuts,
        "lifts": lifts,
        "gain": sum(n * r[other] for n, r in zip(lifts, bands)),
    }


def _display(low, high, den, auc):
    # Decimal rounding cell intersects the integral half-pair grid?
    places = len(auc.split(".")[1])
    scale = 10**places
    units = int(auc.replace(".", ""))
    lower = -((-(2 * units - 1) * den) // (2 * scale))
    upper = ((2 * units + 1) * den) // (2 * scale)
    if upper < low or lower > high:
        return "outside"
    if lower > upper:
        return "off_grid"
    return "overlap"


def check(data):
    """Return feasibility and, when possible, a sharp AUC envelope."""
    bands = _inputs(data)
    cases = _side(bands, data["case_caps"], "cases", "controls")
    controls = _side(bands, data["control_caps"], "controls", "cases")
    report = {"cases": cases, "controls": controls}
    if not (cases["feasible"] and controls["feasible"]):
        report["status"] = "infeasible"
        return report
    before = base = 0
    for r in bands:
        base += r["cases"] * (2 * before + r["controls"])
        before += r["controls"]
    denominator = 2 * before * sum(r["cases"] for r in bands)
    low = base - controls["gain"]
    high = base + cases["gain"]
    report.update(
        status="feasible",
        low=low,
        high=high,
        denominator=denominator,
        floor_pairs=base,
        lower_auc=low / denominator,
        upper_auc=high / denominator,
    )
    if "auc" in data:
        report["display"] = _display(low, high, denominator, data["auc"])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON file, e.g. score_example.json")
    try:
        answer = check(
            json.loads(parser.parse_args().input.read_text(encoding="utf-8"))
        )
    except (TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(answer, indent=2))
