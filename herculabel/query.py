"""Load rows from a HercuLabels data folder (the Hugging Face dataset, or a copy of it) with the user's own choices."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, Optional
import warnings

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from . import catalogue as C
from . import letters as LT
from . import modes as M
from . import letter_checks as LC
from . import roll_depth as RD
from . import vctomo as VT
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
         modes: Optional[Iterable[str]] = None,
         max_ink_beyond_map: Optional[float] = LC.THRESHOLD,
         volume: str = "original") -> pa.Table:
    """Rows of the chosen files, filtered by category and by the 3D-prize flag (None: both). include_cautioned: also
    the zones whose author advises against their use (`author_caution`, see `cautions`); they are left out unless this
    is set or `zones` names them. include_model_maps: also the team's model maps (see `files`); they are read too when
    `zones` names them or `categories` asks "model_labels". documented_only: keep only
    zones whose clean model chain is documented (reserved_model_basis "documented"), not inferred. one_per_place: where
    several sources annotate the same papyrus, keep one (the zones in `prefer` first; see `one_per_place`), and where
    two files of a model-map zone trace the same sheet, keep one label per place (see `one_per_sheet`).
    versions: annotation id -> version to read (the latest elsewhere); every row carries `annotation`,
    `annotation_version` and `geometry_version` (see `versions_read`), and `source_file` (the catalogue path; for an
    earlier version read by a pin, the path it had when it was current) and `source_row` (its row in that file), the
    keys of the per-point sidecars (`with_geometry`). modes: keep only the
    rows of these trust modes (`with_mode`: sure_human, sure_model, not_sure, junk) among what the other choices
    loaded, with their `mode` and `mode_basis` columns; a mode opens nothing by itself (a model map still has to be
    asked for). max_ink_beyond_map: where the library measured a contribution's letters against the ink map
    (`letter_checks`), the rows of a letter with more than this share of its drawn ink off the map are left out,
    whatever `zones` names (0.20 unless given; None keeps every letter; rows in no measured letter are not
    concerned). A copy of the data without the table of that measure is refused for a zone the catalogue says was
    measured (FileNotFoundError naming what to fetch): its letters drawn off the map could not be left out.
    volume: "original" (default: the native scans on disk) or "vctomo" (transform the 8 scrolls that have a
    2026-12-23 vctomo-pag1000 reconstruction into those scans via `vctomo.to_vctomo`, leaving the files on disk
    untouched; raises ValueError if an explicitly requested scroll, zone or series has no vctomo-pag1000 transform here, and
    warns listing the omitted scrolls when called without `scroll` or `zones`)."""
    if volume not in ("original", "vctomo"):
        raise ValueError(f"unknown volume {volume!r}; expected 'original' or 'vctomo'")
    root = Path(root)
    cat = C.load(root)
    if modes is not None:
        modes = list(modes)
        unknown = [m for m in modes if m not in M.MODES]
        if unknown:
            raise ValueError(f"unknown mode(s) {unknown}; one of {list(M.MODES)}")
    named = set(zones) if zones is not None else set()      # what the caller named, before any other rule narrows it
    if volume == "vctomo":
        want_series = C.series_set(series)
        if not (want_series & {"prize_9um", "prize_8.64um", "prize_9.36um"}):
            raise ValueError(
                f"volume='vctomo' is only available for 8 scrolls on the 8.64 um and 9.36 um prize scans, "
                f"not series {series!r}"
            )
        vt_scrolls = set(VT.scrolls())
        if scroll is not None and scroll not in vt_scrolls:
            raise ValueError(
                f"{scroll} has no 2026-12-23 vctomo-pag1000 transform in HercuLabels; "
                f"available scrolls: {list(VT.scrolls())}"
            )
        if named:
            zmap = {z["id"]: z for z in cat["zones"]}
            bad_z = sorted(z for z in named if z in zmap and zmap[z]["scroll"] not in vt_scrolls)
            if bad_z:
                bad_s = sorted({zmap[z]["scroll"] for z in bad_z})
                raise ValueError(
                    f"zone(s) {bad_z} lie on scroll(s) {bad_s} with no 2026-12-23 vctomo-pag1000 transform in HercuLabels; "
                    f"available scrolls: {list(VT.scrolls())}"
                )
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
    off_map = {} if max_ink_beyond_map is None else _rows_off_map(root, max_ink_beyond_map)
    measured = set() if max_ink_beyond_map is None else _measured_zones(cat)
    selected = files(root, cat, scroll, zones, exclude_held_out, exclude_overlapping, min_overlap_share, series,
                     include_cautioned, named, maps)
    if volume == "vctomo" and scroll is None and not named:
        vt_scrolls = set(VT.scrolls())
        zmap = {z["id"]: z for z in cat["zones"]}
        skipped = sorted({zmap[f["zone"]]["scroll"] for f in selected if zmap[f["zone"]]["scroll"] not in vt_scrolls})
        selected = [f for f in selected if zmap[f["zone"]]["scroll"] in vt_scrolls]
        if skipped:
            kept = sorted({zmap[f["zone"]]["scroll"] for f in selected})
            warnings.warn(
                f"volume='vctomo': omitting scroll(s) without a 2026-12-23 vctomo-pag1000 transform in HercuLabels "
                f"({', '.join(skipped)}); loading {', '.join(kept) or 'none'}.",
                UserWarning,
                stacklevel=2,
            )
    for f in selected:
        if f["zone"] in measured:
            _need_letter_checks(root, {f["zone"]}, " or pass max_ink_beyond_map=None to load every letter")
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
        if (aid, e["version"]) in off_map:             # letters measured off the ink map: left out unless asked
            gone = off_map[aid, e["version"]]
            x = x.filter(pa.array([row not in gone for row in range(n)], pa.bool_()))
        if volume == "vctomo":                         # transform per file: bounds peak RAM on large model-map scrolls
            x = VT.to_vctomo(x, cat=cat)
        tables.append(x)
    if tables:
        t = pa.concat_tables(tables)
    else:
        t = _with_version_columns(SCHEMA.empty_table())
        if volume == "vctomo":
            t = VT.to_vctomo(t, cat=cat)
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


def _lists(lengths, values, null=None) -> pa.Array:
    """A list array from the number of values of each row and the values laid end to end; `null`: the rows whose list
    is missing (they hold no value)."""
    import numpy as np
    offsets = np.concatenate([[0], np.cumsum(np.asarray(lengths, np.int64))])
    if offsets[-1] > np.iinfo(np.int32).max:
        raise ValueError(f"{int(offsets[-1])} values in one column: more than a list column holds; join fewer rows at a time")
    mask = None if null is None or not np.any(null) else np.concatenate([np.asarray(null, bool), [False]])
    return pa.ListArray.from_arrays(pa.array(offsets.astype(np.int32), pa.int32(), mask=mask), values)


def _geometry_types(root: Path, vs: dict, columns) -> dict:
    """The types of the geometry columns as the data hold them, read from the first geometry file there is (its
    header only); float32 for a column no file tells."""
    types = {c: pa.float32() for c in columns}
    for a in vs["annotations"].values():
        g = a["versions"][-1]["files"].get("geometry")
        if g and (root / g["path"]).exists():
            schema = pq.read_schema(root / g["path"])
            types.update({c: schema.field(c).type for c in columns if c in schema.names})
            break
    return types


def with_geometry(root, table: pa.Table, columns: Iterable[str] = GEOMETRY_COLUMNS) -> pa.Table:
    """The loaded rows with per-point sheet geometry appended: one list column per name in `columns` (any column of
    `geometry/<path>.geometry.parquet`, e.g. face_offset, face_basis, packing, written_face), aligned with
    points_zyx; null where the annotation version read has no geometry or the point was not measured (rows without
    normals). Joined on (source_row, k) in the geometry file of the version each row was read at. A column already in
    the table under one of these names is replaced. The join is made on arrays, one geometry file at a time."""
    import numpy as np
    if LEVEL_KEY in (table.schema.metadata or {}):
        raise ValueError("the geometry files are in level-0 voxels: call with_geometry before rescale")
    root = Path(root)
    vs = V.load(root)
    columns = list(columns)
    table = table.drop_columns([c for c in columns if c in table.column_names])
    n_p = pc.list_value_length(table.column("points_zyx")).fill_null(0).to_numpy(zero_copy_only=False).astype(np.int64)
    rows_of = pc.fill_null(table.column("source_row"), -1).to_numpy(zero_copy_only=False).astype(np.int64)
    groups: Dict[tuple, list] = {}
    for i, key in enumerate(zip(table.column("annotation").to_pylist(), table.column("annotation_version").to_pylist())):
        groups.setdefault(key, []).append(i)
    has = np.zeros(table.num_rows, bool)                 # rows whose annotation version has a geometry file
    found: Dict[tuple, str] = {}
    for (aid, ver), idx in groups.items():
        g = V.entry(vs, aid, ver)["files"].get("geometry")
        if g:
            found[(aid, ver)] = g["path"]
            has[np.asarray(idx)] = True
    first = np.concatenate([[0], np.cumsum(np.where(has, n_p, 0))])     # where each row's values begin, rows in order
    types: Dict[str, pa.DataType] = {}
    pieces = {c: [] for c in columns}
    places = []
    for key, path in found.items():
        idx = np.asarray(groups[key])
        geo = pq.read_table(root / path, columns=["row", "point"] + columns)
        keys = geo.column("row").to_numpy().astype(np.int64) * (1 << 32) + geo.column("point").to_numpy()
        order = np.argsort(keys, kind="stable")
        keys = keys[order]
        count = n_p[idx]
        k = np.arange(int(count.sum()), dtype=np.int64) - np.repeat(np.cumsum(count) - count, count)   # rank in its row
        want = np.repeat(rows_of[idx] * (1 << 32), count) + k
        if len(keys):
            pos = np.clip(np.searchsorted(keys, want), 0, len(keys) - 1)
            hit = keys[pos] == want
            take = pa.array(np.where(hit, order[pos], 0), pa.int64(), mask=~hit)
        else:
            take = pa.nulls(len(want), pa.int64())
        places.append(np.repeat(first[idx], count) + k)
        for c in columns:
            col = geo.column(c).combine_chunks()
            typ = types.setdefault(c, col.type)
            pieces[c].append(col.take(take) if col.type == typ else col.take(take).cast(typ))
    place = np.concatenate(places) if places else np.zeros(0, np.int64)
    back = None if not len(place) or bool(np.all(np.diff(place) > 0)) else pa.array(np.argsort(place, kind="stable"))
    for c, typ in _geometry_types(root, vs, [c for c in columns if c not in types]).items():
        types[c] = typ
    for c in columns:
        values = pa.concat_arrays(pieces[c]) if pieces[c] else pa.array([], types[c])
        if back is not None:                             # rows of several files mixed: values put in the rows' order
            values = values.take(back)
        table = table.append_column(c, _lists(np.where(has, n_p, 0), values, ~has).cast(pa.list_(types[c])))
    return table


CHECKS = "checks/hand_checks.parquet"


def checks(root) -> Optional[pa.Table]:
    """The rows of the model maps that a person's labels of the same segment judged (`checks/hand_checks.parquet`), or
    None where the data root holds no such table: one line per judged row, keyed by `annotation`,
    `annotation_version` and `source_row`, with `verdict` (confirmed, contradicted), `by` (the person's annotations
    that judged it) and the counts of points behind the verdict. The rule is in the file's metadata
    (`herculabel_check_rule`)."""
    p = Path(root) / CHECKS
    return pq.read_table(p) if p.exists() else None


def letter_checks(root) -> Optional[pa.Table]:
    """The library's measure of contributed letters against the ink map (`checks/letter_checks.parquet`, see
    `letter_checks`), or None where the data root holds no such table: one line per measured letter box, with
    `ink_beyond_map_share` (the share of its drawn ink where the map shows none), the map and cutoff it was measured
    with (`ink_map`, `cutoff`, `cutoff_origin`), what was measured (`measured_on`: the drawn ink, or the middle of the
    strokes), `label_ink_px`, and `source_rows`, the rows of the annotation that
    lie in the box."""
    p = Path(root) / LC.PATH
    return pq.read_table(p) if p.exists() else None


def letter_check_rule(root) -> dict:
    """What the measure of contributed letters is and the share above which a load leaves a letter out, as the table
    states it (empty where the data root holds no table)."""
    t = letter_checks(root)
    return {} if t is None else LC.rule(t)


def letter_check_counts(root, max_ink_beyond_map: Optional[float] = None) -> Dict[str, Dict[str, int]]:
    """Zone -> its measured letter boxes: `letters`, `on_ink_map` and `off_ink_map` (more than `max_ink_beyond_map` of
    the drawn ink off the map, `letter_checks.THRESHOLD` unless given: what a load leaves out unless asked)."""
    t = letter_checks(root)
    out: Dict[str, Dict[str, int]] = {}
    if t is not None:
        above = LC.THRESHOLD if max_ink_beyond_map is None else float(max_ink_beyond_map)
        for z, s in zip(t.column("zone").to_pylist(), t.column("ink_beyond_map_share").to_pylist()):
            d = out.setdefault(z, {"letters": 0, "on_ink_map": 0, "off_ink_map": 0})
            d["letters"] += 1
            d["off_ink_map" if LC.beyond(s, above) else "on_ink_map"] += 1
    return out


def _rows_off_map(root, above: Optional[float] = None) -> dict:
    t = letter_checks(root)
    return {} if t is None else LC.rows_off_map(t, above)


def _measured_zones(cat: dict) -> set:
    """The zones whose letters the catalogue says were measured against the ink map."""
    return set((cat.get("letter_checks") or {}).get("by_zone") or ())


def _need_letter_checks(root, zones, otherwise: str = "") -> None:
    """Stops where the catalogue says the letters of one of `zones` were measured against the ink map and this copy
    of the data holds no table of that measure (a download that names its files and leaves checks/ out): the letters
    drawn off the map could not be told there."""
    if not zones or (Path(root) / LC.PATH).exists():
        return
    raise FileNotFoundError(
        f"{Path(root) / LC.PATH}: the letters of {', '.join(sorted(zones))} were measured against their ink map and "
        f"the table of that measure is not in this copy of the data, so the letters drawn off the map cannot be told. "
        f"Fetch it with: huggingface-cli download Dreamskid/herculabels --repo-type dataset --local-dir {root} "
        f"--include \"checks/*\" (\"checks/*\" among the `allow_patterns` of snapshot_download){otherwise}.")


def _need_ai_placed_letters(root) -> None:
    """Stops where this copy's own catalogue lists letters files of boxes placed by AI agents and the copy lacks some:
    they are filed in the zones of the maps they were placed on, which the documented download leaves out
    (`*team_2um_map_*`), and an answer without them would read as « the library holds none ». A folder without a
    catalogue of its own is read as it is."""
    if not (Path(root) / "catalogue.json").exists():
        return
    listed = (C.load(root).get("ai_placed_letters") or {}).get("files") or []
    missing = [f for f in listed if not (Path(root) / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"{Path(root) / missing[0]}: {len(missing)} of {len(listed)} letters files of the boxes placed by AI "
            f"agents are not in this copy of the data (they are filed in the zones of the model maps, which the "
            f"documented download leaves out). Fetch them with: huggingface-cli download Dreamskid/herculabels "
            f"--repo-type dataset --local-dir {root} --include \"letters/*\" (with snapshot_download: a call of its "
            f"own, allow_patterns=[\"letters/*\"], without the `ignore_patterns` that leave the model maps out, "
            f"which win over `allow_patterns`), or call without include_ai_placed.")


def with_mode(root, table: pa.Table, cat: Optional[dict] = None) -> pa.Table:
    """The loaded rows with their trust mode appended (`mode`: sure_human, sure_model, not_sure or junk; null where
    nobody claimed ink or blank) and the fact it rests on (`mode_basis`). Derived here from the row's category and its
    zone's `author_caution` (see `modes`); a row of a model that nobody had checked takes the verdict of a person's
    labels where `checks` holds one for that very version of the row; a row of a letter the library measured off the
    ink map (more than `letter_checks.THRESHOLD` of its drawn ink where the map shows none: the rows a plain load
    leaves out) is `not_sure` (the author's caution on the zone comes first). Nothing is stored in the rows files."""
    cat = cat or C.load(root)
    cautioned = {z["id"] for z in cat["zones"] if z.get("author_caution")}
    got = [M.of(c, z in cautioned) for c, z in zip(table.column("category").to_pylist(), table.column("zone").to_pylist())]
    _need_letter_checks(root, _measured_zones(cat) & set(table.column("zone").to_pylist()))
    off_map = _rows_off_map(root, LC.THRESHOLD)
    if off_map and "annotation" in table.column_names:
        keys = zip(table.column("annotation").to_pylist(), table.column("annotation_version").to_pylist(),
                   table.column("source_row").to_pylist())
        for i, (a, v, row) in enumerate(keys):
            if got[i][0] is not None and got[i] != M.CAUTIONED and row in off_map.get((a, v), ()):
                got[i] = M.OFF_INK_MAP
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
    file of the version each row was read at); null for every other row (a hand label carries no score). A `score`
    column already in the table is replaced."""
    root = Path(root)
    vs = V.load(root)
    if "score" in table.column_names:                    # asked twice: replaced, not doubled
        table = table.drop_columns(["score"])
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


def _stretches(idx, counts, most: int):
    """The rows `idx` (their numbers of points in `counts`) in stretches that follow one another, each of at most
    `most` points; a row that holds more goes alone."""
    import numpy as np
    cum = np.cumsum(counts)
    a = 0
    while a < len(idx):
        b = int(np.searchsorted(cum, (cum[a - 1] if a else 0) + most, side="right"))
        b = max(b, a + 1)
        yield idx[a:b]
        a = b


def with_roll_depth(root, table: pa.Table, points_at_once: int = 2_000_000) -> pa.Table:
    """The loaded rows with their roll depth appended (`roll_depth`, float32): where the row sits between the roll's
    axis (0) and its outer outline (1), the median over its points of the distance to the axis over the distance from
    the axis to the outline in the same direction (see `roll_depth`). It is read on the coarse scan of the data's
    atlas (`atlas/<scroll>.meta.json`), and orders the sheets of a roll from the core outwards: a coarse stand-in
    for the winding number, which counts no winding. Null for a row without points, for a scroll the atlas does not
    describe, for rows lying in another scan of the scroll than the one its atlas was cut from, and at a height where
    the outline does not hold the roll's axis (a UserWarning names those scrolls and counts those rows, and the rows
    that name no file).
    The measure is made in level-0 voxels of the original scans: call it BEFORE `rescale`, and before the rows are
    moved onto the 2026-12-23 scans (load with volume="original", then `vctomo.to_vctomo` keeps the column); a table
    already rescaled or moved is a ValueError. A copy of the data without the atlas is a FileNotFoundError naming
    what to fetch. A `roll_depth` column already in the table is replaced. points_at_once: the points measured at a
    time, which bounds the memory on tables of model maps (about 0.1 GB per million)."""
    import numpy as np
    meta = table.schema.metadata or {}
    if LEVEL_KEY in meta:
        raise ValueError("the roll depth is measured in level-0 voxels: call with_roll_depth before rescale()")
    if meta.get(VT.VOLUME_FRAME_KEY) == b"vctomo":
        raise ValueError("the roll depth is measured on the original scans: load with volume='original', call "
                         "with_roll_depth, then vctomo.to_vctomo (the column is kept)")
    for name in ("source_file", "scroll", "points_zyx"):
        if name not in table.column_names:
            raise ValueError(f"with_roll_depth reads the rows `load` gives: this table has no {name} column")
    if RD.COLUMN in table.column_names:                  # asked twice: replaced, not doubled
        table = table.drop_columns([RD.COLUMN])
    root = Path(root)
    out = np.full(table.num_rows, np.nan)
    files = table.column("source_file").combine_chunks().dictionary_encode()
    codes = files.indices.to_numpy(zero_copy_only=False)
    scrolls = table.column("scroll")
    points = table.column("points_zyx")
    counts = pc.list_value_length(points).fill_null(0).to_numpy()
    frames: Dict[str, Optional[dict]] = {}
    left = set()
    unread: Dict[str, int] = {}                          # per scroll, rows that hold points and get no value
    for k, path in enumerate(files.dictionary.to_pylist()):
        idx = np.flatnonzero(codes == k)
        if not len(idx):                                 # a name no row carries: a coded column that was cut down
            continue
        scroll = scrolls[int(idx[0])].as_py()
        if scroll not in frames:
            frames[scroll] = RD.frame(root, scroll)
        fr = frames[scroll]
        if fr is None or RD.scan_of(path) != fr["series"]:
            # no value for these rows: said once at the end, never left silent
            left.add(f"the rows of {scroll} (no atlas description)" if fr is None
                     else f"the rows of {scroll} (rows of {RD.scan_of(path)}, atlas of {fr['series']})")
            continue
        for part in _stretches(idx, counts[idx], points_at_once):
            first, n_rows = int(part[0]), len(part)
            # the rows of a file follow one another in a loaded table: a view of them, not a copy
            piece = (points.slice(first, n_rows) if int(part[-1]) - first + 1 == n_rows
                     else points.take(pa.array(part)))
            n, p, _ = VT._unpack_triples(piece)
            got = RD.row_medians(n, RD.depth(p, fr))
            out[part] = got
            unread[scroll] = unread.get(scroll, 0) + int(np.count_nonzero(np.isnan(got) & (n > 0)))
    for scroll, k in unread.items():
        if k:
            left.add(f"{k} row{'s' if k > 1 else ''} of {scroll} that hold points and get no measure (the outline "
                     f"does not hold the roll's axis at their height, or their points are not numbers)")
    if files.indices.null_count:
        k = files.indices.null_count
        left.add(f"{k} row{'s' if k > 1 else ''} without a source_file")
    if left:
        warnings.warn(f"with_roll_depth: no roll depth for {', '.join(sorted(left))}", UserWarning, stacklevel=2)
    col = pa.array(out, pa.float32(), mask=np.isnan(out))
    return table.append_column(RD.COLUMN, col)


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
    geometry files are in level-0 voxels); a table is rescaled once (its schema metadata records the level). A point
    given as null comes back as a point that is not a number."""
    import numpy as np
    if isinstance(level, bool) or not isinstance(level, int) or level < 1:
        raise ValueError(f"level {level!r}: a pyramid level above 0 (an integer, 2 for ~9.6 um on the 2.40 um scans)")
    meta = dict(table.schema.metadata or {})
    if LEVEL_KEY in meta:
        raise ValueError(f"table already rescaled to level {meta[LEVEL_KEY].decode()}")
    k = float(2 ** level)

    def scaled(v, offset):                               # any other nesting: value by value
        if v is None:
            return None
        if isinstance(v, list):
            return [scaled(x, offset) for x in v]
        return (v + offset) / k - offset

    def numbers(arr, offset):                            # a flat array of numbers, the missing ones kept missing
        out = pc.divide(pc.add(pc.cast(arr, pa.float64()), offset), k)
        return pc.cast(pc.subtract(out, offset), arr.type, safe=False)

    def column(col, typ, offset):
        if pa.types.is_floating(typ):
            return pa.chunked_array([numbers(c, offset) for c in col.chunks], typ)
        inner = typ.value_type if pa.types.is_list(typ) else None
        if inner is not None and pa.types.is_floating(inner):
            out = []
            for c in col.chunks:
                n = pc.list_value_length(c).fill_null(0).to_numpy(zero_copy_only=False)
                values = c.flatten()
                if len(values) != int(n.sum()):          # a missing list that still spans values: value by value
                    return None
                out.append(_lists(n, numbers(values, offset), c.is_null().to_numpy(zero_copy_only=False)).cast(typ))
            return pa.chunked_array(out, typ)
        if inner is not None and pa.types.is_fixed_size_list(inner) and pa.types.is_floating(inner.value_type):
            out = []
            for c in col.chunks:
                n, p = _point_values(c)
                if len(p) != int(n.sum()):
                    return None
                p = ((p.astype(np.float64) + offset) / k - offset).astype(inner.value_type.to_pandas_dtype())
                points = pa.FixedSizeListArray.from_arrays(pa.array(p.reshape(-1)), inner.list_size)
                out.append(_lists(n, points, c.is_null().to_numpy(zero_copy_only=False)).cast(typ))
            return pa.chunked_array(out, typ)
        return None

    for name in ("points_zyx",) + LENGTH_COLUMNS:
        if name not in table.column_names:
            continue
        off = 0.5 if name == "points_zyx" else 0.0
        f = table.schema.field(name)
        new = column(table.column(name), f.type, off)
        if new is None:
            new = pa.array([scaled(v, off) for v in table.column(name).to_pylist()], f.type)
        table = table.set_column(table.column_names.index(name), f, new)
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
CATEGORY_ORDER = ("fine_scan_transfer", "fine_scan_labels", "hand_strokes", "read_letters", "model_assisted_strokes", "ai_proposed_strokes",
                  "raw_winner_map", "model_labels")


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
    same source never remove each other, with one exception taken first: the files of a model-map zone that the
    catalogue states on one sheet (`one_per_sheet`; needs the `source_file` column that `load` gives, and is left out
    for a table without it). `near_vx` and `across_vx` are voxels of the prize scans (each in its own
    voxels, 8.64 um or 9.36 um): on a scan of
    another series, or a rescaled table, they are turned into the table's voxels (voxel_factor; `cat` gives the scans'
    voxel sizes, the package's catalogue by default). Needs scipy."""
    import numpy as np
    from scipy.spatial import cKDTree
    if table.num_rows == 0:
        return table
    if "source_file" in table.column_names:              # two traces of one sheet inside a zone, first
        table = one_per_sheet(table, cat, max_share=max_share)
        if table.num_rows == 0:
            return table
    prefer = list(prefer or [])
    zone_of, zones = _codes(table.column("zone"))
    if len(zones) == 1:                                  # one source: its rows never remove each other; as below,
        has = _rows_with_points(table)                   # a row without a point that is a number leaves
        return _filter_rows(table, has)
    cat_of, cats = _codes(table.column("category"))
    scroll_of, scrolls = _codes(table.column("scroll"))
    rank_cat = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    rank = np.array([rank_cat.get(c, len(rank_cat)) for c in cats])
    best = np.full(len(zones), len(rank_cat))
    np.minimum.at(best, zone_of, rank[cat_of])
    order = sorted(range(len(zones)), key=lambda k: (prefer.index(zones[k]) if zones[k] in prefer else len(prefer),
                                                     best[k], zones[k]))
    keep = np.zeros(table.num_rows, bool)
    kept_p, kept_n = {}, {}                              # scroll -> points and normals already kept, piece by piece
    for z in order:
        of_zone = np.flatnonzero(zone_of == z)
        for sc in sorted(set(scroll_of[of_zone].tolist()), key=lambda k: scrolls[k]):
            scroll = scrolls[sc]
            f = voxel_factor(table, scroll, cat, zones[z])
            near, across = near_vx * f, across_vx * f
            rows = of_zone[scroll_of[of_zone] == sc]
            p, n, owner = _flat_points(table.take(pa.array(rows)))
            if not len(p):
                continue
            close = np.zeros(len(p), bool)
            if scroll in kept_p:
                tree = cKDTree(np.concatenate(kept_p[scroll]))      # its data: the kept points as 64-bit numbers
                close = _near_kept(p, n, tree, np.concatenate(kept_n[scroll]), near, across)
            cnt = np.bincount(owner, minlength=len(rows))
            share = np.bincount(owner, weights=close, minlength=len(rows)) / np.maximum(cnt, 1)
            kept = (cnt > 0) & (share <= max_share)
            keep[rows] = kept
            m = kept[owner]
            kept_p.setdefault(scroll, []).append(p[m])
            kept_n.setdefault(scroll, []).append(n[m])
    return _filter_rows(table, keep)


