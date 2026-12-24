"""Fetch fixed public instruction datasets into the local cache, never execute their content."""

import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

CACHE = Path("cache")
NVIDIA = "nvidia/OpenCodeInstruct", "8f3ba5bafe4d6e8db46082cf7ae6741bc370604d"
PACKAGES = "OpenCoder-LLM/opc-sft-stage2", "7d28f40d579edd7c24402d17d0c7639f991e6f8d"
SOURCES = {
    "instruction0.parquet": (
        *NVIDIA,
        "data/train-00000-of-00050.parquet",
        "342757e0c6b706c8f68cf0a867ead5c417d0273726453dbcfc934f5c3c6ca891",
    ),
    "instruction1.parquet": (
        *NVIDIA,
        "data/train-00001-of-00050.parquet",
        "2e822b1c8503683ab58aafe9eccbc546925f87bec45ced9b6040a43275e1d1d0",
    ),
    "exercise.json": (
        "codefuse-ai/CodeExercise-Python-27k",
        "05cd46734e0719b97d396be79d62fbd0de367853",
        "CodeExercise-Python-27k.json",
        "9fb79442ce24e3c9447b1a16a7a06dc9dab3aafb7e0ae8d61e4f32a116353919",
    ),
    "package0.parquet": (
        *PACKAGES,
        "package_instruct/train-00000-of-00002.parquet",
        "61a371eb5097af4ecba948e3610b8efda32cde3f67cf819dfdf0304f4f0879d8",
    ),
    "package1.parquet": (
        *PACKAGES,
        "package_instruct/train-00001-of-00002.parquet",
        "0ca80957524d41676243250d1dc6b42af470f20b51e2e0d93a813d61b6d44af4",
    ),
}


def fetch(name):
    CACHE.mkdir(exist_ok=True)
    dest = CACHE / name
    product, rev, filename, digest = SOURCES[name]
    if dest.exists():
        with dest.open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == digest, (
                f"Changed cached data at {dest}"
            )
        return dest
    url = f"https://huggingface.co/datasets/{product}/resolve/{rev}/{filename}"
    tmp = dest.with_suffix(".tmp")
    h = hashlib.sha256()
    with requests.get(url, timeout=(15, 90), stream=True) as r:
        if r.status_code != 200:
            raise ValueError(f"{product} {filename} responded with {r.status_code}")
        with tmp.open("wb") as f:
            for chunk in r.iter_content(1024 * 1024):
                f.write(chunk)
                h.update(chunk)
    if h.hexdigest() != digest:
        raise ValueError(f"Unexpected file at {url}")
    tmp.replace(dest)
    print("Verified", name, flush=True)
    return dest


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as t:
        list(t.map(fetch, SOURCES))
