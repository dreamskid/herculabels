"""Roll depth: where a point sits between a roll's axis (0) and its outer outline (1).

The dataset holds, per scroll, a coarse description of the scan (`atlas/<scroll>.meta.json`, the files the viewer's
Explore 3D tab reads): the roll's axis as a line through the heights, and the roll's outer outline at some heights.
A point's roll depth is its distance to the axis, over the distance from the axis to the outline in the same
direction. A roll crushed evenly is an affine image of a round one, and this ratio does not change under such a map.

It is a coarse stand-in for the winding number: it orders the sheets of a roll from the core outwards, and it counts
no winding. On a roll crushed unevenly one winding spans a range of values. A point outside the nearest outline reads
above 1. The viewer shows the same measure, per cent, as "Roll depth".
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import numpy as np

from . import catalogue as C

COLUMN = "roll_depth"
_POINTS_AT_ONCE = 20_000        # bounds the memory of the crossing of points with outline edges


def scan_of(path: str) -> Optional[str]:
    """The scan setting a data path lies in, by its resolution folder ("prize_9.36um", "prize_8.64um",
    "fine_2.4um", "low_kev_7.91um": the names an atlas description carries as `series`); None without one."""
    for part in path.split("/")[:3]:
        if part in C.SERIES:
            return C.PARTS.get(part) or C.SERIES[part]
    return None


def frame_of(meta: dict) -> dict:
    """What a roll depth is measured against, from one atlas description: the axis as rows (z, y, x) and the outlines
    as (z, rows (y, x)), in the voxels of the coarse scan (`scale` level-0 voxels each)."""
    axis = np.asarray(meta.get("umbilicus_l5") or [], np.float64).reshape(-1, 3)
    if len(axis) > 1 and np.any(np.diff(axis[:, 0]) < 0):
        raise ValueError(f"{meta.get('scroll')}: the heights of the roll's axis do not run upwards")
    rings = [(float(z), np.asarray(flat, np.float64).reshape(-1, 2)) for z, flat in (meta.get("shell_rings") or [])]
    if any(b[0] < a[0] for a, b in zip(rings, rings[1:])):
        raise ValueError(f"{meta.get('scroll')}: the heights of the roll's outlines do not run upwards")
    return {"scroll": meta.get("scroll"), "series": meta.get("series"), "scale": float(meta.get("scale") or 32),
            "axis": axis, "rings": rings}


def atlas_dir(root) -> Path:
    """The atlas folder of a copy of the data; a copy without it is a FileNotFoundError naming what to fetch."""
    atlas = Path(root) / "atlas"
    if not atlas.is_dir():
        raise FileNotFoundError(
            f"{atlas}: the roll depth is read on the atlas, which is not in this copy of the data. Fetch its "
            f"descriptions with: huggingface-cli download Dreamskid/herculabels --repo-type dataset "
            f"--local-dir {root} --include \"atlas/*.meta.json\"")
    return atlas


def frame(root, scroll: str) -> Optional[dict]:
    """The frame of one scroll from a copy of the data (`atlas/<scroll>.meta.json`); None for a scroll the atlas does
    not describe. A copy without the atlas is a FileNotFoundError naming what to fetch."""
    path = atlas_dir(root) / f"{scroll}.meta.json"
    if not path.is_file():
        return None
    return frame_of(json.loads(path.read_text()))


def _axis_at(axis: np.ndarray, z: np.ndarray):
    """The axis (y, x) at each height: straight between two described heights, the end values beyond them."""
    zs = axis[:, 0]
    i = np.searchsorted(zs, z, side="left")
    hi = np.clip(i, 0, len(zs) - 1)
    lo = np.clip(i - 1, 0, len(zs) - 1)
    span = zs[hi] - zs[lo]
    t = np.where(span > 0, (z - zs[lo]) / np.where(span > 0, span, 1.0), 0.0)
    t = np.where((i == 0) | (i == len(zs)), 0.0, t)
    lo = np.where(i == 0, 0, lo)
    return axis[lo, 1] + t * (axis[hi, 1] - axis[lo, 1]), axis[lo, 2] + t * (axis[hi, 2] - axis[lo, 2])


def _inside(y: float, x: float, ring: np.ndarray) -> bool:
    if len(ring) < 3:
        return False
    yi, xi = ring[:, 0], ring[:, 1]
    yj, xj = np.roll(yi, 1), np.roll(xi, 1)
    cross = (yi > y) != (yj > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        left = x < xi + (xj - xi) * (y - yi) / (yj - yi)
    return bool(np.count_nonzero(cross & left) % 2)


def _edge_distance(ay: float, ax: float, dy: np.ndarray, dx: np.ndarray, ring: np.ndarray) -> np.ndarray:
    """From (ay, ax) along each unit direction: the farthest crossing with the closed outline, the roll's outer face;
    not a number where the direction crosses nothing."""
    py, px = ring[:, 0] - ay, ring[:, 1] - ax
    ey, ex = np.roll(ring[:, 0], -1) - ring[:, 0], np.roll(ring[:, 1], -1) - ring[:, 1]
    den = dy[:, None] * ex[None, :] - dx[:, None] * ey[None, :]
    ok = np.abs(den) >= 1e-12
    den = np.where(ok, den, 1.0)
    t = (py * ex - px * ey)[None, :] / den
    s = (py[None, :] * dx[:, None] - px[None, :] * dy[:, None]) / den
    t = np.where(ok & (t > 0) & (s >= 0) & (s <= 1), t, -np.inf)
    best = t.max(axis=1)
    return np.where(np.isfinite(best), best, np.nan)


def depth(points_zyx, fr: dict) -> np.ndarray:
    """The roll depth of each point (rows z, y, x in level-0 voxels of the frame's scan): 0 on the axis, 1 on the
    outer outline; not a number for a point that is not finite, and where the roll has no outline or the axis lies
    outside it. The outline is the nearest one in height (the lower on a tie), read around the axis at ITS height."""
    pts = np.asarray(points_zyx).reshape(-1, 3)
    out = np.full(len(pts), np.nan)
    axis, rings = fr["axis"], fr["rings"]
    if not len(pts) or not len(axis) or not rings:
        return out
    ring_z = np.array([z for z, _ in rings])
    # per outline, once: the axis at its height, and whether the axis lies inside it (no measure otherwise)
    around = []
    for rz, ring in rings:
        ay, ax = (float(v[0]) for v in _axis_at(axis, np.array([rz])))
        around.append((ay, ax, _inside(ay, ax, ring)))
    for a in range(0, len(pts), _POINTS_AT_ONCE):
        sl = slice(a, a + _POINTS_AT_ONCE)
        p = np.asarray(pts[sl], np.float64) / fr["scale"]        # a block at a time: never a second copy of a file
        fin = np.isfinite(p).all(axis=1)
        z, y, x = p[:, 0], p[:, 1], p[:, 2]
        zf = np.where(fin, z, ring_z[0])
        cy, cx = _axis_at(axis, zf)
        nearest = np.abs(ring_z[None, :] - zf[:, None]).argmin(axis=1)
        vy, vx = y - cy, x - cx
        r = np.hypot(vy, vx)
        got = np.full(len(z), np.nan)
        for k in np.unique(nearest[fin]):
            ay, ax, inside = around[k]
            if not inside:
                continue                                         # these points keep « not a number »
            ring = rings[k][1]
            m = fin & (nearest == k)
            rr = r[m]
            away = rr > 0
            safe = np.where(away, rr, 1.0)
            edge = _edge_distance(ay, ax, vy[m] / safe, vx[m] / safe, ring)
            got[m] = np.where(away, rr / edge, 0.0)
        out[sl] = got
    return out


def row_medians(lengths, values) -> np.ndarray:
    """Per row (its number of points in `lengths`, its points' values in a row after one another): the median of the
    values that are numbers; not a number for a row with none."""
    lengths = np.asarray(lengths, np.int64)
    values = np.asarray(values, np.float64)
    out = np.full(len(lengths), np.nan)
    row = np.repeat(np.arange(len(lengths)), lengths)
    keep = np.isfinite(values)
    row, v = row[keep], values[keep]
    if not len(v):
        return out
    order = np.lexsort((v, row))
    row, v = row[order], v[order]
    counts = np.bincount(row, minlength=len(lengths))
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    has = counts > 0
    out[has] = 0.5 * (v[starts[has] + (counts[has] - 1) // 2] + v[starts[has] + counts[has] // 2])
    return out