def _codes(col):
    """(the code of each row, the values the codes stand for) of a column that holds few different values; a missing
    value is a value of its own (None)."""
    values = pc.unique(col)
    codes = pc.index_in(col, value_set=values).to_numpy(zero_copy_only=False)
    return codes.astype("int64"), values.to_pylist()


_PAIRS = 500_000                                         # pairs of points compared at a time (bounds the memory)


def _near_kept(p, n, tree, kept_n, near: float, across: float):
    """For each point of `p` (normals `n`, NaN where there is none), whether a kept point (the tree's, normals
    `kept_n`) lies near it on the sheet: within `across` voxels along the normal and `near` along the sheet, the
    normal being the point's own or, without one, the kept point's; without either, within `across` in every
    direction. Every kept point within reach is looked at, a bounded number of pairs at a time."""
    import numpy as np
    from itertools import chain
    out = np.zeros(len(p), bool)
    radius = float(np.hypot(near, across))
    counts = tree.query_ball_point(p, radius, return_length=True)
    todo = np.flatnonzero(counts)
    upto = np.cumsum(counts[todo])
    a = 0
    while a < len(todo):
        b = max(int(np.searchsorted(upto, (upto[a - 1] if a else 0) + _PAIRS, side="right")), a + 1)
        q = todo[a:b]
        found = tree.query_ball_point(p[q], radius)
        size = np.fromiter(map(len, found), np.int64, len(q))
        j = np.fromiter(chain.from_iterable(found), np.int64, int(size.sum()))
        i = np.repeat(np.arange(len(q)), size)
        d = tree.data[j] - np.asarray(p[q], np.float64)[i]
        own = np.asarray(n[q], np.float64)
        mine = np.isfinite(own).all(1)[i]
        ax = np.where(mine[:, None], own[i], np.asarray(kept_n[j], np.float64))
        has = np.isfinite(ax).all(1)
        along = np.abs((d * np.where(has[:, None], ax, 0)).sum(1))
        sq = (d ** 2).sum(1)
        side = np.sqrt(np.maximum(sq - along ** 2, 0))
        ok = np.where(has, (along <= across) & (side <= near), np.sqrt(sq) <= across)
        out[q] = np.bincount(i, weights=ok, minlength=len(q)) > 0
        a = b
    return out


