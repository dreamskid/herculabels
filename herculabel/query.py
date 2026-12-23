"""Load rows from a HercuLabels data folder (the Hugging Face dataset, or a copy of it) with the user's own choices."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, Optional

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from . import catalogue as C
from . import letters as LT
from . import modes as M
from . import versions as V
from .records import SCHEMA, STOS_COLUMNS


MODEL_MAP_KINDS = ("team_model_map",)


def files(root, cat: Optional[dict] = None, scroll: Optional[str] = None, zones: Optional[Iterable[str]] = None,
          exclude_held_out: bool = False, exclude_overlapping: Optional[Iterable[str]] = None,
          min_overlap_share: float = 0.0, series=C.DEFAULT_SERIES, include_cautioned: bool = False,
          named: Optional[Iterable[str]] = None, include_model_maps: bool = False) -> list:
    """The file entries of the catalogue that pass the choices. include_cautioned: also the zones whose author advises
    against their use (`author_caution` in the catalogue; see `cautions`); without it such a zone is read only when
    `zones` names it (`named`: the zones the caller named, when `zones` was narrowed by another rule).
    include_model_maps: also the team's model maps (zones of kind "team_model_map": ink and blank placed by a program
    from a released ink map, no person drew them), left out by default and read when this is True or when `zones`
    names them. exclude_held_out: drop zones someone holds out of their
    training (`held_out_by`) or that are the organisers' validation part (`team_split`). exclude_overlapping: drop files
    lying on the papyrus of these zones (a share of points within 4 voxels above `min_overlap_share`). series: the
    physical series read ("prize_9um", the 8.64 um and 9.36 um scans together, by default; "fine_2.4um", "low_kev_7.91um", a list,
    or "all"), or one scan setting of the prize series alone ("prize_8.64um", 116 keV; "prize_9.36um", 113 keV); a
    scroll or zone asked that lies only in another series or setting is a ValueError naming it."""
    cat = cat or C.load(root)
    want = C.series_set(series)
    zones = set(zones) if zones is not None else None
    named = zones if named is None else set(named)      # what the caller named: only that can be "asked" of a series
    if scroll or named:
        asked = [f for f in cat["files"] if (not scroll or C.zone(cat, f["zone"])["scroll"] == scroll)
                 and (not named or f["zone"] in named)]
        other = sorted({C.file_label(cat, f, want) for f in asked if not C.file_in(cat, f, want)})
        if asked and not any(C.file_in(cat, f, want) for f in asked):
            raise ValueError(f"{scroll or sorted(named)} lies in series {other}: pass series={other[0]!r} "
                             "(or series='all')")
        if other and named:                             # some asked zones in the series, others not: never drop silently
            off = sorted({f["zone"] for f in asked if not C.file_in(cat, f, want)})
            raise ValueError(f"zones {off} lie in series {other}, the others in {sorted(want)}: ask them apart, or "
                             "pass series='all'")
    zmap = {z["id"]: z for z in cat["zones"]}
    avoid = set(exclude_overlapping or [])
    out = []
    for f in cat["files"]:
        z = zmap[f["zone"]]
        if not C.file_in(cat, f, want):
            continue
        if scroll and z["scroll"] != scroll:
            continue
        if zones is not None and f["zone"] not in zones:
            continue
        if z.get("author_caution") and not include_cautioned and f["zone"] not in (named or ()):
            continue
        if z.get("kind") in MODEL_MAP_KINDS and not include_model_maps and f["zone"] not in (named or ()):
            continue
        if exclude_held_out and (z.get("held_out_by") or z.get("team_split") == "validation"):
            continue
        if avoid and any(o["zone"] in avoid and o["share_of_points_within_4vx"] > min_overlap_share
                         for o in (f.get("overlaps") if isinstance(f.get("overlaps"), list) else [])):
            continue
        out.append(f)
    return out


def cautions(root, cat: Optional[dict] = None) -> Dict[str, str]:
    """Zone id -> what its author says against using it (`author_caution`): the zones `load` leaves out by default."""
    cat = cat or C.load(root)
    return {z["id"]: z["author_caution"] for z in cat["zones"] if z.get("author_caution")}


def load(root, scroll: Optional[str] = None, zones: Optional[Iterable[str]] = None,
         categories: Optional[Iterable[str]] = None, prize_3d: Optional[bool] = None, exclude_held_out: bool = False,
         exclude_overlapping: Optional[Iterable[str]] = None, min_overlap_share: float = 0.0,
         documented_only: bool = False, one_per_place: bool = False,
         prefer: Optional[Iterable[str]] = None, versions: Optional[Dict[str, int]] = None,
         series=C.DEFAULT_SERIES, include_cautioned: bool = False, include_model_maps: bool = False,
         modes: Optional[Iterable[str]] = None) -> pa.Table:
    """Rows of the chosen files, filtered by category and by the 3D-prize flag (None: both). include_cautioned: also
    the zones whose author advises against their use (`author_caution`, see `cautions`); they are left out unless this
    is set or `zones` names them. include_model_maps: also the team's model maps (see `files`); they are read too when
    `zones` names them or `categories` asks "model_labels". documented_only: keep only
    zones whose clean model chain is documented (reserved_model_basis "documented"), not inferred. one_per_place: where
    several sources annotate the same papyrus, keep one (the zones in `prefer` first; see `one_per_place`).
    versions: annotation id -> version to read (the latest elsewhere); every row carries `annotation`,
    `annotation_version` and `geometry_version` (see `versions_read`), and `source_file` (the catalogue path; for an
    earlier version read by a pin, the path it had when it was current) and `source_row` (its row in that file), the
    keys of the per-point sidecars (`with_geometry`). modes: keep only the
    rows of these trust modes (`with_mode`: sure_human, sure_model, not_sure, junk) among what the other choices
    loaded, with their `mode` and `mode_basis` columns; a mode opens nothing by itself (a model map still has to be
    asked for)."""
    root = Path(root)
    cat = C.load(root)
    if modes is not None:
        modes = list(modes)
        unknown = [m for m in modes if m not in M.MODES]
        if unknown:
            raise ValueError(f"unknown mode(s) {unknown}; one of {list(M.MODES)}")
    named = set(zones) if zones is not None else set()      # what the caller named, before any other rule narrows it
    if documented_only:
        ok = {z["id"] for z in cat["zones"] if (z.get("reserved_model_basis") or C.basis(z)) == "documented"}
        zones = ok if zones is None else set(zones) & ok
    vs = V.load(root)
    aid_of = V.ids(cat)
    pins = dict(versions or {})
    for aid, n in pins.items():
        V.entry(vs, aid, n)                              # KeyError for an unknown annotation or version
    tables = []
    maps = include_model_maps or (categories is not None and "model_labels" in set(categories))
    map_zones = {z["id"] for z in cat["zones"] if z.get("kind") in MODEL_MAP_KINDS}
    for f in files(root, cat, scroll, zones, exclude_held_out, exclude_overlapping, min_overlap_share, series,
                   include_cautioned, named, maps):
        aid = aid_of[f["path"]]
        e = V.entry(vs, aid, pins.get(aid))
        rows_path = root / e["files"]["rows"]["path"]
        if not rows_path.exists() and e["files"]["rows"]["path"].startswith("versions/"):
            raise FileNotFoundError(
                f"{rows_path}: earlier versions are not in this copy of the data (the documented download leaves "
                f"versions/ out). Fetch this annotation's with: huggingface-cli download Dreamskid/herculabels "
                f"--repo-type dataset --local-dir {root} --include \"versions/{aid}/*\"")
        if not rows_path.exists() and f["zone"] in map_zones:
            raise FileNotFoundError(
                f"{rows_path}: the model maps are not in this copy of the data (the documented download leaves them "
                f"out). Fetch them with: huggingface-cli download Dreamskid/herculabels --repo-type dataset "
                f"--local-dir {root} --include \"*{f['zone']}*\"")
        x = pq.read_table(rows_path).select(SCHEMA.names).cast(SCHEMA)
        x = x.append_column("source_row", pa.array(range(x.num_rows), pa.int32()))
        n = x.num_rows
        src = e["files"]["rows"]["path"]                 # an earlier version: the path it had when it was current
        src = src.split("/", 3)[3] if src.startswith("versions/") else f["path"]
        x = x.append_column("source_file", pa.array([src] * n, pa.string()))
        x = x.append_column("annotation", pa.array([aid] * n, pa.string()))
        x = x.append_column("annotation_version", pa.array([e["version"]] * n, pa.int32()))
        x = x.append_column("geometry_version", pa.array([e.get("geometry_version")] * n, pa.int32()))
        tables.append(x)
    t = pa.concat_tables(tables) if tables else _with_version_columns(SCHEMA.empty_table())
    if categories is not None:
        t = t.filter(pc.is_in(t.column("category"), pa.array(list(categories), pa.string())))
    if prize_3d is not None:
        t = t.filter(pc.equal(t.column("prize_3d"), prize_3d))
    if modes is not None:                                # before one_per_place: a row of another mode never takes
        t = with_mode(root, t, cat)                      # the place of one that was asked for
        t = t.filter(pc.is_in(t.column("mode"), pa.array(modes, pa.string())))
    if one_per_place:
        t = _keep_one_per_place(t, prefer, cat=cat)
    return t


def _with_version_columns(t: pa.Table) -> pa.Table:
    for name, typ in (("source_row", pa.int32()), ("source_file", pa.string()), ("annotation", pa.string()),
                      ("annotation_version", pa.int32()), ("geometry_version", pa.int32())):
        t = t.append_column(name, pa.array([], typ))
    return t


GEOMETRY_COLUMNS = ("face_offset", "face_basis", "packing")


def with_geometry(root, table: pa.Table, columns: Iterable[str] = GEOMETRY_COLUMNS) -> pa.Table:
    """The loaded rows with per-point sheet geometry appended: one list column per name in `columns` (any column of
    `geometry/<path>.geometry.parquet`, e.g. face_offset, face_basis, packing, written_face), aligned with
    points_zyx; null where the annotation version read has no geometry or the point was not measured (rows without
    normals). Joined on (source_row, k) in the geometry file of the version each row was read at."""
    import numpy as np
    if LEVEL_KEY in (table.schema.metadata or {}):
        raise ValueError("the geometry files are in level-0 voxels: call with_geometry before rescale")
    root = Path(root)
    vs = V.load(root)
    columns = list(columns)
    vals = {c: [None] * table.num_rows for c in columns}
    types = {c: pa.float32() for c in columns}
    groups: Dict[tuple, list] = {}
    for i, key in enumerate(zip(table.column("annotation").to_pylist(), table.column("annotation_version").to_pylist())):
        groups.setdefault(key, []).append(i)
    rows_of = table.column("source_row").to_pylist()
    pts = table.column("points_zyx").to_pylist()
    for (aid, ver), idx in groups.items():
        g = V.entry(vs, aid, ver)["files"].get("geometry")
        if not g:
            continue
        geo = pq.read_table(root / g["path"], columns=["row", "point"] + columns)
        types.update({c: geo.schema.field(c).type for c in columns})
        keys = geo.column("row").to_numpy().astype(np.int64) * (1 << 32) + geo.column("point").to_numpy()
        order = np.argsort(keys)
        keys = keys[order]
        cols = {c: geo.column(c).to_numpy(zero_copy_only=False)[order] for c in columns}
        for i in idx:
            want = rows_of[i] * (1 << 32) + np.arange(len(pts[i]), dtype=np.int64)
            pos = np.clip(np.searchsorted(keys, want), 0, max(len(keys) - 1, 0))
            hit = (keys[pos] == want) if len(keys) else np.zeros(len(want), bool)
            for c in columns:
                v = cols[c][pos] if len(keys) else np.zeros(len(want))
                vals[c][i] = [(x.item() if hasattr(x, "item") else x) if h else None for x, h in zip(v, hit)]
    out = table
    for c in columns:
        out = out.append_column(c, pa.array(vals[c], pa.list_(types[c])))
    return out


CHECKS = "checks/hand_checks.parquet"


def checks(root) -> Optional[pa.Table]:
    """The rows of the model maps that a person's labels of the same segment judged (`checks/hand_checks.parquet`), or
    None where the data root holds no such table: one line per judged row, keyed by `annotation`,
    `annotation_version` and `source_row`, with `verdict` (confirmed, contradicted), `by` (the person's annotations
    that judged it) and the counts of points behind the verdict. The rule is in the file's metadata
    (`herculabel_check_rule`)."""
    p = Path(root) / CHECKS
    return pq.read_table(p) if p.exists() else None


def with_mode(root, table: pa.Table, cat: Optional[dict] = None) -> pa.Table:
    """The loaded rows with their trust mode appended (`mode`: sure_human, sure_model, not_sure or junk; null where
    nobody claimed ink or blank) and the fact it rests on (`mode_basis`). Derived here from the row's category and its
    zone's `author_caution` (see `modes`); a row of a model that nobody had checked takes the verdict of a person's
    labels where `checks` holds one for that very version of the row. Nothing is stored in the rows files."""
    cat = cat or C.load(root)
    cautioned = {z["id"] for z in cat["zones"] if z.get("author_caution")}
    got = [M.of(c, z in cautioned) for c, z in zip(table.column("category").to_pylist(), table.column("zone").to_pylist())]
    ck = checks(root)
    if ck is not None and ck.num_rows and "annotation" in table.column_names:
        judged = {k: (v, by) for k, v, by in zip(
            zip(ck.column("annotation").to_pylist(), ck.column("annotation_version").to_pylist(),
                ck.column("source_row").to_pylist()),
            ck.column("verdict").to_pylist(), ck.column("by").to_pylist())}
        keys = zip(table.column("annotation").to_pylist(), table.column("annotation_version").to_pylist(),
                   table.column("source_row").to_pylist())
        for i, k in enumerate(keys):
            if got[i][0] == "not_sure" and got[i] != M.CAUTIONED and k in judged:
                verdict, by = judged[k]
                mode, basis = M.CHECKED[verdict]
                got[i] = (mode, f"{basis} ({', '.join(by)})")
    for name in ("mode", "mode_basis"):
        if name in table.column_names:
            table = table.drop_columns([name])
    return (table.append_column("mode", pa.array([g[0] for g in got], pa.string()))
            .append_column("mode_basis", pa.array([g[1] for g in got], pa.string())))


def mode_counts(root, table: pa.Table, cat: Optional[dict] = None) -> Dict[str, int]:
    """Mode -> number of rows of the loaded table (every mode listed, zero included; rows with no mode left out)."""
    t = table if "mode" in table.column_names else with_mode(root, table, cat)
    got = t.column("mode").to_pylist()
    return {m: sum(1 for g in got if g == m) for m in M.MODES}


def with_scores(root, table: pa.Table) -> pa.Table:
    """The loaded rows with the model's own score of every point appended (`score`: a list of 0-255 values aligned with
    points_zyx), for the rows of a model map (`scores/<rows path>.scores.parquet`, joined on source_row in the scores
    file of the version each row was read at); null for every other row (a hand label carries no score)."""
    root = Path(root)
    vs = V.load(root)
    vals = [None] * table.num_rows
    groups: Dict[tuple, list] = {}
    for i, key in enumerate(zip(table.column("annotation").to_pylist(), table.column("annotation_version").to_pylist())):
        groups.setdefault(key, []).append(i)
    rows_of = table.column("source_row").to_pylist()
    n_pts = pc.list_value_length(table.column("points_zyx")).to_pylist()
    for (aid, ver), idx in groups.items():
        s = V.entry(vs, aid, ver)["files"].get("scores")
        if not s:
            continue
        sc = pq.read_table(root / s["path"], columns=["source_row", "score"])
        by_row = dict(zip(sc.column("source_row").to_pylist(), sc.column("score").to_pylist()))
        for i in idx:
            v = by_row.get(rows_of[i])
            if v is None or len(v) != n_pts[i]:
                raise ValueError(f"{aid} v{ver} row {rows_of[i]}: {0 if v is None else len(v)} scores for {n_pts[i]} points")
            vals[i] = v
    return table.append_column("score", pa.array(vals, pa.list_(pa.uint8())))


# lengths in voxels along the normal or in depth: rescaled with the points (the sheet-geometry columns of with_geometry,
# and ink_depth_vx); every other column (classes, shares, contrasts, bases) has no unit of length
LENGTH_COLUMNS = ("plus_face", "minus_face", "thickness", "plus_neighbour_face", "minus_neighbour_face", "plus_gap",
                  "minus_gap", "plus_pitch", "minus_pitch", "sheet_distance", "written_face", "back_face", "written_gap",
                  "nearest_neighbour_face", "face_offset", "face_back_offset", "face_thickness", "ink_depth_vx")
LEVEL_KEY = b"herculabel_level"


def rescale(table: pa.Table, level: int = 2) -> pa.Table:
    """points_zyx and every length column (LENGTH_COLUMNS present) from level-0 voxels to the voxels of pyramid level
    `level` (each level halves the grid): points (p + 0.5) / 2**level - 0.5, lengths / 2**level; normals and every other
    column unchanged. For a model read at ~9.6 um on the 2.40 um scans (level 2). Call with_geometry BEFORE rescale (the
    geometry files are in level-0 voxels); a table is rescaled once (its schema metadata records the level)."""
    import numpy as np
    if isinstance(level, bool) or not isinstance(level, int) or level < 1:
        raise ValueError(f"level {level!r}: a pyramid level above 0 (an integer, 2 for ~9.6 um on the 2.40 um scans)")
    meta = dict(table.schema.metadata or {})
    if LEVEL_KEY in meta:
        raise ValueError(f"table already rescaled to level {meta[LEVEL_KEY].decode()}")
    k = float(2 ** level)

    def scaled(v, offset):
        if v is None:
            return None
        if isinstance(v, list):
            return [scaled(x, offset) for x in v]
        return (v + offset) / k - offset
    for name in ("points_zyx",) + LENGTH_COLUMNS:
        if name not in table.column_names:
            continue
        off = 0.5 if name == "points_zyx" else 0.0
        if name == "points_zyx":
            vals = [None if p is None else ((np.asarray(p, np.float64) + 0.5) / k - 0.5).tolist()
                    for p in table.column(name).to_pylist()]
        else:
            vals = [scaled(v, off) for v in table.column(name).to_pylist()]
        f = table.schema.field(name)
        table = table.set_column(table.column_names.index(name), f, pa.array(vals, f.type))
    meta[LEVEL_KEY] = str(level).encode()
    return table.replace_schema_metadata(meta)


def versions_read(table: pa.Table) -> Dict[str, int]:
    """Annotation id -> version, for every annotation present in loaded rows: what a training records."""
    out = {}
    for a, n in zip(table.column("annotation").to_pylist(), table.column("annotation_version").to_pylist()):
        out[a] = n
    return dict(sorted(out.items()))


# Default preference where several sources annotate the same papyrus: ink drawn on a fine scan, where the letters are
# legible, first; then what a person drew or read on the prize scan; what a program placed last. `prefer` overrides it.
CATEGORY_ORDER = ("fine_scan_transfer", "fine_scan_labels", "hand_strokes", "read_letters", "model_assisted_strokes", "raw_winner_map",
                  "model_labels")


def voxel_factor(table: pa.Table, scroll: str, cat: Optional[dict], zone: Optional[str] = None) -> float:
    """How many of the table's voxels make one voxel of the prize scans, for `zone` on `scroll`: 1 on the prize scans
    (each counts in its own voxels, 8.64 um or 9.36 um), 9 / um on a scan of another series (about 3.75 on the 2.40 um
    scans), divided by 2**level when the table was rescaled. The zone's own scan counts (C.zone_scan: a zone may lie in another catalogued scan of its scroll)."""
    cat = C.load() if cat is None else cat
    z = next((x for x in cat.get("zones", []) if x.get("id") == zone), None) if zone else None
    try:
        v = C.zone_scan(cat, z) if z is not None else cat.get("volumes", {}).get(scroll)
    except KeyError:
        v = cat.get("volumes", {}).get(scroll)
    f = 1.0 if v is None or C.series_of_um(v["um"]) == "prize_9um" else 9.0 / v["um"]
    lv = (table.schema.metadata or {}).get(LEVEL_KEY)
    return f / 2 ** int(lv) if lv else f


