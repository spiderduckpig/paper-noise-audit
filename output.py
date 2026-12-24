"""Write only aggregate checks and fitted constants."""

import csv
import json

import numpy as np

from sources import RESULTS


def convert(d):
    if isinstance(d, np.ndarray):
        return d.tolist()
    if isinstance(d, np.generic):
        return d.item()
    raise TypeError(str(type(d)))


def save_obj(name, v):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / (name + ".json")).write_text(
        json.dumps(v, default=convert, indent=2, allow_nan=False, ensure_ascii=False)
        + "\n",
        "utf-8",
    )


def save_csv(name, rows):
    RESULTS.mkdir(exist_ok=True)
    rows = list(rows)
    with (RESULTS / (name + ".csv")).open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)


def read_obj(name):
    return json.loads((RESULTS / (name + ".json")).read_text("utf-8"))
