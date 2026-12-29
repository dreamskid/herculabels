"""Move 3D annotations between the original 8.64 / 9.36 um prize scans and the 2026-12-23 vctomo-pag1000 scans.

Transforms are those of HARMOS, AndreasHad04/vctomo-align (MIT licence, Copyright (c) 2026 Andreas Hadjinicolaou;
exact commit recorded in vctomo_transforms.json). This module applies the whole `fit.fine` model, version 2, of its
`align.py` (missing slices, smooth part, drift, the shifts of the scan's views, the step of the 8.64 um scans between
two rounds, the rest on a grid), in its default mode (a place goes to the mean of all directions), never the matrix
alone.

Coordinate order: HercuLabels stores `points_zyx` and `normals_zyx` in (z, y, x) order, whereas vctomo-align operates
in (x, y, z); axes are converted at the boundary. Surface normals are transported by the inverse-transpose of the
linear part of the source's matrix and re-normalised to unit length (what that leaves out is measured in the README).
"""
from __future__ import annotations

import base64
import json
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from . import catalogue as C
from . import records as R

HERE = Path(__file__).resolve().parent
TRANSFORMS_PATH = HERE / "vctomo_transforms.json"

VOLUME_FRAME_KEY = b"herculabel_volume_frame"
VCTOMO_COMMIT_KEY = b"herculabel_vctomo_commit"
LEVEL_KEY = b"herculabel_level"
SOURCE_VOLUME_COL = "source_volume"
_CHUNK_ROWS = 20_000   # bounds peak memory when transforming a large table directly

_PART = 16_384         # points moved at a time: the arrays of one part stay in the processor's cache
_THREADS = 4
_BACK_ROUNDS = 60      # the way back stops before, once every point is within _BACK_ERROR
_BACK_ERROR = 1e-9     # voxels

_CACHE: Optional[dict] = None
_PREPARED: Dict[str, dict] = {}


def _data() -> dict:
    global _CACHE
    if _CACHE is None:
        _CACHE = json.loads(TRANSFORMS_PATH.read_text())
    return _CACHE


def source() -> dict:
    """Provenance and licence of the shipped vctomo-pag1000 transforms."""
    return dict(_data()["source"])


def scrolls() -> Tuple[str, ...]:
    """Scrolls that have a 2026-12-23 vctomo-pag1000 transform in HercuLabels."""
    return tuple(sorted(_data()["scrolls"]))


def info(scroll: str) -> dict:
    """Transform record for one scroll; ValueError when HercuLabels holds none for the scroll."""
    sc = _data()["scrolls"]
    if scroll not in sc:
        raise ValueError(
            f"{scroll} has no 2026-12-23 vctomo-pag1000 transform in HercuLabels; "
            f"available scrolls: {list(sorted(sc))}"
        )
    return sc[scroll]


def reserved_floor(cat: dict, scroll: str) -> Optional[int]:
    """First slice of the reserved top third on the vctomo-pag1000 volume, floor(2 * Z_new / 3); None off Grand Prize."""
    if not C.is_grand_prize(cat, scroll):
        return None
    z_new = info(scroll)["new_z_size"]
    return (2 * int(z_new)) // 3


def prize_guard_z(cat: dict, scroll: str, margin: Optional[int] = None) -> Optional[int]:
    """Guard slice on the vctomo-pag1000 volume (reserved_floor - margin); None off Grand Prize."""
    floor = reserved_floor(cat, scroll)
    m = cat.get("prize_guard_margin_vx", 512) if margin is None else margin
    return None if floor is None else floor - int(m)


def _mended_z(z: np.ndarray, e: dict) -> np.ndarray:
    """z once the slices missing from the original scan are counted."""
    out = z.astype(np.float64, copy=True)
    for first in e["missing_slices"]:
        out += np.clip(z - first + 1.0, 0.0, 1.0)
    return out


