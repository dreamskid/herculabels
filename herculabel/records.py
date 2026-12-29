"""The row format (the stos label rows plus the library's columns) and its checks.

One row is one polyline: `points_zyx` in level-0 voxels of the scan named by `volume`, `normals_zyx` the unit surface
normal at each point (empty for scribbles drawn in a volume), `label` (ink, no_ink, unlabelled, verso, verso_fibre, air
as the category allows), `category` (what kind of evidence it is), `zone` (one source on one scroll), and `prize_3d`
with `prize_3d_reason`, computed from the catalogue, never given by hand. `ink_depth_vx` is the measured depth of the
ink along `normals_zyx` (null where no plane stands out); the points are never moved by it."""
from __future__ import annotations

from typing import List, Tuple

import numpy as np
import pyarrow as pa

from . import catalogue as C

_POINT = pa.list_(pa.list_(pa.float32(), 3))
SCHEMA = pa.schema([
    ("scroll", pa.string()), ("volume", pa.string()), ("scribble_id", pa.string()), ("label", pa.string()),
    ("grown", pa.bool_()), ("parent_id", pa.string()), ("points_zyx", _POINT), ("normals_zyx", _POINT),
    ("canvas", pa.string()), ("category", pa.string()), ("zone", pa.string()), ("prize_3d", pa.bool_()),
    ("prize_3d_reason", pa.string()), ("ink_depth_vx", pa.float32()),
])
STOS_COLUMNS = ["scroll", "scribble_id", "label", "grown", "parent_id", "points_zyx"]


def _z_max(points) -> float:
    a = np.asarray(points, np.float64).reshape(-1, 3)
    if not len(a) or not np.isfinite(a).all():
        return float("inf")                      # an empty or non-finite polyline is never allowed
    return float(a[:, 0].max())


def prize_flags(cat: dict, table: pa.Table) -> Tuple[np.ndarray, List[str]]:
    """Per row: allowed for the 3D prize, and the reason when not ("" when allowed). Not allowed: a point at or above
    the guard slice of a Grand Prize scroll, a scroll with no catalogued volume, or a zone whose labels were made with a
    model not established clean of the reserved thirds (reserved_model other than "no"; how a "no" stands, documented
    or inferred, is the zone's reserved_model_basis)."""
    zones = {z["id"]: z for z in cat["zones"]}
    ok = np.ones(table.num_rows, bool)
    why = [""] * table.num_rows
    scrolls, zids, pts = (table.column(c).to_pylist() for c in ("scroll", "zone", "points_zyx"))
    for i in range(table.num_rows):
        z = zones.get(zids[i])
        if z is None or z.get("reserved_model") != "no":
            ok[i] = False
            why[i] = ("unknown zone" if not z else
                      "a model behind the labels was trained on a reserved third (yes)" if z.get("reserved_model") == "yes"
                      else f"model behind the labels not cleared of the reserved thirds ({z.get('reserved_model')})")
            continue
        if scrolls[i] not in cat["volumes"]:
            ok[i] = False
            why[i] = f"scroll {scrolls[i]} not in the catalogue's volumes"
            continue
        g = C.prize_guard_z(cat, scrolls[i])
        if g is not None and _z_max(pts[i]) >= g:
            ok[i] = False
            why[i] = (f"reaches the reserved top third of {scrolls[i]} (z >= {C.reserved_floor(cat, scrolls[i])}, "
                      f"guard {g})")
    return ok, why


def with_prize_flags(cat: dict, table: pa.Table) -> pa.Table:
    ok, why = prize_flags(cat, table)
    for c in ("prize_3d", "prize_3d_reason"):
        if c in table.column_names:
            table = table.drop_columns([c])
    table = table.append_column("prize_3d", pa.array(ok, pa.bool_()))
    table = table.append_column("prize_3d_reason", pa.array(why, pa.string()))
    if "ink_depth_vx" not in table.column_names:
        table = table.append_column("ink_depth_vx", pa.nulls(table.num_rows, pa.float32()))
    return table.select(SCHEMA.names).cast(SCHEMA)