_keep_one_per_place = one_per_place


# Two files of a zone that the catalogue states on one sheet for this share or more of either file's points are two
# traces of that sheet; under it, two neighbouring sheets pressed together in places, which stay two places.
SAME_SHEET_SHARE = 0.2
_BLOCK = 50_000                                          # points compared at a time (bounds the memory of a large file)


def same_sheet_pairs(cat: dict, min_share: float = SAME_SHEET_SHARE) -> Dict[str, set]:
    """file path -> the files the catalogue states on one sheet with it (`same_sheet` of each file) for `min_share` or
    more of either file's points. Empty for a catalogue without that measure."""
    out: Dict[str, set] = {}
    for f in list(cat.get("files", [])) + list(cat.get(C.MODEL_MAP_FILES, [])):
        listed = f.get("same_sheet")
        if not isinstance(listed, list):                 # absent, or "not measured"
            continue
        for e in listed:
            if e["share"] >= min_share:
                out.setdefault(f["path"], set()).add(e["file"])
                out.setdefault(e["file"], set()).add(f["path"])
    return out


def _filter_rows(table: pa.Table, keep, stretch: int = 4096) -> pa.Table:
    """`table.filter(keep)` that copies only the stretches of rows where a row leaves (rows dropped less than
    `stretch` rows apart are one stretch); the rest are slices of the table, so a large table that loses the rows of
    two files is not held twice."""
    import numpy as np
    keep = np.asarray(keep, bool)
    gone = np.flatnonzero(~keep)
    if not len(gone):
        return table
    first = np.concatenate([[0], np.flatnonzero(np.diff(gone) > stretch) + 1])
    last = np.concatenate([first[1:], [len(gone)]])
    pieces, at = [], 0
    for a, b in zip(first, last):
        lo, hi = int(gone[a]), int(gone[b - 1]) + 1
        if lo > at:
            pieces.append(table.slice(at, lo - at))
        pieces.append(table.slice(lo, hi - lo).filter(pa.array(keep[lo:hi])))
        at = hi
    if at < table.num_rows:
        pieces.append(table.slice(at))
    return pa.concat_tables(pieces)