def _unmended_z(a: np.ndarray, e: dict) -> np.ndarray:
    """Exact inverse of `_mended_z`, which is piecewise linear: slope 2 over the voxel before a missing slice, else 1."""
    out = a.astype(np.float64, copy=True)
    for k, first in enumerate(sorted(e["missing_slices"])):
        out -= np.clip((a - (first - 1.0 + k)) / 2.0, 0.0, 1.0)
    return out


def _cell(knots: np.ndarray, x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Between which knots x lies, and how far on (held at the ends)."""
    i = np.clip(np.searchsorted(knots, x, "right") - 1, 0, len(knots) - 2)
    return i, np.clip((x - knots[i]) / (knots[i + 1] - knots[i]), 0.0, 1.0)


def _prepared(scroll: str) -> dict:
    """The scroll's `fit.fine` record as arrays, made once."""
    if scroll not in _PREPARED:
        rec = info(scroll)
        e = rec["fine"]
        if e.get("version") != 2:
            raise ValueError(f"{scroll}: fit.fine version {e.get('version')!r}, this module reads version 2")
        g = e["point"]
        new_to_old = np.asarray(rec["transformation_matrix"], np.float64)
        parts = [{k: np.asarray(v, np.float64) for k, v in g[name].items()} for name in ("across", "along")]
        rest = dict(g["rest"])
        raw = np.frombuffer(zlib.decompress(base64.b64decode(rest["shift"])), "<i2")
        out = dict(e, new_to_old=new_to_old, smooth=np.asarray(g["smooth"], np.float64),
                   drift=np.asarray(g["drift"], np.float64), z=np.asarray(e["z"], np.float64),
                   centre=np.asarray(e["centre"], np.float64), s=np.asarray(e["s"], np.float64),
                   joint=np.asarray(e["joint"], np.float64), floors=np.asarray(e["floors"], np.float64), parts=parts,
                   rest=dict(corner=np.asarray(rest["corner"], np.float64), step=float(rest["step"]),
                             nodes=np.asarray(rest["nodes"]), shift=raw.reshape(*rest["nodes"], 3) * rest["unit"]))
        if "jump" in g:
            out["jump"] = {k: np.asarray(v, np.float64) for k, v in g["jump"].items()}
        _PREPARED[scroll] = out
    return _PREPARED[scroll]


def _views_shift(d: np.ndarray, z: np.ndarray, e: dict) -> np.ndarray:
    """Mean shift (x, y, z) of a place over the views of the original scan (`views` of align.py, all directions alike).

    The view at angle f displaces what it sees by `across` along f and by `along` in z, by the place `a` across the
    beam, the height `u` at the detector (in turns), the way `t` along the ray and the height `h` in the scan."""
    s, joint = e["s"], e["joint"]
    h = z / e["height"] - 0.5
    k0, w = _cell(e["floors"], z)
    n = len(d)
    cc, cb, bb, total = (np.zeros(n) for _ in range(4))
    right = np.zeros((3, n))
    for f in np.arange(e["views"]) * 2.0 * np.pi / e["views"]:
        c, b = np.cos(f), np.sin(f)
        a, t = d @ [c, b], d @ [-b, c] / 3000.0
        u = (z / e["pitch"] - e["sense"] * f / (2.0 * np.pi)) % 1.0
        i, x = _cell(s, a)
        i0, x0 = _cell(joint, a)
        off = []
        for v in e["parts"]:
            m = v["turn"].shape[1]
            j = np.floor(u * m).astype(int)
            y = u * m - j
            j, k = j % m, (j + 1) % m
            # still and deep are lines between the knots s, like turn: all are read in the cell already found
            still = v["still"]
            deep = v["deep"]
            flat = np.stack([still[:, :4] @ [c, b, np.cos(2.0 * f), np.sin(2.0 * f)], still[:, 4:] @ [1.0, c, b],
                             deep @ [1.0, 0.0, c, b], deep[:, 1]], 1)
            q = flat[i] * (1.0 - x)[:, None] + flat[i + 1] * x[:, None]
            r = ((1.0 - x) * ((1.0 - y) * v["turn"][i, j] + y * v["turn"][i, k])
                 + x * ((1.0 - y) * v["turn"][i + 1, j] + y * v["turn"][i + 1, k]))
            r += q[:, 0] + h * q[:, 1] + t * (q[:, 2] + h * q[:, 3] + (1.0 - y) * v["late"][j] + y * v["late"][k])
            mv = v["moves"] @ [1.0, c, b]
            r += ((1.0 - x0) * ((1.0 - w) * mv[i0, k0] + w * mv[i0, k0 + 1])
                  + x0 * ((1.0 - w) * mv[i0 + 1, k0] + w * mv[i0 + 1, k0 + 1]))
            off.append(r)
        share = np.clip(0.5 - a / (2.0 * e["overlap"]), 0.0, 1.0)
        cc += share * c * c
        cb += share * c * b
        bb += share * b * b
        total += share
        right += share * np.stack([off[0] * c, off[0] * b, off[1]])
    det = cc * bb - cb * cb
    return np.stack([(bb * right[0] - cb * right[1]) / det, (cc * right[1] - cb * right[0]) / det, right[2] / total], 1)


def _jump_shift(d: np.ndarray, z: np.ndarray, e: dict) -> np.ndarray:
    """The step of the 8.64 um scans from one round of the scan to the next, a table over radius and turn (`jump`)."""
    v = e["jump"]
    f, shift = np.arctan2(d[:, 1], d[:, 0]), v["shift"]
    m = shift.shape[1]
    u = (z / e["pitch"] - e["sense"] * f / (2.0 * np.pi)) % 1.0 * m
    i, x = _cell(v["radius"], np.hypot(d[:, 0], d[:, 1]))
    j = np.floor(u).astype(int)
    x, y, j, k = x[:, None], (u - j)[:, None], j % m, (j + 1) % m
    s = ((1.0 - x) * ((1.0 - y) * shift[i, j] + y * shift[i, k])
         + x * ((1.0 - y) * shift[i + 1, j] + y * shift[i + 1, k]))
    c, b = np.cos(f), np.sin(f)
    return np.stack([s[:, 0] * c - s[:, 1] * b, s[:, 0] * b + s[:, 1] * c, s[:, 2]], 1)


def _rest_shift(p: np.ndarray, r: dict) -> np.ndarray:
    """What is left, on a grid, straight lines between the nodes (`grid` of align.py)."""
    q = np.clip((p - r["corner"]) / r["step"], 0.0, r["nodes"] - 1)
    i = np.minimum(q.astype(int), r["nodes"] - 2)
    t = q - i
    out = np.zeros(p.shape)
    for c in np.ndindex(2, 2, 2):
        out += np.prod(np.where(c, t, 1.0 - t), axis=1)[:, None] * r["shift"][tuple((i + c).T)]
    return out


def _forward_xyz(p: np.ndarray, e: dict) -> np.ndarray:
    """Points (x, y, z) of the original scan, missing slices counted, to the new scan (`to_new` of align.py)."""
    d, z = p[:, :2] - e["centre"], p[:, 2]
    x, y = d.T / 4000.0
    q = p + np.stack([np.ones(len(p)), x, y, x * x, x * y, y * y, z / 1e4 - 1.0], 1) @ e["smooth"]
    i, w = _cell(e["z"], z)
    q += e["drift"][i] * (1.0 - w)[:, None] + e["drift"][i + 1] * w[:, None]
    q += _views_shift(d, z, e) + _rest_shift(p, e["rest"])
    return q + _jump_shift(d, z, e) if "jump" in e else q


def _by_parts(points_zyx, move) -> np.ndarray:
    """`move` on the finite points, as (x, y, z), a part at a time; the others stay nan."""
    p = np.asarray(points_zyx, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3:
        raise ValueError(f"expected (N, 3) array of points_zyx, got shape {p.shape}")
    out = np.full_like(p, np.nan)
    ok = np.flatnonzero(np.isfinite(p).all(axis=1))
    parts = [ok[a:a + _PART] for a in range(0, len(ok), _PART)]

    def one(k):
        out[k] = move(p[k, ::-1])[:, ::-1]
    if len(parts) < 2:
        for k in parts:
            one(k)
    else:                                              # numpy works outside Python's lock: threads share the parts
        with ThreadPoolExecutor(min(_THREADS, len(parts))) as pool:
            list(pool.map(one, parts))
    return out


def old_to_new(points_zyx, scroll: str) -> np.ndarray:
    """Move (N, 3) level-0 points in (z, y, x) from the original scan to the vctomo-pag1000 scan."""
    e = _prepared(scroll)

    def move(p):
        p = p.copy()
        p[:, 2] = _mended_z(p[:, 2], e)
        return _forward_xyz(p, e)
    return _by_parts(points_zyx, move)


def new_to_old(points_zyx, scroll: str) -> np.ndarray:
    """Move (N, 3) level-0 points in (z, y, x) from the vctomo-pag1000 scan back to the original scan.

    Closer than 0.8 voxel to the axis of an 8.64 um scan the source's model takes two places to one, and the way back
    may give the other (up to 2.3 voxels off, on PHerc0343P); no annotation lies there (the nearest is 11 voxels away)."""
    e = _prepared(scroll)
    m = e["new_to_old"]

    def move(q):
        p = q @ m[:, :3].T + m[:, 3]
        todo = np.arange(len(p))
        for n in range(_BACK_ROUNDS):                  # each round leaves a hundredth of the error or less ...
            diff = _forward_xyz(p[todo], e) - q[todo]
            far = np.abs(diff).max(axis=1) > _BACK_ERROR
            todo, diff = todo[far], diff[far]
            if not len(todo):
                break
            # ... but by the axis of the 8.64 um scans, where the step turns fast: shorter steps settle there
            p[todo] -= (1.0 if n < 8 else 0.5) * diff @ m[:, :3].T
        p[:, 2] = _unmended_z(p[:, 2], e)
        return p
    return _by_parts(points_zyx, move)


def transform_normals(normals_zyx, scroll: str, back: bool = False) -> np.ndarray:
    """Transport (N, 3) unit surface normals in (z, y, x) by the inverse-transpose of the linear part of the move
    (the source's matrix alone), re-normalised to unit length."""
    n = np.asarray(normals_zyx, dtype=np.float64)
    if n.ndim != 2 or n.shape[1] != 3:
        raise ValueError(f"expected (N, 3) array of normals_zyx, got shape {n.shape}")
    new_to_old_m = _prepared(scroll)["new_to_old"][:, :3]
    op = np.linalg.inv(new_to_old_m) if back else new_to_old_m
    out = np.full_like(n, np.nan)
    ok = np.isfinite(n).all(axis=1)
    n_xyz = n[ok, ::-1] @ op
    norm = np.linalg.norm(n_xyz, axis=1, keepdims=True)
    good = norm[:, 0] > 0.0
    n_unit = np.full_like(n_xyz, np.nan)
    n_unit[good] = n_xyz[good] / norm[good]
    out[ok] = n_unit[:, ::-1]
    return out


def _lists(lengths: np.ndarray, values: pa.Array, null=None) -> pa.Array:
    offsets = np.concatenate([[0], np.cumsum(np.asarray(lengths, np.int64))])
    if offsets[-1] > np.iinfo(np.int32).max:
        raise ValueError(f"{int(offsets[-1])} points in one column: transform fewer rows at a time")
    mask = None if null is None or not np.any(null) else np.concatenate([np.asarray(null, bool), [False]])
    return pa.ListArray.from_arrays(pa.array(offsets.astype(np.int32), pa.int32(), mask=mask), values)


def _unpack_triples(col: pa.ChunkedArray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Unpack list<fixed_size_list<float32, 3>> into (row_lengths, flat_points [M, 3], row_null_mask)."""
    arr = col.combine_chunks()
    null_rows = arr.is_null().to_numpy(zero_copy_only=False)
    n_p = pc.list_value_length(arr).fill_null(0).to_numpy(zero_copy_only=False).astype(np.int64)
    inner = arr.flatten()
    if len(inner) != int(n_p.sum()):
        # Degenerate Arrow list buffer where a null row still spans child values: fall back safely per row
        rows = arr.to_pylist()
        flat = []
        for r in rows:
            if not r:
                continue
            for pt in r:
                flat.append([np.nan, np.nan, np.nan] if pt is None else pt)
        vals = np.asarray(flat, dtype=np.float32).reshape(-1, 3)
        return n_p, vals, null_rows
    vals = inner.flatten().to_numpy(zero_copy_only=False).reshape(-1, 3)
    if inner.null_count:
        valid = inner.is_valid().to_numpy(zero_copy_only=False)
        if len(vals) == len(inner):
            vals = np.where(valid[:, None], vals, np.nan).astype(vals.dtype)
        else:
            full = np.full((len(inner), 3), np.nan, vals.dtype)
            full[valid] = vals
            vals = full
    return n_p, vals, null_rows


def _pack_triples(lengths: np.ndarray, vals: np.ndarray, null_rows: np.ndarray, typ: pa.DataType) -> pa.Array:
    pts = pa.FixedSizeListArray.from_arrays(pa.array(vals.astype(np.float32).reshape(-1), pa.float32()), 3)
    return _lists(lengths, pts, null_rows).cast(typ)


def _row_z_max(lengths: np.ndarray, pts_zyx: np.ndarray, null_rows: np.ndarray) -> np.ndarray:
    """Maximum z of every row (inf for empty, null, or non-finite rows — matches records._z_max)."""
    n_rows = len(lengths)
    out = np.full(n_rows, np.inf, dtype=np.float64)
    if n_rows == 0:
        return out
    ends = np.cumsum(lengths)
    starts = ends - lengths
    finite_pt = np.isfinite(pts_zyx).all(axis=1)
    z = pts_zyx[:, 0].astype(np.float64)
    for i in range(n_rows):
        if null_rows[i] or lengths[i] == 0:
            continue
        a, b = int(starts[i]), int(ends[i])
        if finite_pt[a:b].all():
            out[i] = float(z[a:b].max())
    return out


def _check_level_and_frame(table: pa.Table, want_vctomo: bool) -> None:
    meta = table.schema.metadata or {}
    if LEVEL_KEY in meta:
        raise ValueError("vctomo transforms are defined in level-0 voxels: convert before calling rescale()")
    frame = meta.get(VOLUME_FRAME_KEY)
    made_with = meta.get(VCTOMO_COMMIT_KEY)
    if not want_vctomo and made_with is not None and made_with != source()["commit"].encode():
        raise ValueError(
            f"these rows were moved with the transforms of vctomo-align {made_with.decode()[:8]}, this version holds "
            f"{source()['commit'][:8]}: load them again from the original files, or go back with the version that moved them")
    if want_vctomo and frame == b"vctomo":
        raise ValueError("table is already in vctomo-pag1000 coordinates")
    if not want_vctomo and frame == b"original":
        raise ValueError("table is already in original scan coordinates")


def _prize_flags_vec(cat: dict, scrolls_list, zones_list, lengths: np.ndarray, pts_zyx: np.ndarray,
                     null_rows: np.ndarray):
    """Vectorised equivalent of records.prize_flags(cat, table), avoiding .to_pylist() on millions of points."""
    zones = {z["id"]: z for z in cat["zones"]}
    n_rows = len(scrolls_list)
    ok = np.ones(n_rows, bool)
    why = [""] * n_rows
    has_gp = any(C.is_grand_prize(cat, s) for s in set(scrolls_list))
    z_max = _row_z_max(lengths, pts_zyx, null_rows) if has_gp else None
    guards = {s: (C.reserved_floor(cat, s), C.prize_guard_z(cat, s)) for s in set(scrolls_list) if s in cat["volumes"]}
    for i in range(n_rows):
        z = zones.get(zones_list[i])
        if z is None or z.get("reserved_model") != "no":
            ok[i] = False
            why[i] = ("unknown zone" if not z else
                      "a model behind the labels was trained on a reserved third (yes)" if z.get("reserved_model") == "yes"
                      else f"model behind the labels not cleared of the reserved thirds ({z.get('reserved_model')})")
            continue
        sc = scrolls_list[i]
        if sc not in cat["volumes"]:
            ok[i] = False
            why[i] = f"scroll {sc} not in the catalogue's volumes"
            continue
        fl, g = guards[sc]
        if g is not None and z_max[i] >= g:
            ok[i] = False
            why[i] = f"reaches the reserved top third of {sc} (z >= {fl}, guard {g})"
    return ok, why


def _transform_chunk(table: pa.Table, back: bool, cat: dict, supported: dict) -> pa.Table:
    scroll_col = table.column("scroll").to_pylist()
    vol_col = table.column("volume").to_pylist()
    zone_col = table.column("zone").to_pylist()
    target_key = "old_volume" if back else "new_volume"

    # Unpack points & normals once and transform per scroll in vectorised batches
    n_p, pts, p_null = _unpack_triples(table.column("points_zyx"))
    n_n, nrm, n_null = _unpack_triples(table.column("normals_zyx"))

    # Preserve official old-scan prize flags BEFORE moving points (never relax an old-scan block!)
    if not back:
        old_ok, old_why = _prize_flags_vec(cat, scroll_col, zone_col, n_p, pts, p_null)

    new_pts = np.empty_like(pts, dtype=np.float64)
    new_nrm = np.empty_like(nrm, dtype=np.float64)

    scroll_arr = np.asarray(scroll_col, dtype=object)
    pt_owner = np.repeat(scroll_arr, n_p)
    nrm_owner = np.repeat(scroll_arr, n_n)
    fn_pts = new_to_old if back else old_to_new
    for s in sorted(set(scroll_col)):
        pm = pt_owner == s
        if np.any(pm):
            new_pts[pm] = fn_pts(pts[pm], s)
        nm = nrm_owner == s
        if np.any(nm):
            new_nrm[nm] = transform_normals(nrm[nm], s, back=back)

    new_pts32 = new_pts.astype(np.float32)
    p_field = table.schema.field("points_zyx")
    n_field = table.schema.field("normals_zyx")
    out = table.set_column(table.column_names.index("points_zyx"), p_field, _pack_triples(n_p, new_pts32, p_null, p_field.type))
    out = out.set_column(out.column_names.index("normals_zyx"), n_field, _pack_triples(n_n, new_nrm, n_null, n_field.type))

    new_vols = [supported[s][target_key] for s in scroll_col]
    v_idx = out.column_names.index("volume")
    out = out.set_column(v_idx, out.schema.field("volume"), pa.array(new_vols, pa.string()))

    if not back:
        if SOURCE_VOLUME_COL in out.column_names:
            out = out.drop_columns([SOURCE_VOLUME_COL])
        out = out.append_column(SOURCE_VOLUME_COL, pa.array(vol_col, pa.string()))
        # Dual Grand Prize guard: row is prize_3d=True ONLY if it passes BOTH old guard AND new vctomo guard
        has_gp = any(C.is_grand_prize(cat, s) for s in set(scroll_col))
        z_new_max = _row_z_max(n_p, new_pts32, p_null) if has_gp else None
        ok = old_ok.copy()
        why = list(old_why)
        guards: Dict[str, Tuple[Optional[int], Optional[int], str]] = {}
        for s in set(scroll_col):
            guards[s] = (reserved_floor(cat, s), prize_guard_z(cat, s), supported[s]["new_volume"])
        for i, s in enumerate(scroll_col):
            if not ok[i]:
                continue
            fl, gd, nv = guards[s]
            if gd is not None and z_new_max[i] >= gd:
                ok[i] = False
                why[i] = f"reaches the reserved top third of {s} on vctomo volume {nv} (z >= {fl}, guard {gd})"
        out = out.set_column(out.column_names.index("prize_3d"), out.schema.field("prize_3d"), pa.array(ok, pa.bool_()))
        out = out.set_column(
            out.column_names.index("prize_3d_reason"), out.schema.field("prize_3d_reason"), pa.array(why, pa.string())
        )
    else:
        if SOURCE_VOLUME_COL in out.column_names:
            out = out.drop_columns([SOURCE_VOLUME_COL])
        ok, why = _prize_flags_vec(cat, scroll_col, zone_col, n_p, new_pts32, p_null)
        out = out.set_column(out.column_names.index("prize_3d"), out.schema.field("prize_3d"), pa.array(ok, pa.bool_()))
        out = out.set_column(
            out.column_names.index("prize_3d_reason"), out.schema.field("prize_3d_reason"), pa.array(why, pa.string())
        )
    return out


def _transform_table(table: pa.Table, back: bool, cat: Optional[dict]) -> pa.Table:
    _check_level_and_frame(table, want_vctomo=not back)
    cat = C.load() if cat is None else cat
    meta = dict(table.schema.metadata or {})

    if table.num_rows == 0:
        if not back:
            if SOURCE_VOLUME_COL not in table.column_names:
                table = table.append_column(SOURCE_VOLUME_COL, pa.array([], pa.string()))
            meta[VOLUME_FRAME_KEY] = b"vctomo"
            meta[VCTOMO_COMMIT_KEY] = source()["commit"].encode()
        else:
            if SOURCE_VOLUME_COL in table.column_names:
                table = table.drop_columns([SOURCE_VOLUME_COL])
            meta.pop(VOLUME_FRAME_KEY, None)
            meta.pop(VCTOMO_COMMIT_KEY, None)
        return table.replace_schema_metadata(meta)

    # Validate every (scroll, volume) pair strictly up front before touching any coordinate
    supported = _data()["scrolls"]
    scroll_col = table.column("scroll").to_pylist()
    vol_col = table.column("volume").to_pylist()
    bad_scrolls = sorted({s for s in scroll_col if s not in supported})
    if bad_scrolls:
        raise ValueError(
            f"scroll(s) {bad_scrolls} have no 2026-12-23 vctomo-pag1000 transform; "
            f"available scrolls: {list(sorted(supported))}"
        )
    expected_key = "new_volume" if back else "old_volume"
    for s, v in sorted(set(zip(scroll_col, vol_col))):
        want = supported[s][expected_key]
        if v != want:
            direction = "vctomo-pag1000" if back else "original starting"
            raise ValueError(
                f"{s}: row volume is {v!r}, but the vctomo transform requires {direction} volume {want!r}"
            )
    del scroll_col, vol_col

    if table.num_rows <= _CHUNK_ROWS:
        out = _transform_chunk(table, back, cat, supported)
    else:
        pieces = [
            _transform_chunk(table.slice(off, min(_CHUNK_ROWS, table.num_rows - off)), back, cat, supported)
            for off in range(0, table.num_rows, _CHUNK_ROWS)
        ]
        out = pa.concat_tables(pieces)

    if not back:
        meta[VOLUME_FRAME_KEY] = b"vctomo"
        meta[VCTOMO_COMMIT_KEY] = source()["commit"].encode()
    else:
        meta.pop(VOLUME_FRAME_KEY, None)
        meta.pop(VCTOMO_COMMIT_KEY, None)
    return out.replace_schema_metadata(meta)


def to_vctomo(table: pa.Table, cat: Optional[dict] = None) -> pa.Table:
    """Move a HercuLabels 3D rows table from the original prize scans onto the 2026-12-23 vctomo-pag1000 scans.

    Every row's `scroll` must be one of the 8 scrolls with a vctomo-pag1000 reconstruction, and its `volume` must
    match the exact starting scan of its transform (else ValueError; no row is dropped). `volume` is updated to the
    new scan id, `source_volume` records the original scan id, `normals_zyx` are transported and re-normalised, and
    `prize_3d` enforces both the official old-scan reserved top third and the new-scan reserved top third."""
    return _transform_table(table, back=False, cat=cat)


def from_vctomo(table: pa.Table, cat: Optional[dict] = None) -> pa.Table:
    """Move a HercuLabels 3D rows table from the 2026-12-23 vctomo-pag1000 scans back onto the original prize scans."""
    return _transform_table(table, back=True, cat=cat)
