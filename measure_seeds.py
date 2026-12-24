"""Read archived answers as text and parse code blocks. Never import or run a response."""

import ast
import csv
import json
import re
import warnings
from collections import Counter
from pathlib import Path

import duckdb

from archives import SOURCES, fetch

OUT = Path("results")
TAG = re.compile(
    r"(?ims)^[ \t]*\x60\x60\x60[ \t]*(?:py(?:thon)?(?:3)?|)[ \t]*\r?\n(.*?)^[ \t]*\x60\x60\x60"
)
HINT = re.compile(r"(?i)seed|random[ _-]?state|reproducib|deterministi")
MAYBE = re.compile(r"(?i)(?:random\b|random_state|default_rng|RandomState\b|seed\s*\()")


def answers(name):
    f = fetch(name)
    if name.endswith(".json"):
        for line in f.open(encoding="utf-8"):
            if not line.strip():
                continue
            a = json.loads(line)
            p, r = a["chat_rounds"]
            yield str(a["id"]), p["content"], r["content"]
    else:
        c = duckdb.connect(config={"threads": 1})
        fields = (
            "file_row_number, instruction, output"
            if name.startswith("package")
            else "id,input,output"
        )
        q = c.execute(
            f"SELECT {fields} FROM read_parquet(?, file_row_number=true)", [str(f)]
        )
        while rows := q.fetchmany(512):
            yield from rows
        c.close()


def fname(t):
    if isinstance(t, ast.Name):
        return t.id
    if isinstance(t, ast.Attribute):
        return fname(t.value) + "." + t.attr
    return ""


def literal(t):
    return isinstance(t, ast.Constant) and type(t.value) is int and 0 <= t.value < 2**32


def extract(answer):
    calls = []
    blocks = TAG.findall(answer) or [answer]
    parsed = False
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for b, block in enumerate(blocks):
            try:
                tree = ast.parse(block.strip())
            except (SyntaxError, ValueError, RecursionError):
                continue
            parsed = True
            for a in ast.walk(tree):
                if not isinstance(a, ast.Call):
                    continue
                f = fname(a.func)
                kw = {k.arg: k.value for k in a.keywords}
                loc = (b, a.lineno, a.col_offset)
                if f in {
                    "random.seed",
                    "np.random.seed",
                    "numpy.random.seed",
                    "np.random.default_rng",
                    "numpy.random.default_rng",
                    "np.random.RandomState",
                    "numpy.random.RandomState",
                }:
                    arg = a.args[0] if a.args else kw.get("seed", kw.get("a", None))
                    if literal(arg):
                        calls.append((loc, "rng", f, arg.value))
                if literal(kw.get("random_state", None)):
                    calls.append((loc, "random_state", f, kw["random_state"].value))
    return parsed, sorted(calls)


def main():
    OUT.mkdir(exist_ok=True)
    audit = []
    summary = []
    seen = set()
    exact = set()
    shapes = set()
    for name in SOURCES:
        counts = Counter()
        for uid, prompt, answer in answers(name):
            counts["answers"] += 1
            if HINT.search(prompt):
                continue
            counts["eligible"] += 1
            if not MAYBE.search(answer):
                continue
            key = (
                re.sub(r"\d\.parquet$", "", name),
                re.sub(r"\s+", " ", prompt).casefold(),
                re.sub(r"\s+", " ", answer).casefold(),
            )
            if key in seen:
                continue
            seen.add(key)
            parsed, calls = extract(answer)
            counts["random_text"] += 1
            counts["random_text_parsed"] += parsed
            if not calls:
                continue
            code = "\n".join(TAG.findall(answer) or [answer])
            unique = key[2] not in exact
            exact.add(key[2])
            # Treat snippets differing just in comments, whitespace or literal numbers as equivalent.
            shape = re.sub(r"\s+", "", re.sub(r"(?m)#.*$|\b\d+\b", "", code))
            unique_shape = shape not in shapes
            shapes.add(shape)
            counts["any_literal"] += 1
            for typ in ["rng", "random_state", "either"]:
                picks = [c for c in calls if c[1] == typ or typ == "either"]
                if not picks:
                    continue
                _, _kind, api, seed = picks[0]
                counts[typ] += 1
                counts[typ + "_first42"] += seed == 42
                counts[typ + "_any42"] += any(c[3] == 42 for c in picks)
                audit.append(
                    {
                        "file": name,
                        "id": uid,
                        "analysis": typ,
                        "api": api,
                        "first": seed,
                        "n": len(picks),
                        "seeds": " ".join(str(c[3]) for c in picks),
                        "unique_output": int(unique),
                        "unique_shape": int(unique_shape),
                        "mentions_42": int(bool(re.search(r"(?<!\d)42(?!\d)", prompt))),
                        "prompt_has_chosen_number": int(
                            bool(re.search(rf"(?<!\d){seed}(?!\d)", prompt))
                        ),
                    }
                )
        summary.append(dict(file=name, **counts))
        print(name, dict(counts))
        for typ in ["rng", "random_state"]:
            print(
                typ,
                Counter(
                    a["first"]
                    for a in audit
                    if a["file"] == name and a["analysis"] == typ
                ),
            )
    for label, rows in [("seeds", audit), ("seed_summary", summary)]:
        with (OUT / (label + ".csv")).open("w", encoding="utf-8", newline="") as dst:
            w = csv.DictWriter(
                dst, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
            )
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
