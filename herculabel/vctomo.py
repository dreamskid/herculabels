"""Move 3D annotations between the original 8.64 / 9.36 um prize scans and the 2026-12-23 vctomo-pag1000 scans.

Transforms are taken from AndreasHad04/vctomo-align (MIT licence, Copyright (c) 2026 Andreas Hadjinicolaou; exact
commit recorded in vctomo_transforms.json). This module applies the full `fit.fine` model from `align.py` (missing
slices, spiral correction on the 8.64 um scans, affine old_to_new, and cubic warp where present), never the affine
matrix alone.

Coordinate order: HercuLabels stores `points_zyx` and `normals_zyx` in (z, y, x) order, whereas vctomo-align operates
in (x, y, z); axes are converted at the boundary. Surface normals are transported by the inverse-transpose of the
linear part `old_to_new[:3, :3]` and re-normalised to unit length (omitting the cubic term changes normals by
median <= 0.012 deg, max 0.086 deg across the six cubic scrolls; omitting the 8.64 um spiral slope changes them by
median 0.03 to 0.07 deg, 99th percentile <= 0.29 deg, and up to 1.7 deg finite-difference / 2.6 deg analytical near
the scroll axis on PHerc0343P).
"""
from __future__ import annotations

import json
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

_CACHE: Optional[dict] = None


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
    """Transform record for one scroll; ValueError when the scroll has no vctomo-pag1000 scan."""
    sc = _data()["scrolls"]
    if scroll not in sc:
        raise ValueError(
            f"{scroll} has no 2026-12-23 vctomo-pag1000 reconstruction; "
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


def _spiral_shift(x: np.ndarray, y: np.ndarray, z: np.ndarray, e: dict) -> np.ndarray:
    s = e["spiral"]
    turn = (
        np.arctan2(y - e["centre"][1], x - e["centre"][0]) / (2.0 * np.pi)
        - z / s["period"]
        - s["phase"]
    ) % 1.0
    fall = s["fall"]
    return s["height"] * (np.where(turn < 1.0 - fall, turn / (1.0 - fall), (1.0 - turn) / fall) - 0.5)


def _mended_z(x: np.ndarray, y: np.ndarray, z: np.ndarray, e: dict) -> np.ndarray:
    out = z.astype(np.float64, copy=True)
    for first in e.get("missing_slices", ()):
        out += np.clip(z - first + 1.0, 0.0, 1.0)
    if "spiral" in e:
        out += _spiral_shift(x, y, z, e)
    return out


def _mended_xyz(p_xyz: np.ndarray, e: dict) -> np.ndarray:
    a = np.array(p_xyz, dtype=np.float64, copy=True)
    a[:, 2] = _mended_z(a[:, 0], a[:, 1], a[:, 2], e)
    return a


def _cubic_basis(p_xyz: np.ndarray, centre) -> np.ndarray:
    x = (p_xyz[:, 0] - centre[0]) / 4000.0
    y = (p_xyz[:, 1] - centre[1]) / 4000.0
    return np.stack([x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3], axis=1)


def _smooth_forward_xyz(a_xyz: np.ndarray, e: dict) -> np.ndarray:
    m = np.asarray(e["old_to_new"], dtype=np.float64)
    q = a_xyz @ m[:, :3].T + m[:, 3]
    if "cubic" in e:
        q = q + _cubic_basis(a_xyz, e["centre"]) @ np.asarray(e["cubic"], dtype=np.float64).T
    return q


def _invert_mended_z(x: np.ndarray, y: np.ndarray, a_z: np.ndarray, e: dict) -> np.ndarray:
    """Exact inverse of z -> _mended_z(x, y, z, e) to < 1e-11 voxels everywhere, including inside
    (first - 1, first) of missing slices where a slope-1 fixed point oscillates."""
    ms = list(e.get("missing_slices", ()))
    has_spiral = "spiral" in e
    z = a_z.astype(np.float64, copy=True)
    # Initial guess: exact piecewise-linear inverse for missing slices alone (handles all jumps cleanly)
    if ms:
        offset = 0.0
        z_init = a_z.copy()
        for first in sorted(ms):
            lo_a = (first - 1.0) + offset
            hi_a = (first + 1.0) + offset
            in_ramp = (a_z > lo_a) & (a_z < hi_a)
            above = a_z >= hi_a
            z_init = np.where(in_ramp, (first - 1.0) + 0.5 * (a_z - lo_a), z_init)
            z_init = np.where(above, a_z - (offset + 1.0), z_init)
            offset += 1.0
        z = z_init
    if not has_spiral and ms:
        # Exact in one shot when only missing slices are present; refine once for float safety
        res = _mended_z(x, y, z, e) - a_z
        if np.abs(res).max(initial=0.0) <= 1e-11:
            return z
    # Piecewise-slope Newton + bracketed bisection fallback for any point near a kink
    for _ in range(8):
        res = _mended_z(x, y, z, e) - a_z
        if np.abs(res).max(initial=0.0) <= 1e-11:
            break
        slope = np.ones_like(z)
        for first in ms:
            slope += ((z > first - 1.0) & (z < first)).astype(np.float64)
        z -= res / slope
    res = _mended_z(x, y, z, e) - a_z
    bad = np.abs(res) > 1e-10
    if np.any(bad):
        max_shift = float(len(ms)) + (float(e["spiral"]["height"]) if has_spiral else 0.0) + 2.0
        xb, yb, target = x[bad], y[bad], a_z[bad]
        lo = target - max_shift
        hi = target + max_shift
        for _ in range(48):
            mid = 0.5 * (lo + hi)
            go_right = _mended_z(xb, yb, mid, e) < target
            lo = np.where(go_right, mid, lo)
            hi = np.where(go_right, hi, mid)
        z[bad] = 0.5 * (lo + hi)
    return z


def old_to_new(points_zyx, scroll: str) -> np.ndarray:
    """Move (N, 3) level-0 points in (z, y, x) from the original scan to the vctomo-pag1000 scan."""
    e = info(scroll)["fine"]
    p = np.asarray(points_zyx, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3:
        raise ValueError(f"expected (N, 3) array of points_zyx, got shape {p.shape}")
    if len(p) == 0:
        return p.copy()
    ok = np.isfinite(p).all(axis=1)
    out = np.full_like(p, np.nan)
    if np.any(ok):
        p_xyz = p[ok, ::-1]
        a_xyz = _mended_xyz(p_xyz, e)
        q_xyz = _smooth_forward_xyz(a_xyz, e)
        out[ok] = q_xyz[:, ::-1]
    return out


def new_to_old(points_zyx, scroll: str) -> np.ndarray:
    """Move (N, 3) level-0 points in (z, y, x) from the vctomo-pag1000 scan back to the original scan."""
    e = info(scroll)["fine"]
    p = np.asarray(points_zyx, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3:
        raise ValueError(f"expected (N, 3) array of points_zyx, got shape {p.shape}")
    if len(p) == 0:
        return p.copy()
    ok = np.isfinite(p).all(axis=1)
    out = np.full_like(p, np.nan)
    if np.any(ok):
        q_xyz = p[ok, ::-1]
        m = np.asarray(e["old_to_new"], dtype=np.float64)
        m_inv = np.linalg.inv(m[:, :3])
        a_xyz = (q_xyz - m[:, 3]) @ m_inv.T
        if "cubic" in e:
            for _ in range(8):
                diff = _smooth_forward_xyz(a_xyz, e) - q_xyz
                a_xyz -= diff @ m_inv.T
                if np.abs(diff).max(initial=0.0) <= 1e-11:
                    break
        p_xyz = a_xyz.copy()
        p_xyz[:, 2] = _invert_mended_z(a_xyz[:, 0], a_xyz[:, 1], a_xyz[:, 2], e)
        out[ok] = p_xyz[:, ::-1]
    return out


def transform_normals(normals_zyx, scroll: str, back: bool = False) -> np.ndarray:
    """Transport (N, 3) unit surface normals in (z, y, x) by the inverse-transpose of the linear part
    `old_to_new[:3, :3]` (re-normalised to unit length)."""
    e = info(scroll)["fine"]
    n = np.asarray(normals_zyx, dtype=np.float64)
    if n.ndim != 2 or n.shape[1] != 3:
        raise ValueError(f"expected (N, 3) array of normals_zyx, got shape {n.shape}")
    if len(n) == 0:
        return n.copy()
    ok = np.isfinite(n).all(axis=1)
    out = np.full_like(n, np.nan)
    if np.any(ok):
        m = np.asarray(e["old_to_new"], dtype=np.float64)[:, :3]
        op = m if back else np.linalg.inv(m)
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
            why[i] = (f"model behind the labels not cleared of the reserved thirds ({z.get('reserved_model')})" if z
                      else "unknown zone")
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
