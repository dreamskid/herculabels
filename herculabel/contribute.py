"""Prepare a contribution: rows of a new annotation (ink or no ink), checked by the same rules as the library and
flagged for the 3D prize, or letters read on a canvas of the library. A new zone is proposed by adding its entry to
catalogue.json in the same pull request.

Usage: python -m herculabel.contribute rows.parquet --catalogue catalogue.json --out contributed.parquet
       python -m herculabel.contribute --letters boxes.json --out my-letters.parquet [--root DATA]
       python -m herculabel.contribute --check-catalogue [--catalogue catalogue.json]

Letters: a JSON list, one object per sign: `canvas` (the canvas name, as in the viewer), `letter` (the Greek letter as
read; an underdot marks doubt), `box_yx` ([y0, x0, y1, x1] in pixels of the canvas's ink.png, end exclusive),
`read_by`, `source_url`; optional `candidates`, `certainty` ("sure" / "uncertain"), `context`, `licence`, `read_date`,
`line`, `position_in_line`, `source_sign_id`, `note`, `pixel_um`, and `zone` where a canvas name is not unique. With
--root (a local copy of the dataset) the canvas's pixel size, the surface's z range and the 3D-prize mask are read, and
a box with no ink on the canvas is refused."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path, PurePosixPath

import pyarrow.parquet as pq

from . import catalogue as C
from . import letters as L
from . import records as R
from . import versions as V

NEEDED = ("canvas", "letter", "box_yx", "read_by", "source_url")
OPTIONAL = ("candidates", "certainty", "context", "licence", "read_date", "line", "position_in_line",
            "source_sign_id", "note", "pixel_um", "zone", "no_ink_known")


def prepare(cat: dict, rows: list):
    """(table in SCHEMA with prize flags, problems); problems empty: ready for a pull request."""
    zones = {z["id"] for z in cat["zones"]}
    unknown = sorted({r.get("zone") for r in rows} - zones)
    if unknown:
        return None, [f"unknown zone(s) {unknown}: add the zone to catalogue.json first"]
    t = R.from_rows(cat, rows)
    return t, R.check(cat, t)


def _canvas_files(cat: dict, canvas: str, zone=None) -> list:
    return [f for f in cat["files"] if PurePosixPath(f["path"]).stem == canvas and (zone is None or f["zone"] == zone)]


def _canvas_facts(root: Path, path: str):
    """(pixel_um, ink, prize mask or None, z grid, grid scale) of a library canvas in a local copy of the dataset.
    ValueError, naming the file, when one of its files does not hold what is read there."""
    import numpy as np
    import tifffile
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = None                        # the library's canvases go beyond 300 million pixels
    p = PurePosixPath(path)
    d = Path(root) / "2d" / Path(*p.parts[1:-1]) / p.stem
    if not d.is_dir():
        raise FileNotFoundError(f"{d}: the canvas folder is not in this copy of the dataset")
    try:
        pum = float(json.loads((d / "record.json").read_text())["pixel_um"])
    except (KeyError, TypeError, ValueError) as x:
        raise ValueError(f"{d / 'record.json'}: no pixel size (pixel_um) can be read ({type(x).__name__}: {x})")
    ink = np.asarray(Image.open(d / "ink.png")) > 0
    ink = ink[..., 0] if ink.ndim == 3 else ink
    mask = None
    if (d / "prize_3d.png").exists():
        mask = np.asarray(Image.open(d / "prize_3d.png")) > 0
        mask = mask[..., 0] if mask.ndim == 3 else mask
        if mask.shape != ink.shape:
            raise ValueError(f"{d / 'prize_3d.png'}: {mask.shape[0]} x {mask.shape[1]} pixels, but ink.png has "
                             f"{ink.shape[0]} x {ink.shape[1]}")
    z = tifffile.imread(d / "surface" / "z.tif")
    try:
        scale = json.loads((d / "surface" / "meta.json").read_text()).get("scale", [0.05, 0.05])
        scale = float(scale[0] if isinstance(scale, (list, tuple)) else scale)      # one number, or one per axis
    except (AttributeError, IndexError, TypeError, ValueError) as x:
        raise ValueError(f"{d / 'surface' / 'meta.json'}: no grid scale can be read ({type(x).__name__}: {x})")
    return pum, ink, mask, z, scale


def prepare_letters(cat: dict, entries: list, root=None):
    """(letters table in letters.SCHEMA, problems) for signs read on canvases of the library; table None when a
    problem is found. Scroll, zone, annotation and the 3D-prize flag come from the catalogue (on a Grand Prize scroll the
    flag needs the canvas's prize_3d.png, so --root; without it the flag is left empty and set by the library: there
    a letter is allowed when every ink pixel of its box is, and a letter given with `no_ink_known` when its whole box
    is). With --root a box that goes beyond the canvas is refused."""
    import numpy as np

    ids = V.ids(cat)
    gp = set(cat.get("grand_prize_scrolls", []))
    rows, bad = [], []
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            bad.append(f"entry {i}: an object with {', '.join(NEEDED)} is expected")
            continue
        tag = f"entry {i} ({e.get('canvas')!r}, {e.get('letter')!r})"
        for k in NEEDED:
            if e.get(k) in (None, "", []):
                bad.append(f"{tag}: {k} is missing")
        unknown = sorted(set(e) - set(NEEDED) - set(OPTIONAL))
        if unknown:
            bad.append(f"{tag}: unknown field(s) {unknown}; allowed: {', '.join(NEEDED + OPTIONAL)}")
        try:
            letter, doubt = L.normalize(str(e.get("letter") or ""))
            cands = [L.normalize(str(c))[0] for c in (e.get("candidates") or [])]
        except ValueError as x:
            bad.append(f"{tag}: letter: {x}")
            continue
        b = e.get("box_yx")
        if not (isinstance(b, list) and len(b) == 4 and all(isinstance(v, int) and not isinstance(v, bool) for v in b)
                and 0 <= b[0] < b[2] and 0 <= b[1] < b[3]):
            bad.append(f"{tag}: box_yx {b} is not [y0, x0, y1, x1] in whole canvas pixels (y0 < y1, x0 < x1)")
            continue
        found = _canvas_files(cat, str(e.get("canvas")), e.get("zone"))
        if len(found) != 1:
            bad.append(f"{tag}: canvas {e.get('canvas')!r} " + ("is not in the library (open an issue to add it)"
                       if not found else f"is in several zones {[f['zone'] for f in found]}: give `zone`"))
            continue
        f = found[0]
        scroll = PurePosixPath(f["path"]).parts[2]
        pum, zmin, zmax = e.get("pixel_um"), None, None
        prize = (f["rows"] > 0 and f["prize_3d_rows"] == f["rows"]) if scroll not in gp else None
        if root is not None:
            try:
                pum, ink, mask, z, scale = _canvas_facts(root, f["path"])
            except (FileNotFoundError, KeyError, ValueError) as x:
                bad.append(f"{tag}: {x}")
                continue
            y0, x0, y1, x1 = b
            if y1 > ink.shape[0] or x1 > ink.shape[1]:
                bad.append(f"{tag}: box_yx {b} goes beyond the canvas ({ink.shape[0]} x {ink.shape[1]} pixels, "
                           "rows then columns)")
                continue
            box = ink[y0:y1, x0:x1]
            if not box.any() and not e.get("no_ink_known"):
                bad.append(f"{tag}: no ink in box {b} on the canvas (a misplaced box?); give `no_ink_known` if the "
                           "canvas's labels do not cover this letter")
                continue
            if mask is not None:                         # under the ink of the box; without ink, under the whole box
                allowed = mask[y0:y1, x0:x1]
                prize = bool(allowed[box].all() if box.any() else allowed.all())
            zz = z[int(y0 * scale):int(np.ceil(y1 * scale)) + 1, int(x0 * scale):int(np.ceil(x1 * scale)) + 1]
            zz = zz[zz > 0]
            zmin, zmax = (float(zz.min()), float(zz.max())) if zz.size else (None, None)
        size = None if pum is None else [round((b[2] - b[0]) * pum / 1000, 2), round((b[3] - b[1]) * pum / 1000, 2)]
        certainty = e.get("certainty") or ("uncertain" if doubt else "sure")
        rows.append({"annotation": ids[f["path"]], "scroll": scroll, "zone": f["zone"], "canvas": e["canvas"],
                     "letter": letter, "candidates": [letter] + [c for c in dict.fromkeys(cands) if c != letter],
                     "raw_reading": str(e["letter"]), "certainty": certainty,
                     "certainty_raw": e.get("certainty"), "box_yx": b, "pixel_um": pum, "size_mm": size,
                     "prize_3d": prize, "z_min": zmin, "z_max": zmax, "line": e.get("line"),
                     "position_in_line": e.get("position_in_line"), "source_sign_id": e.get("source_sign_id"),
                     "context": e.get("context"), "read_by": e.get("read_by"), "box_placed_by": e.get("read_by"),
                     "box_origin": "published", "read_date": e.get("read_date"), "source_url": e.get("source_url"),
                     "licence": e.get("licence"), "note": e.get("note")})
    if bad:
        return None, bad
    t = L.table(rows)
    bad = L.check(t)
    return (None, bad) if bad else (t, [])


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("rows", nargs="?")
    a.add_argument("--catalogue")
    a.add_argument("--out")
    a.add_argument("--check-catalogue", action="store_true", help="check every zone of the catalogue and stop")
    a.add_argument("--letters", help="a JSON list of letter boxes read on canvases of the library")
    a.add_argument("--root", help="a local copy of the dataset: the canvas's pixel size, z range and prize mask")
    o = a.parse_args(argv)
    cat = C.load(o.catalogue)
    if o.check_catalogue:
        problems = C.catalogue_problems(cat)
        print("\n".join(problems) or f"catalogue complete: {len(cat['zones'])} zones")
        return 1 if problems else 0
    if o.letters:
        if not o.out:
            a.error("--out is needed with --letters")
        t, problems = prepare_letters(cat, json.loads(Path(o.letters).read_text()), o.root)
        if problems:
            print("\n".join(problems[:50]))
            return 1
        pq.write_table(t, o.out)
        print(f"{t.num_rows} letters ready: {o.out}")
        return 0
    if not (o.rows and o.out):
        a.error("rows and --out are needed to prepare a contribution")
    t, problems = prepare(cat, pq.read_table(o.rows).to_pylist())
    if problems:
        print("\n".join(problems[:50]))
        return 1
    pq.write_table(t, o.out)
    print(f"{t.num_rows} rows ready, {sum(t.column('prize_3d').to_pylist())} allowed for the 3D prize: {o.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
