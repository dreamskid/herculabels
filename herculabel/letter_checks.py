"""The library's measure of contributed letters against the ink map, letter box by letter box
(checks/letter_checks.parquet).

A contribution that comes with the ink map its author drew on (`reading.png` beside `ink.png` in the canvas's 2D
folder) is measured before its letters are given as sure (CONTRIBUTING.md, « What happens to a pull request »): for
each letter box, the share of the drawn ink that lies where the ink map shows none. One line per measured box: where
it is (`annotation`, `annotation_version`, `canvas`, `box_yx` in pixels of the canvas's ink.png, `sign`: its author's
own id, `name`: the letter its author gave it), the measure (`ink_map`: the image measured against, in the canvas's
folder; `cutoff`: the grey level, 0 to 255, from which the map counts as ink, and `cutoff_origin`, where it comes
from; `label_ink_px`: the drawn ink pixels in the box; `ink_beyond_map_share`: the share of them where the map is
below the cutoff; `measured_on`: `drawn_ink`, every drawn pixel, or `stroke_middle`, the middle of the author's
strokes, for a pen wider than the ink of the map: MEASURES), and the rows of the annotation that lie in the box (`source_rows`, the key `query.load` gives
every row).

It is a measure, not a verdict: it says where the drawing lies, not whether the form is a letter, and anyone can make
it again from the published files (`measure`, `measure_stroke_middle`). A letter drawn from the map itself lies on it by construction. The
table's metadata hold what is measured and the share above which a load leaves a letter out unless asked
(`herculabel_letter_check_rule`, its `threshold`: THRESHOLD here) and the version of each annotation that was measured
(`herculabel_letters_checked`). A measure speaks of one version of the rows: read at another version, an annotation
is as if it had not been measured. The author's files are never changed: his own word on a letter (`certainty` in
his letters file) stays beside the library's figure (`query.letters`).

Not to be confused with the readers' reviews of the viewer (thumbs and dated notes, kept as discussions of another
repository): those are opinions of readers and change nothing in a load."""
from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
import pyarrow as pa

PATH = "checks/letter_checks.parquet"
THRESHOLD = 0.20                 # a letter with more than this share of its drawn ink off the ink map is left out
CUTOFF_ORIGINS = {
    "author": "the cutoff its author used for the box",
    "otsu_in_box": "Otsu's threshold of the ink map inside the box, for labels published without a cutoff",
}
MEASURES = {
    "drawn_ink": "every drawn ink pixel of the box (`measure`)",
    "stroke_middle": "the middle of the author's strokes, for labels drawn with a pen wider than the ink of the map "
                     "(`measure_stroke_middle`)",
}
REACH_PX = 8                     # the middle of a stroke is on the map where the map shows ink this near (canvas pixels)
SCHEMA = pa.schema([
    ("annotation", pa.string()), ("annotation_version", pa.int32()), ("source_file", pa.string()),
    ("scroll", pa.string()), ("zone", pa.string()), ("canvas", pa.string()), ("sign", pa.string()),
    ("box_yx", pa.list_(pa.int32())), ("name", pa.string()), ("ink_map", pa.string()),
    ("measured_on", pa.string()), ("cutoff", pa.float32()), ("cutoff_origin", pa.string()), ("label_ink_px", pa.int32()),
    ("ink_beyond_map_share", pa.float32()), ("source_rows", pa.list_(pa.int32())), ("date", pa.string()),
])


def otsu(values: np.ndarray) -> int:
    """Otsu's threshold of grey levels (0 to 255, uint8): the level from which a value counts as ink. Values of one
    grey level hold no two populations to separate: refused."""
    values = np.asarray(values)
    if values.dtype != np.uint8:
        raise ValueError(f"grey levels 0 to 255 are expected as uint8, not {values.dtype}")
    h = np.bincount(values.ravel(), minlength=256).astype(np.float64)
    if np.count_nonzero(h) < 2:
        raise ValueError("the values hold one grey level: no threshold separates two populations")
    w, m = np.cumsum(h), np.cumsum(h * np.arange(256))
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (m[-1] * w - m * w[-1]) ** 2 / (w * (w[-1] - w))
    between[~np.isfinite(between)] = -1
    return int(np.argmax(between)) + 1