def _point_values(col):
    """(number of points of each row, the points [n, 3]) of one array of a points column. A null row has no point;
    a null in place of a point is a point that is not a number (NaN), so the count of each row is kept."""
    import numpy as np
    n_p = pc.list_value_length(col).fill_null(0).to_numpy(zero_copy_only=False).astype(np.int64)
    inner = col.flatten()                                # one fixed-size list per point, null points still there
    vals = inner.flatten().to_numpy(zero_copy_only=False).reshape(-1, 3)
    if inner.null_count:
        valid = inner.is_valid().to_numpy(zero_copy_only=False)
        if len(vals) == len(inner):                      # the values of a null point are there, and mean nothing
            vals = np.where(valid[:, None], vals, np.nan).astype(vals.dtype)
        else:                                            # the values of a null point were left out
            full = np.full((len(inner), 3), np.nan, vals.dtype)
            full[valid] = vals
            vals = full
    return n_p, vals


def _rows_with_points(table: pa.Table):
    """For each row, whether it has a point that is a number (chunk by chunk: a large table is never held twice)."""
    import numpy as np
    out = []
    for chunk in table.column("points_zyx").chunks:
        n_p, vals = _point_values(chunk)
        ok = np.isfinite(vals).all(1)
        out.append(np.bincount(np.repeat(np.arange(len(n_p)), n_p), weights=ok, minlength=len(n_p)) > 0)
    return np.concatenate(out) if out else np.zeros(0, bool)


