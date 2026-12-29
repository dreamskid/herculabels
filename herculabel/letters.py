"""Letters read on the canvases: one row per physical sign, with the reading as published and where its box comes from.

A sign keeps one row however many letters its reader allows: `letter` is the reading kept first (a canonical Greek
capital, no diacritics), `candidates` every letter the reader allows, `raw_reading` the sign as written. A letter
restored in a lacuna (inside [ ]) is not ink and never a row. `box_yx` is [y0, x0, y1, x1] in pixels of the canvas's
`ink.png` (end exclusive), in the canvas frame, not the display frame. A box placed by AI agents on a team's ink map
(`placed_by_ai_from_edition`) is in pixels of the map that `note` names: its zone has no `2d/` canvas.
"""
from __future__ import annotations

import unicodedata
from typing import Iterable, List, Optional, Tuple

import pyarrow as pa

GREEK = "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
NAMES = dict(zip(("alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa", "lambda", "mu",
                  "nu", "xi", "omicron", "pi", "rho", "sigma", "tau", "upsilon", "phi", "chi", "psi", "omega"), GREEK))
SIGMAS = {"ϲ": "Σ", "Ϲ": "Σ", "ς": "Σ", "σ": "Σ"}
UNDERDOT = "\u0323"
BOX_ORIGINS = {
    "published": "box and reading published together by the reader",
    "published_column": "the reader published the column of the sign in its row, not a box",
    "published_box_linked_to_announcement": "a box its author published, joined to the letter read in a public "
                                            "announcement",
    "placed_from_published_figure": "placed by the library on the canvas after the annotated figure of a public "
                                    "announcement",
    "placed_by_ai_from_edition": "placed by AI agents on an ink map from a published edition, without papyrologist "
                                 "review of the boxes",
    "proposed_by_ai_accepted_by_eye": "box and letter proposed by AI models on an ink map, then accepted one by one by "
                                      "eye by the person `read_by` names, who is not a papyrologist",
}
DRAWN_BY_AUTHOR = ("published", "published_box_linked_to_announcement")   # the box itself is its author's
AI_PLACED = ("placed_by_ai_from_edition",)                                # excluded unless include_ai_placed=True
CERTAINTY = ("sure", "uncertain")

SCHEMA = pa.schema([
    ("annotation", pa.string()), ("scroll", pa.string()), ("zone", pa.string()), ("canvas", pa.string()),
    ("letter", pa.string()), ("candidates", pa.list_(pa.string())), ("raw_reading", pa.string()),
    ("certainty", pa.string()), ("certainty_raw", pa.string()), ("box_yx", pa.list_(pa.int32())),
    ("pixel_um", pa.float32()), ("size_mm", pa.list_(pa.float32())), ("prize_3d", pa.bool_()),
    ("z_min", pa.float32()), ("z_max", pa.float32()), ("line", pa.int32()), ("position_in_line", pa.int32()),
    ("source_sign_id", pa.string()), ("context", pa.string()), ("read_by", pa.string()), ("box_placed_by", pa.string()),
    ("box_origin", pa.string()), ("read_date", pa.string()), ("source_url", pa.string()), ("licence", pa.string()),
    ("note", pa.string()),
])


def normalize(raw: str) -> Tuple[str, bool]:
    """(canonical capital, uncertain): the sign as a reader wrote it, diacritics removed, an underdot (U+0323) read as
    doubt, lunate and final sigma as Σ, a letter's English name accepted. ValueError for anything but one letter."""
    s = (raw or "").strip()
    if s.lower() in NAMES:
        return NAMES[s.lower()], False
    nfd = unicodedata.normalize("NFD", s)
    doubt = UNDERDOT in nfd
    base = "".join(c for c in nfd if not unicodedata.combining(c))
    base = "".join(SIGMAS.get(c, c) for c in base).upper()
    base = SIGMAS.get(base, base)
    if len(base) != 1 or base not in GREEK:
        raise ValueError(f"not one Greek letter: {raw!r}")
    return base, doubt


def read_signs(reading: str) -> List[str]:
    """The signs of a published reading, each with its diacritics, in order; letters restored in a lacuna ([ ]),
    spaces and punctuation left out. A ']' with no '[' before it closes a lacuna that began before the reading."""
    restored = "]" in reading and ("[" not in reading or reading.index("]") < reading.index("["))
    clusters = []                                     # [text, restored], a base letter with its combining marks
    for c in unicodedata.normalize("NFD", reading):
        if c in "[]":
            restored = c == "["
        elif unicodedata.combining(c):
            if clusters:
                clusters[-1][0] += c
        else:
            clusters.append([c, restored])
    out = []
    for text, rest in clusters:
        try:
            normalize(text)
        except ValueError:
            continue
        if not rest:
            out.append(unicodedata.normalize("NFC", text))
    return out


def path_of(rows_path: str) -> str:
    """Where an annotation's letters sit: beside its rows, under letters/."""
    assert rows_path.endswith(".parquet"), rows_path
    return "letters/" + rows_path[:-len(".parquet")] + ".letters.parquet"


def table(rows: Iterable[dict]) -> pa.Table:
    rows = list(rows)
    return pa.Table.from_pylist([{f.name: r.get(f.name) for f in SCHEMA} for r in rows], schema=SCHEMA)


def empty() -> pa.Table:
    return SCHEMA.empty_table()


def check(t: pa.Table) -> List[str]:
    """Problems of a letters table; empty when it holds."""
    bad = []
    if t.schema != SCHEMA:
        return ["schema differs from letters.SCHEMA"]
    seen = set()
    for i, r in enumerate(t.to_pylist()):
        tag = f"row {i} ({r['canvas']} {r['source_sign_id']})"
        cands = r["candidates"] or []
        if any(c not in GREEK or len(c) != 1 for c in cands):
            bad.append(f"{tag}: candidates not canonical capitals: {cands}")
        if r["letter"] is not None and r["letter"] not in cands:
            bad.append(f"{tag}: letter {r['letter']} not among candidates {cands}")
        if r["box_origin"] not in BOX_ORIGINS:
            bad.append(f"{tag}: box_origin {r['box_origin']!r}")
        if r["certainty"] not in CERTAINTY:
            bad.append(f"{tag}: certainty {r['certainty']!r}")
        b = r["box_yx"] or []
        if len(b) != 4 or not (0 <= b[0] < b[2] and 0 <= b[1] < b[3]):
            bad.append(f"{tag}: box_yx {b} is not [y0, x0, y1, x1]")
        key = (r["annotation"], tuple(b), r["read_by"], r["read_date"])
        if key in seen:
            bad.append(f"{tag}: the same sign twice")
        seen.add(key)
    return bad


def select(t: pa.Table, letter: Optional[str] = None, include_alternatives: bool = False,
           prize_3d: Optional[bool] = None, certainty: Optional[str] = None,
           published_boxes_only: bool = False, include_ai_placed: bool = False) -> pa.Table:
    rows = t.to_pylist()
    if not include_ai_placed:
        rows = [r for r in rows if r["box_origin"] not in AI_PLACED]
    if letter is not None:
        want = normalize(letter)[0]
        rows = [r for r in rows if r["letter"] == want or (include_alternatives and want in (r["candidates"] or []))]
    if prize_3d is not None:
        rows = [r for r in rows if bool(r["prize_3d"]) == prize_3d]
    if certainty is not None:
        rows = [r for r in rows if r["certainty"] == certainty]
    if published_boxes_only:
        rows = [r for r in rows if r["box_origin"] in DRAWN_BY_AUTHOR]
    return table(rows)