def one_per_place(table: pa.Table, prefer: Optional[Iterable[str]] = None, near_vx: float = 14.0,
                  across_vx: float = 2.5, max_share: float = 0.5, cat: Optional[dict] = None) -> pa.Table:
    """One annotation per place. Sources (zones) are taken in order: the zones named in `prefer` first, in that order,
    then the others by CATEGORY_ORDER of their rows and by zone id. A row is dropped when more than `max_share` of its
    points lie near a point of a source already kept on the same scroll. "Near" is measured on the sheet: within
    `across_vx` voxels along the normal (sheets lie 5 to 6 voxels apart, so the next sheet is another place) and within
    `near_vx` voxels along the sheet (a source whose lines lie up to about 2 near_vx apart still holds the papyrus
    between them). A point without a normal on either side is near within `across_vx` in every direction. Rows of the
    same source never remove each other. `near_vx` and `across_vx` are voxels of the prize scans (each in its own
    voxels, 8.64 um or 9.36 um): on a scan of
    another series, or a rescaled table, they are turned into the table's voxels (voxel_factor; `cat` gives the scans'
    voxel sizes, the package's catalogue by default). Needs scipy."""
    import numpy as np
    from scipy.spatial import cKDTree
    if table.num_rows == 0:
        return table
    prefer = list(prefer or [])
    zones = table.column("zone").to_pylist()
    cats = table.column("category").to_pylist()
    scrolls = table.column("scroll").to_pylist()
    pts = table.column("points_zyx").to_pylist()
    nrm = table.column("normals_zyx").to_pylist()
    rank_cat = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    best = {}
    for z, c in zip(zones, cats):
        best[z] = min(best.get(z, len(rank_cat)), rank_cat.get(c, len(rank_cat)))
    order = sorted(set(zones), key=lambda z: (prefer.index(z) if z in prefer else len(prefer), best[z], z))
    keep = np.zeros(table.num_rows, bool)
    kept_p, kept_n = {}, {}                              # scroll -> points and normals already kept
    zone_rows = {}
    for i, z in enumerate(zones):
        zone_rows.setdefault(z, []).append(i)
    base_near, base_across = near_vx, across_vx
    for z in order:
        for scroll in sorted({scrolls[i] for i in zone_rows[z]}):
            f = voxel_factor(table, scroll, cat, z)
            near_vx, across_vx = base_near * f, base_across * f
            radius = float(np.hypot(near_vx, across_vx))
            rows = [i for i in zone_rows[z] if scrolls[i] == scroll]
            arrs = [np.asarray(pts[i], float).reshape(-1, 3) for i in rows]
            nrms = [np.asarray(nrm[i], float).reshape(-1, 3) if nrm[i] else np.full((len(a), 3), np.nan)
                    for i, a in zip(rows, arrs)]
            owner = np.concatenate([np.full(len(a), k) for k, a in enumerate(arrs)]) if arrs else np.zeros(0, int)
            p = np.concatenate(arrs) if arrs else np.zeros((0, 3))
            n = np.concatenate(nrms) if nrms else np.zeros((0, 3))
            ok = np.isfinite(p).all(1)
            p, n, owner = p[ok], n[ok], owner[ok]
            if not len(p):
                continue
            near = np.zeros(len(p), bool)
            if scroll in kept_p:
                kp, kn = kept_p[scroll], kept_n[scroll]
                tree = cKDTree(kp)
                for k, nb in enumerate(tree.query_ball_point(p, radius)):
                    if not nb:
                        continue
                    d = kp[nb] - p[k]
                    axis = n[k] if np.isfinite(n[k]).all() else None
                    ax = np.broadcast_to(axis, d.shape) if axis is not None else kn[nb]
                    has = np.isfinite(ax).all(1)
                    along = np.abs((d * np.where(has[:, None], ax, 0)).sum(1))
                    side = np.sqrt(np.maximum((d ** 2).sum(1) - along ** 2, 0))
                    close = np.where(has, (along <= across_vx) & (side <= near_vx),
                                     np.sqrt((d ** 2).sum(1)) <= across_vx)
                    near[k] = close.any()
            cnt = np.bincount(owner, minlength=len(rows))
            share = np.bincount(owner, weights=near, minlength=len(rows)) / np.maximum(cnt, 1)
            kept = (cnt > 0) & (share <= max_share)
            for k, i in enumerate(rows):
                keep[i] = kept[k]
            m = kept[owner]
            kept_p[scroll] = np.concatenate([kept_p.get(scroll, np.zeros((0, 3))), p[m]])
            kept_n[scroll] = np.concatenate([kept_n.get(scroll, np.zeros((0, 3))), n[m]])
    return table.filter(pa.array(keep))