def measure(ink: np.ndarray, ink_map: np.ndarray, box_yx: Sequence[int], cutoff: Optional[float] = None) -> dict:
    """One letter box against the ink map. `ink`: the canvas's label (ink.png, ink where > 0); `ink_map`: the map its
    author drew on, as grey levels 0 to 255 (uint8) on the same grid (reading.png); `box_yx`: [y0, x0, y1, x1] in
    canvas pixels; `cutoff`: the level from which the map counts as ink, its author's where he gave one, else Otsu's
    threshold of the map inside the box (a box where the map holds one grey level has none: the cutoff has to be
    given). Gives `label_ink_px`, `cutoff`, `cutoff_origin` and `ink_beyond_map_share`, the share of the label's ink
    in the box where the map is below the cutoff. Every drawn pixel of the box counts, a neighbouring letter's too
    where two boxes overlap."""
    ink, ink_map = np.asarray(ink), np.asarray(ink_map)
    if ink.shape != ink_map.shape or ink.ndim != 2:
        raise ValueError(f"label {ink.shape} and ink map {ink_map.shape} are not two images on one grid")
    if ink_map.dtype != np.uint8:
        raise ValueError(f"the ink map is expected as grey levels 0 to 255 (uint8), not {ink_map.dtype}")
    y0, x0, y1, x1 = (int(v) for v in box_yx)
    if not (0 <= y0 < y1 <= ink.shape[0] and 0 <= x0 < x1 <= ink.shape[1]):
        raise ValueError(f"box {list(box_yx)} is not [y0, x0, y1, x1] inside the canvas {ink.shape}")
    label, grey = ink[y0:y1, x0:x1] > 0, ink_map[y0:y1, x0:x1]
    n = int(label.sum())
    if not n:
        raise ValueError(f"box {list(box_yx)} holds no drawn ink")
    origin = "author" if cutoff is not None else "otsu_in_box"
    if cutoff is None and int(grey.min()) == int(grey.max()):
        raise ValueError(f"the ink map holds one grey level ({int(grey.min())}) in box {list(box_yx)}: Otsu has no "
                         "cutoff there, give the level from which the map counts as ink")
    cut = float(cutoff) if cutoff is not None else float(otsu(grey))
    return {"label_ink_px": n, "cutoff": cut, "cutoff_origin": origin,
            "ink_beyond_map_share": float((label & (grey < cut)).sum()) / n}


def measure_stroke_middle(ink: np.ndarray, ink_map: np.ndarray, box_yx: Sequence[int], lines_xy: Sequence,
                          cutoff: Optional[float] = None) -> dict:
    """The same figure taken along the middle of the author's strokes, for a pen wider than the ink of the map: there
    the edges of every stroke lie off the map, whatever was drawn. `lines_xy`: the strokes of the letter as its author
    drew them, each a list of [x, y] canvas pixels (`signs[].lines_xy` of the canvas's record.json). The strokes are
    walked in steps of 2 pixels; a step counts as beyond the map where the map stays below the cutoff within REACH_PX
    pixels of it (a square). The other arguments and the result are those of `measure`."""
    out = measure(ink, ink_map, box_yx, cutoff)
    ink_map, off, n = np.asarray(ink_map), 0, 0
    h, w = ink_map.shape
    for line in lines_xy:
        p = np.asarray(line, np.float64).reshape(-1, 2)
        if len(p) < 2:
            continue
        at = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        t = np.arange(0.0, at[-1], 2.0)
        xs = np.clip(np.interp(t, at, p[:, 0]).round().astype(int), 0, w - 1)
        ys = np.clip(np.interp(t, at, p[:, 1]).round().astype(int), 0, h - 1)
        for y, x in zip(ys, xs):
            near = ink_map[max(y - REACH_PX, 0):y + REACH_PX + 1, max(x - REACH_PX, 0):x + REACH_PX + 1]
            off += int(near.max() < out["cutoff"])
        n += len(t)
    if not n:
        raise ValueError(f"box {list(box_yx)}: its author's strokes have no length")
    return dict(out, ink_beyond_map_share=off / n)


