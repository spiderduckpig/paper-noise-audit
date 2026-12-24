"""Summarize seed calls and compare selected records with two public RNG lists."""

import argparse
import csv
import hashlib
import re
from collections import Counter

import requests

from output import save_csv, save_obj
from sources import CACHE, RESULTS

LISTS = [
    (
        "Blacklight",
        "bllist",
        "https://blacklight.science/posts/papers-report-rng-data/data/seeded_in_paper.csv",
    ),
    (
        "Metascience Observatory",
        "ms.csv",
        "https://metascienceobservatory.org/scaling-forensic-metascience/findings/projects/europepmc-rng/csv",
    ),
]
TERMS = {
    "firms": [
        "7658kzpxsk",
        "green marketing practices, dynamic capabilities, brand equity, and competitive advantage",
    ],
    "advertising": [
        "10.1016/j.dib.2026.113060",
        "m3n2zwc7tz",
        "consumer responses to social media-endorsed fmcg",
        "PMC13382170",
    ],
    "buying": [
        "10.1016/j.dib.2026.113080",
        "9kb3djy4r5",
        "psychological determinants of impulsive buying in vietnamese",
        "PMC13393708",
    ],
    "teachers": [
        "10.5815/ijmecs.2026.02.11",
        "8mpsnnndnd",
        "MIPSTA",
        "adaptive pedagogical model for developing digital competence in rural teachers",
    ],
    "students": ["xk3k5tw3js", "3dn2zgyd23"],
    "CKD": [
        "10.47709/brilliance.v6i2.8210",
        "chronic kidney disease prediction via ensemble learning on imbalanced",
    ],
}


def normalize(s):
    return re.sub("[^a-z0-9]+", "", s.lower())


def prior(online=False):
    output = []
    for name, key, url in LISTS:
        f = CACHE / key
        if online or not f.exists():
            resp = requests.get(url, timeout=(20, 50))
            resp.raise_for_status()
            if b"title" not in resp.content[:350].lower() or len(resp.content) < 10000:
                raise ValueError("Unexpected list format")
            if f.exists() and f.read_bytes() != resp.content:
                f = CACHE / (key + ".new")
            f.write_bytes(resp.content)
        rows = list(csv.DictReader(f.open(encoding="utf-8-sig")))
        text = [normalize(str(r)) for r in rows]
        output.append(
            {
                "name": name,
                "download": url,
                "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                "rows": len(rows),
                "matched_rows": {
                    k: sum(any(normalize(p) in line for p in pats) for line in text)
                    for k, pats in TERMS.items()
                },
            }
        )
    save_obj("list_check", output)
    return output


def distributions():
    with (RESULTS / "seeds.csv").open(encoding="utf-8") as f:
        answers = list(csv.DictReader(f))
    out = []
    for src, label in [
        ("instruction", "OpenCodeInstruct"),
        ("exercise", "CodeExercise"),
        ("package", "Package instruct"),
    ]:
        for api in ["rng", "random_state"]:
            m = [
                r for r in answers if r["file"].startswith(src) and r["analysis"] == api
            ]
            for how in ["included", "unique shape", "no 42 in prompt"]:
                a = m
                if how == "unique shape":
                    a = [r for r in m if r["unique_shape"] == "1"]
                if how == "no 42 in prompt":
                    a = [r for r in m if r["mentions_42"] == "0"]
                c = Counter(int(r["first"]) for r in a)
                out.append(
                    {
                        "corpus": label,
                        "api": api,
                        "filter": how,
                        "n": len(a),
                        "seed_0": c[0],
                        "seed_42": c[42],
                        "seed_1": c[1],
                        "seed_7": c[7],
                        "seed_11": c[11],
                        "seed_16": c[16],
                        "seed_123": c[123],
                        "other": len(a) - sum(c[k] for k in [0, 42, 1, 7, 11, 16, 123]),
                    }
                )
    save_csv("seed_rates", out)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    print(prior(args.refresh))
    distributions()