def _flat_points(table: pa.Table):
    """(points [n, 3], normals [n, 3] with NaN where a row has none, the row of each point) of a table's rows; points
    that are not numbers are left out."""
    import numpy as np
    n_p, p = _point_values(table.column("points_zyx").combine_chunks())
    n_n, q = _point_values(table.column("normals_zyx").combine_chunks())
    n = np.full(p.shape, np.nan, p.dtype)
    same = n_n == n_p                                    # a row whose normals do not match its points has none
    n[np.repeat(same, n_p)] = q[np.repeat(same, n_n)]
    owner = np.repeat(np.arange(table.num_rows), n_p)
    ok = np.isfinite(p).all(1)
    return p[ok], n[ok], owner[ok]


def _on_sheet(points, other_points, other_normals, along: float, plane: float, neighbours: int = 8):
    """For each point, whether the other file has a point within `along` voxels of it along that point's normal and
    `plane` voxels in its plane (the `neighbours` nearest are looked at). A point of the other file without a normal
    counts within `along` in every direction. The rule of the catalogue's `same_sheet` measure."""
    import numpy as np
    from scipy.spatial import cKDTree
    out = np.zeros(len(points), bool)
    if not len(points) or not len(other_points):
        return out
    tree, k = cKDTree(other_points), min(neighbours, len(other_points))
    reach = float(np.hypot(along, plane))
    for a in range(0, len(points), _BLOCK):
        s = np.asarray(points[a:a + _BLOCK], np.float64)
        d, i = tree.query(s, k=k, distance_upper_bound=reach)
        d, i = d.reshape(len(s), k), i.reshape(len(s), k)
        found = np.isfinite(d)
        j = np.where(found, i, 0)
        v = s[:, None, :] - other_points[j]
        n = np.asarray(other_normals[j], np.float64)
        has = np.isfinite(n).all(2)
        across = np.abs((v * np.where(has[..., None], n, 0)).sum(2))
        side = np.sqrt(np.maximum((v ** 2).sum(2) - across ** 2, 0))
        out[a:a + _BLOCK] = (found & np.where(has, (across <= along) & (side <= plane), d <= along)).any(1)
    return out