def checked(table: pa.Table) -> Dict[str, int]:
    """Annotation -> the version of its rows that was measured."""
    return json.loads((table.schema.metadata or {}).get(b"herculabel_letters_checked", b"{}"))


def rule(table: pa.Table) -> dict:
    """What is measured and the share above which a load leaves a letter out, as the table states it."""
    return json.loads((table.schema.metadata or {}).get(b"herculabel_letter_check_rule", b"{}"))


def threshold(table: pa.Table) -> float:
    """The share the table states it was published with (THRESHOLD where it states none). What a load leaves out,
    the `not_sure` mode and the counts all go by THRESHOLD of this package, whatever a table states."""
    return float(rule(table).get("threshold", THRESHOLD))


def beyond(share: float, above: float) -> bool:
    """Whether a measured share is above a threshold, both read as the table stores them (32-bit floats): a letter
    measured at the threshold itself is not above it."""
    return bool(np.float32(share) > np.float32(above))


def rows_off_map(table: pa.Table, above: Optional[float] = None) -> Dict[Tuple[str, int], Set[int]]:
    """(annotation, the version measured) -> the rows that lie in a letter with more than `above` of its drawn ink
    off the ink map (THRESHOLD when not given). Rows in no measured box are in no entry: nothing was measured of
    them."""
    above = THRESHOLD if above is None else float(above)
    out: Dict[Tuple[str, int], Set[int]] = {}
    for a, v, s, rows in zip(table.column("annotation").to_pylist(), table.column("annotation_version").to_pylist(),
                             table.column("ink_beyond_map_share").to_pylist(), table.column("source_rows").to_pylist()):
        if beyond(s, above):
            out.setdefault((a, int(v)), set()).update(rows or [])
    return out


def by_box(table: pa.Table) -> Dict[Tuple[str, Tuple[int, ...]], dict]:
    """(annotation, box_yx) -> the line of the table, to join the letters on."""
    return {(r["annotation"], tuple(r["box_yx"])): r for r in table.to_pylist()}


def check(table: pa.Table) -> List[str]:
    """Problems of a table of letter measures; empty when it holds."""
    if table.schema.remove_metadata() != SCHEMA:
        return ["schema differs from letter_checks.SCHEMA"]
    bad, owner, seen = [], {}, set()
    for i, r in enumerate(table.to_pylist()):
        tag = f"line {i} ({r['canvas']} sign {r['sign']})"
        s = r["ink_beyond_map_share"]
        if s is None or not 0.0 <= s <= 1.0:
            bad.append(f"{tag}: ink_beyond_map_share {s!r} is not a share between 0 and 1")
        if not r["label_ink_px"] or r["label_ink_px"] < 1:
            bad.append(f"{tag}: no drawn ink in the box, nothing to measure")
        if r["measured_on"] not in MEASURES:
            bad.append(f"{tag}: measured_on {r['measured_on']!r} is not one of {sorted(MEASURES)}")
        if r["cutoff_origin"] not in CUTOFF_ORIGINS:
            bad.append(f"{tag}: cutoff_origin {r['cutoff_origin']!r} is not one of {sorted(CUTOFF_ORIGINS)}")
        if r["cutoff"] is None or not 0.0 <= r["cutoff"] <= 256.0:
            bad.append(f"{tag}: cutoff {r['cutoff']!r} is not a grey level")
        if not r["ink_map"]:
            bad.append(f"{tag}: the ink map measured against is not named")
        b = r["box_yx"] or []
        if len(b) != 4 or not (0 <= b[0] < b[2] and 0 <= b[1] < b[3]):
            bad.append(f"{tag}: box_yx {b} is not [y0, x0, y1, x1]")
        if not r["source_rows"]:
            bad.append(f"{tag}: no row of the annotation in the box")
        key = (r["annotation"], tuple(b))
        if key in seen:
            bad.append(f"{tag}: the same box twice")
        seen.add(key)
        for row in r["source_rows"] or []:
            k = (r["annotation"], r["annotation_version"], row)
            if k in owner:
                bad.append(f"{tag}: row {row} lies in two boxes (also sign {owner[k]})")
            owner[k] = r["sign"]
    return bad
