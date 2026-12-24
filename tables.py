"""Read bounded, ordinary tables without evaluating spreadsheet formulae or macros."""

import csv
import io
import itertools
import math
import re
import warnings
import zipfile
from pathlib import Path
from xml.etree.ElementTree import ParseError

import numpy as np
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

READ_ERRORS = (
    OSError,
    KeyError,
    UnicodeError,
    ValueError,
    zipfile.BadZipFile,
    InvalidFileException,
    ParseError,
    csv.Error,
)


def sheets(f: Path, rows=12001, cols=160):
    if f.stat().st_size > 20_000_000:
        raise ValueError("Large file")
    if f.suffix.lower() == ".xlsx":
        with zipfile.ZipFile(f) as z:
            if (
                len(z.infolist()) > 1000
                or sum(t.file_size for t in z.infolist()) > 85_000_000
            ):
                raise ValueError("Large workbook")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            wb = load_workbook(f, read_only=True, data_only=True, keep_links=False)
            try:
                for i, ws in enumerate(wb.worksheets[:8]):
                    if ws.max_row and ws.max_row < 30:
                        continue
                    ncols = min(cols, ws.max_column or cols)
                    yield (
                        i,
                        [
                            tuple(row[:cols])
                            for row in itertools.islice(
                                ws.values, min(rows, 1_200_000 // ncols)
                            )
                        ]
                        if (ws.max_column or cols) <= cols
                        else list(
                            ws.iter_rows(
                                values_only=True,
                                max_row=min(
                                    rows, ws.max_row or rows, 1_200_000 // ncols
                                ),
                                max_col=ncols,
                            )
                        ),
                    )
            finally:
                wb.close()
    else:
        b = f.read_bytes()
        if b.startswith((b"PK", b"<!")):
            raise ValueError("Unexpected file type")
        for enc in [
            "utf-8-sig",
            "utf-16" if b[:2] in [b"\xff\xfe", b"\xfe\xff"] else "cp1252",
            "latin1",
        ]:
            try:
                s = b.decode(enc)
                break
            except UnicodeError:
                continue
        head = "\n".join(s.splitlines()[:10])
        sep = max(",;\t|", key=head.count)
        try:
            sep = csv.Sniffer().sniff(head, delimiters=",;\t|").delimiter
        except csv.Error:
            pass
        it = csv.reader(io.StringIO(s), delimiter=sep)
        yield 0, [tuple(row[:cols]) for row in itertools.islice(it, rows)]


def numeric(values):
    """Skip text except for small categorical alphabets. Never export free text."""

    def number(x):
        if x is None:
            return math.nan
        try:
            return float(x)
        except (TypeError, ValueError):
            if isinstance(x, str) and re.fullmatch(r"-?\d+,\d+", x.strip()):
                return float(x.replace(",", "."))
            return math.nan

    z = np.fromiter((number(v) for v in values), float)
    z[~np.isfinite(z)] = np.nan
    if np.isnan(z).mean() < 0.22:
        return z, False
    cleaned = [str(x).strip().casefold() if x is not None else "" for x in values]
    levels = sorted(set(cleaned) - {"", "none", "nan", "na", "n/a"})
    if 2 <= len(levels) <= 10:
        mapping = {x: i for i, x in enumerate(levels)}
        return np.array([mapping.get(x, np.nan) for x in cleaned], dtype=float), True
    return None, False


def columns(rows):
    if len(rows) < 33:
        return
    for j, vs in enumerate(itertools.zip_longest(*rows[1:], fillvalue=None)):
        z, is_text = numeric(vs)
        if z is None:
            continue
        good = z[np.isfinite(z)]
        if len(good) < 32 or np.unique(good).size < 2:
            continue
        if np.all(np.diff(good) >= 0) or np.all(np.diff(good) <= 0):
            continue
        yield j, z, is_text