_keep_one_per_place = one_per_place


def to_stos(table: pa.Table, out) -> Path:
    """Write the rows in the exact schema of the team's stos labels (scroll, scribble_id, label, grown, parent_id,
    points_zyx), ready for `python -m vesuvius.ink_detection.stos.train`. Rows with the labels stos reads are written
    (ink; no_ink, verso, verso_fibre and air as negatives); `unlabelled` rows are left out."""
    t = table.filter(pc.is_in(table.column("label"), pa.array(["ink", "no_ink", "verso", "verso_fibre", "air"])))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(t.select(STOS_COLUMNS), out)
    return out


def letters(root, letter: Optional[str] = None, include_alternatives: bool = False, prize_3d: Optional[bool] = None,
            certainty: Optional[str] = None, published_boxes_only: bool = False) -> pa.Table:
    """The letters read on the canvases (letters/**/*.letters.parquet), one row per sign. `letter`: a Greek letter in
    any form ("ε", "Ε", "epsilon"), matched on the reading kept first, or on any letter the reader allows with
    `include_alternatives`. `published_boxes_only` keeps only boxes drawn by their author (`published`,
    `published_box_linked_to_announcement`); a box the library placed, in a published column or after a figure, is left out."""
    parts = [pq.read_table(p).cast(LT.SCHEMA) for p in sorted((Path(root) / "letters").rglob("*.letters.parquet"))]
    t = pa.concat_tables(parts) if parts else LT.empty()
    return LT.select(t, letter, include_alternatives, prize_3d, certainty, published_boxes_only)
