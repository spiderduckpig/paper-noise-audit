"""Retrieve the exact public source files for the selected cases. No raw data are packaged."""

import argparse
import hashlib
import io
import json
import time
from pathlib import Path
from zipfile import ZipFile

import requests
from defusedxml.ElementTree import fromstring
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
CATALOG = json.loads((ROOT / "sources.json").read_text("utf-8"))
RESULTS = ROOT / "results"
CACHE = ROOT / "cache"


def check(data, ref):
    return (
        len(data) == ref["size"] and hashlib.sha256(data).hexdigest() == ref["sha256"]
    )


def source(name):
    ref = CATALOG[name]
    f = CACHE / ref["path"]
    if not f.is_file():
        raise FileNotFoundError(
            f"{name} needs a download. Run uv run sources.py {name}"
        )
    if not check(f.read_bytes(), ref):
        raise ValueError(
            f"Different contents for {name}. Check {ref['source']} and the manifest."
        )
    return f


def fetch(name, refresh=False):
    ref = CATALOG[name]
    path = CACHE / ref["path"]
    if path.exists() and not refresh:
        return source(name)
    url = ref["url"]
    for attempt in range(3):
        try:
            time.sleep(0.6 + attempt * 2)
            with requests.get(
                url,
                timeout=(12, 45),
                stream=True,
                headers={
                    "User-Agent": "SurveyMethodsAudit/0.1 (public source verification)"
                },
            ) as r:
                r.raise_for_status()
                buffer = io.BytesIO()
                for b in r.iter_content(16384):
                    buffer.write(b)
                    if buffer.tell() > 10_000_000:
                        raise ValueError("Unexpected response size")
            data = buffer.getvalue()
            if "member" in ref:
                with ZipFile(io.BytesIO(data)) as z:
                    if z.getinfo(ref["member"]).file_size != ref["size"]:
                        raise ValueError("Archive member size changed")
                    data = z.read(ref["member"])
            if not check(data, ref):
                raise ValueError(
                    f"Content or version changed for {name}. See {ref['source']}. No file written."
                )
            path.parent.mkdir(exist_ok=True, parents=True)
            if not path.exists():
                path.write_bytes(data)
            return source(name)
        except requests.RequestException as ex:
            if attempt == 2 or getattr(ex.response, "status_code", None) in (
                401,
                403,
                404,
                429,
            ):
                raise
    raise RuntimeError(name)


def book(name, sheet=0):
    wb = load_workbook(source(name), read_only=True, data_only=True, keep_links=False)
    try:
        ws = wb.worksheets[sheet] if isinstance(sheet, int) else wb[sheet]
        return list(ws.values)
    finally:
        wb.close()


def doc_text(name):
    with ZipFile(source(name)) as z:
        root = fromstring(z.read("word/document.xml"))
        return "\n".join(
            "".join(t.text or "" for t in p.iter() if t.tag.endswith("}t"))
            for p in root.iter()
            if p.tag.endswith("}p")
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "files",
        nargs="*",
        help="Optional source names or case prefixes from sources.json",
    )
    p.add_argument(
        "--verify-online",
        action="store_true",
        help="Compare current online contents with the manifest without overwriting existing sources",
    )
    p.add_argument("--offline", action="store_true")
    options = p.parse_args()
    todo = [
        name
        for name in CATALOG
        if not options.files
        or any(name == s or name.startswith(s + "_") for s in options.files)
    ]
    if not todo:
        p.error("No matching case or source names")
    failed = 0
    for name in todo:
        try:
            source(name) if options.offline else fetch(name, options.verify_online)
            print("Verified", name, flush=True)
        except (ValueError, FileNotFoundError, requests.RequestException) as exc:
            failed += 1
            print("Unavailable", name, str(exc)[:210], flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