def from_rows(cat: dict, rows: list) -> pa.Table:
    """A table in SCHEMA from row dicts; the prize flags are computed here."""
    rows = [{k: v for k, v in r.items() if k not in ("prize_3d", "prize_3d_reason")} for r in rows]
    rows = [dict({"ink_depth_vx": None}, **r) for r in rows]
    t = pa.Table.from_pylist(rows, schema=pa.schema([f for f in SCHEMA if f.name not in ("prize_3d", "prize_3d_reason")]))
    return with_prize_flags(cat, t)


NORMAL_TOL = 1e-3   # a stored normal is a direction: its length is 1 within this


def _triples(values):
    """The points (or the normals) of one row as an N x 3 array; None when one of them is not given, or is not three
    numbers."""
    try:
        a = np.asarray(values, np.float64)
    except (TypeError, ValueError):
        return None
    return a if a.ndim == 2 and a.shape[1] == 3 else None


def unit_normals(normals) -> bool:
    """True when every normal is finite and of unit length (a null normal, from a collapsed mesh cell, is no
    direction)."""
    n = _triples(normals)
    if n is None:
        return False
    with np.errstate(invalid="ignore"):
        return bool(np.isfinite(n).all() and (np.abs(np.linalg.norm(n, axis=1) - 1.0) <= NORMAL_TOL).all())


def check(cat: dict, table: pa.Table) -> List[str]:
    """Problems of a table (empty list: good): columns, categories and labels, zone and scroll, catalogued scan, points
    (three numbers each) and normals (none, or one per point, each a direction of unit length), and prize flags equal
    to the rule."""
    bad = [f"missing column {c}" for c in SCHEMA.names if c not in table.column_names]
    if bad:
        return bad
    zones = {z["id"]: z for z in cat["zones"]}
    cols = {c: table.column(c).to_pylist() for c in ("scroll", "label", "category", "zone", "scribble_id", "volume",
                                                      "prize_3d", "prize_3d_reason")}
    ok, why = prize_flags(cat, table)
    pts, nrm = table.column("points_zyx").to_pylist(), table.column("normals_zyx").to_pylist()
    for i in range(table.num_rows):
        cat_, lab, zid, scroll = cols["category"][i], cols["label"][i], cols["zone"][i], cols["scroll"][i]
        where = f"row {i} ({cols['scribble_id'][i]})"
        if cat_ not in cat["categories"]:
            bad.append(f"{where}: unknown category {cat_!r}")
        elif lab not in cat["categories"][cat_]["labels"]:
            bad.append(f"{where}: label {lab!r} not allowed in category {cat_}")
        z = zones.get(zid)
        if z is None:
            bad.append(f"{where}: unknown zone {zid!r}")
            continue
        if scroll not in cat["volumes"]:
            bad.append(f"{where}: scroll {scroll} not in the catalogue's volumes")
            continue
        if scroll in cat.get("grand_prize_scrolls", []) and not cat["volumes"][scroll].get("gp"):
            bad.append(f"{where}: {scroll} is on the Grand Prize list but its volume says gp false")
        if z["scroll"] != scroll:
            bad.append(f"{where}: scroll {scroll} but zone {zid} is on {z['scroll']}")
        elif cols["volume"][i] != C.zone_scan(cat, z)["volume"]:
            bad.append(f"{where}: volume {cols['volume'][i]} is not the catalogued scan of zone {zid} ({scroll})")
        if cols["prize_3d"][i] is not bool(ok[i]) or (cols["prize_3d_reason"][i] or "") != why[i]:
            bad.append(f"{where}: 3D-prize flag {cols['prize_3d'][i]} but the rule gives {bool(ok[i])} ({why[i]!r})")
        if cat_ in cat["categories"] and cat_ not in z["categories"]:
            bad.append(f"{where}: category {cat_} not declared for zone {zid}")
        if not pts[i] or (nrm[i] and len(pts[i]) != len(nrm[i])):
            bad.append(f"{where}: {len(pts[i] or [])} points and {len(nrm[i] or [])} normals")
        elif _triples(pts[i]) is None:
            bad.append(f"{where}: a point that is not three numbers")
        elif not np.isfinite(_triples(pts[i])).all():
            bad.append(f"{where}: non-finite point")
        elif nrm[i] and not unit_normals(nrm[i]):
            bad.append(f"{where}: a normal that is not finite and of unit length")
    return bad