def _voxel_um(table: pa.Table, scroll: str, zone: str, cat: dict) -> float:
    """The size in micrometres of one voxel of the table's points for `zone` on `scroll`: its scan's (C.zone_scan),
    times 2**level for a rescaled table."""
    z = next((x for x in cat.get("zones", []) if x.get("id") == zone), None)
    try:
        v = C.zone_scan(cat, z) if z is not None else cat["volumes"][scroll]
    except KeyError:                                     # a scan not catalogued: the scroll's catalogued scan
        v = cat["volumes"][scroll]
    lv = (table.schema.metadata or {}).get(LEVEL_KEY)
    return float(v["um"]) * (2 ** int(lv) if lv else 1)


def one_per_sheet(table: pa.Table, cat: Optional[dict] = None, min_share: float = SAME_SHEET_SHARE,
                  max_share: float = 0.5) -> pa.Table:
    """One label per place among the files of a zone that trace the same sheet. A model map comes one file per segment;
    where a sheet was traced twice, the catalogue says so per file (`same_sheet`) and the map's ink of that place is in
    the zone twice. Among the files the catalogue states on one sheet for `min_share` or more of either file's points,
    the file that comes first by name is kept whole (the names begin with the date of the trace: the earlier trace),
    and a row of a later file is dropped when more than `max_share` of its points lie on rows that stay of a file of
    its pair that comes before it: a row never leaves for a row that left, so no place loses its only label. "On the sheet" is the catalogue's own rule (`same_sheet` of the catalogue: 28 um along
    the other file's normal, 56 um in its plane), in micrometres, so it means the same on every scan and on a rescaled
    table. Rows of the later file that lie on another sheet stay; files that only touch a neighbour in places are not
    compared. The pairs are the catalogue's (`cat`, the package's by default), measured on the current version of each
    file. Needs the `source_file` column that `load` gives (the catalogue path of each row's file), and scipy."""
    import numpy as np
    if "source_file" not in table.column_names:
        raise ValueError("one_per_sheet needs the `source_file` column that load() gives each row (the catalogue path "
                         "of its file)")
    cat = C.load() if cat is None else cat
    pairs = same_sheet_pairs(cat, min_share)
    if table.num_rows == 0 or not pairs:
        return table
    rule = cat.get("same_sheet") or {}
    if not {"along_normal_um", "in_plane_um"} <= set(rule):
        raise ValueError("the catalogue lists files on one sheet (`same_sheet` of its files) without the rule of that "
                         "measure (`same_sheet` of the catalogue: along_normal_um, in_plane_um)")
    files = np.asarray(table.column("source_file").to_pylist(), dtype=object)
    index = {f: np.flatnonzero(files == f) for f in sorted(set(files.tolist()) & set(pairs))}
    keep = np.ones(table.num_rows, bool)
    held = {}                                            # file -> (points, normals) of its rows that stay

    def stays(f):
        if f not in held:
            p, n, owner = _flat_points(table.take(pa.array(index[f])))
            ok = keep[index[f]][owner]
            held[f] = (p[ok], n[ok])
        return held[f]

    for f, rows in index.items():                        # by name: every file before `f` is settled when `f` is looked at
        before = [b for b in sorted(pairs[f]) if b in index and b < f]
        if not before:
            continue
        first = table.slice(int(rows[0]), 1)
        um = _voxel_um(table, first.column("scroll")[0].as_py(), first.column("zone")[0].as_py(), cat)
        along, plane = rule["along_normal_um"] / um, rule["in_plane_um"] / um
        p, n, owner = _flat_points(table.take(pa.array(rows)))
        on = np.zeros(len(p), bool)
        for b in before:
            bp, bn = stays(b)
            on |= _on_sheet(p, bp, bn, along, plane)
        count = np.bincount(owner, minlength=len(rows))
        share = np.bincount(owner, weights=on, minlength=len(rows)) / np.maximum(count, 1)
        gone = share > max_share
        keep[rows[gone]] = False
        if any(c in index and c > f for c in pairs[f]):  # a later file of its pair is judged against what stays here
            ok = ~gone[owner]
            held[f] = (p[ok], n[ok])
    return _filter_rows(table, keep)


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
            certainty: Optional[str] = None, published_boxes_only: bool = False,
            max_ink_beyond_map: Optional[float] = None, include_ai_placed: bool = False) -> pa.Table:
    """The letters read on the canvases (letters/**/*.letters.parquet), one row per sign. `letter`: a Greek letter in
    any form ("ε", "Ε", "epsilon"), matched on the reading kept first, or on any letter the reader allows with
    `include_alternatives`. Boxes placed by AI agents (`placed_by_ai_from_edition`) are left out unless
    `include_ai_placed=True` is passed, matching how model maps stay out of `load()` by default; asked for and not in
    this copy of the data (the documented download leaves their files out with the model maps), they are refused with
    the command that fetches them. `published_boxes_only`
    keeps only boxes drawn by their author (`published`, `published_box_linked_to_announcement`), excluding both
    library-placed and AI-placed boxes.
    Beside its author's own word (`certainty`), every letter carries the library's figure where its contribution was
    measured against the ink map (`letter_checks`): `ink_beyond_map_share`, the share of its drawn ink where the map
    shows none (null where nothing was measured). `max_ink_beyond_map` leaves out the letters measured above it (a
    letter without a measure stays). A copy of the data without the table of the measure is refused for the letters of a zone the
    catalogue says was measured."""
    if include_ai_placed:
        _need_ai_placed_letters(root)
    parts = [pq.read_table(p).cast(LT.SCHEMA) for p in sorted((Path(root) / "letters").rglob("*.letters.parquet"))]
    t = pa.concat_tables(parts) if parts else LT.empty()
    t = LT.select(t, letter, include_alternatives, prize_3d, certainty, published_boxes_only, include_ai_placed)
    rv = letter_checks(root)
    if rv is None:                      # what was measured: the data root's catalogue, else the package's own copy
        cat = C.load(root) if (Path(root) / "catalogue.json").exists() else C.load()
        _need_letter_checks(root, _measured_zones(cat) & set(t.column("zone").to_pylist()))
    by = LC.by_box(rv) if rv is not None else {}
    found = [by.get((a, tuple(b or ()))) for a, b in zip(t.column("annotation").to_pylist(), t.column("box_yx").to_pylist())]
    share = [f["ink_beyond_map_share"] if f else None for f in found]
    t = t.append_column("ink_beyond_map_share", pa.array(share, pa.float32()))
    if max_ink_beyond_map is None:
        return t
    return t.filter(pa.array([s is None or not LC.beyond(s, max_ink_beyond_map) for s in share], pa.bool_()))
