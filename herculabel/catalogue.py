"""The catalogue: scrolls and their scans, zones (one source on one scroll), provenance categories, and the 3D Ink
Detection Prize rule. It is read from catalogue.json (shipped with the data and with this package)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent


MODEL_MAP_FILES = "model_map_files"


def load(path=None) -> dict:
    """The catalogue: `path` (a catalogue.json, or a data folder holding one), else the copy shipped with the package.
    The file lists the model maps' files apart (`model_map_files`, counted in `model_map_totals`), so that a reader
    written before them walks `files` and never meets them; here both lists come back as one, in `files`, and `query`
    leaves the model maps out unless they are asked for."""
    p = Path(path) if path is not None else HERE / "catalogue.json"
    if p.is_dir():
        p = p / "catalogue.json"
    return as_one(json.loads(p.read_text()))


def as_one(cat: dict) -> dict:
    """A catalogue read from its file, with the files listed apart joined to `files`."""
    if MODEL_MAP_FILES not in cat:
        return cat
    out = {k: v for k, v in cat.items() if k != MODEL_MAP_FILES}
    out["files"] = list(cat["files"]) + list(cat[MODEL_MAP_FILES])
    return out


def zone(cat: dict, zid: str) -> dict:
    for z in cat["zones"]:
        if z["id"] == zid:
            return z
    raise KeyError(f"unknown zone {zid!r}")


def is_grand_prize(cat: dict, scroll: str) -> bool:
    """On the Grand Prize list: either the volume says so or the catalogue's list names the scroll (a volume entry can
    never take a listed scroll off the list)."""
    v = cat["volumes"].get(scroll, {})
    return bool(v.get("gp")) or scroll in cat.get("grand_prize_scrolls", [])


def basis(z: dict):
    """How a zone's reserved_model "no" stands: "documented", or "inferred" when its evidence marks a reasoned step
    with [inferred]; None when the zone is not "no"."""
    if z.get("reserved_model") != "no":
        return None
    return "inferred" if "[inferred" in (z.get("reserved_model_evidence") or "") else "documented"


def reserved_floor(cat: dict, scroll: str) -> Optional[int]:
    """First slice of the reserved top third of a Grand Prize volume, floor(2Z/3); None off the Grand Prize list."""
    v = cat["volumes"][scroll]
    if not is_grand_prize(cat, scroll):
        return None
    if v["z_size"] is None:
        raise ValueError(f"{scroll}: Grand Prize volume with no recorded z size")
    return (2 * int(v["z_size"])) // 3


def prize_guard_z(cat: dict, scroll: str, margin: Optional[int] = None) -> Optional[int]:
    """Every point allowed for the 3D prize on this scroll lies strictly below this slice; None: no limit."""
    f = reserved_floor(cat, scroll)
    m = cat.get("prize_guard_margin_vx", 512) if margin is None else margin
    return None if f is None else f - int(m)


# physical series: the scans of one beam energy and voxel size live on their own shelf folder; a model trained on one
# series is not silently fed another (query.load reads the two prize settings, 8.64 um and 9.36 um, unless a series is named)
SERIES = {"8.64um": "prize_9um", "9.36um": "prize_9um", "2.40um": "fine_2.4um", "7.91um": "low_kev_7.91um"}
SERIES_NAMES = ("prize_9um", "fine_2.4um", "low_kev_7.91um")
DEFAULT_SERIES = "prize_9um"


def series_of(path: str) -> str:
    """The series of a shelf path (3d/<res>/..., 2d/<res>/..., letters/3d/<res>/...)."""
    parts = path.split("/")
    for part in parts[:3]:
        if part in SERIES:
            return SERIES[part]
    raise ValueError(f"{path}: no known resolution folder (one of {sorted(SERIES)})")


def series_of_um(um: float) -> str:
    """The series of a scan by its voxel size: 2.40 um (78 keV), 7.91 um (53 keV), 8.64 um and 9.36 um (the two settings of the prize scans)."""
    if 2.3 < um < 2.5:
        return "fine_2.4um"
    if 7.8 < um < 8.0:
        return "low_kev_7.91um"
    if 8.5 < um < 9.5:
        return "prize_9um"
    raise ValueError(f"no series for a {um} um scan")


def file_series(cat: dict, f: dict) -> str:
    """A catalogue file's series: from its shelf folder, or from its scroll's scan where the path has none."""
    try:
        return series_of(f["path"])
    except ValueError:
        return zone_series(cat, zone(cat, f["zone"]))


# The prize series holds two scan settings, told apart by voxel size and beam energy. Each has its own name, read
# alone when asked; "prize_9um" stays their union and the default.
PARTS = {"8.64um": "prize_8.64um", "9.36um": "prize_9.36um"}
PARTS_SCAN = {"prize_8.64um": {"um": 8.64, "kev": 116}, "prize_9.36um": {"um": 9.36, "kev": 113}}
PART_NAMES = tuple(PARTS_SCAN)


def part_of_um(um: float):
    """The scan setting of the prize series a voxel size belongs to (8.64 um at 116 keV, 9.36 um at 113 keV); None
    for a scan of another series."""
    if 8.5 < um < 9.0:
        return "prize_8.64um"
    if 9.0 <= um < 9.5:
        return "prize_9.36um"
    return None


def file_part(cat: dict, f: dict):
    """A catalogue file's scan setting within the prize series: from its shelf folder, or from its scroll's scan
    where the path has none; None outside the prize series."""
    for part in f["path"].split("/"):
        if part in SERIES:
            return PARTS.get(part)
    return part_of_um(zone_scan(cat, zone(cat, f["zone"]))["um"])


def file_in(cat: dict, f: dict, want: set) -> bool:
    """Whether a catalogue file is of the series or scan settings asked (`want`: the set `series_set` returns)."""
    return file_series(cat, f) in want or file_part(cat, f) in want


def file_label(cat: dict, f: dict, want: set) -> str:
    """The name a message gives a file's series: its scan setting when the caller asked by setting, else its series."""
    part = file_part(cat, f)
    return part if part and want & set(PART_NAMES) else file_series(cat, f)


def series_set(series) -> set:
    """A series name, a scan setting of the prize series ("prize_8.64um", "prize_9.36um"), a list of them, or "all"
    -> the set of names; ValueError for an unknown one."""
    names = set(SERIES_NAMES) if series == "all" else ({series} if isinstance(series, str) else set(series))
    bad = names - set(SERIES_NAMES) - set(PART_NAMES)
    if bad:
        raise ValueError(f"unknown series {sorted(bad)}; one of {SERIES_NAMES}, a scan setting of the prize series "
                         f"{PART_NAMES}, or 'all'")
    return names


def zone_scan(cat: dict, z: dict) -> dict:
    """The scan a zone's rows lie in: the one its `volume` names (the scroll's catalogued scan or one of its
    `other_volumes`), else the scroll's catalogued scan."""
    main = cat["volumes"][z["scroll"]]
    want = z.get("volume")
    if want is None or want == main["volume"]:
        return main
    for v in cat.get("other_volumes", {}).get(z["scroll"], []):
        if v["volume"] == want:
            return v
    raise KeyError(f"zone {z.get('id')}: scan {want} of {z['scroll']} is not catalogued")


def zone_series(cat: dict, z: dict) -> str:
    """The physical series of a zone: the series of its scan's voxel size."""
    return series_of_um(zone_scan(cat, z)["um"])


def scan_problems(cat: dict) -> list:
    """A zone whose scan is not catalogued, whose declared series is not its scan's, or a file on a shelf of another
    series than its zone's, or on the shelf of the other setting of the prize scans (8.64 um, 9.36 um): one line per
    problem."""
    out, series, um = [], {}, {}
    for z in cat["zones"]:
        zid = z.get("id") or "?"
        if z.get("scroll") not in cat["volumes"]:
            continue                                   # catalogue_problems names it
        try:
            s = zone_series(cat, z)
        except (KeyError, ValueError) as e:
            out.append(str(e))
            continue
        if z.get("series") not in (None, s):
            out.append(f"{zid}: series {z['series']!r} but its scan is {s!r}")
        series[zid], um[zid] = s, float(zone_scan(cat, z)["um"])
    for f in cat.get("files", []):
        s = series.get(f.get("zone"))
        try:
            fs = series_of(f["path"])
        except ValueError:
            continue                                   # a path with no resolution folder takes its zone's series
        if s is not None and fs != s:
            out.append(f"{f['path']}: on a {fs} shelf but zone {f['zone']} is {s}")
        elif s is not None:                            # the right series: the shelf of its scan's setting too
            folder = next(x for x in f["path"].split("/")[:3] if x in SERIES)
            want = part_of_um(um[f["zone"]])
            if want is not None and PARTS.get(folder) != want:
                out.append(f"{f['path']}: on the {folder} shelf but the scan of zone {f['zone']} is "
                           f"{um[f['zone']]} um ({want})")
    return out


RESERVED_MODEL = ("no", "not recorded", "yes")
SURFACE_SNAPPED = ("no", "not recorded", "yes")
# Categories whose labels a model made or helped make: such a zone names the model.
MODEL_MADE = ("model_assisted_strokes", "ai_proposed_strokes", "raw_winner_map", "model_labels")


def _model_problems(zid: str, z: dict, uses) -> list:
    """The models behind a zone's labels: a list (empty when none is recorded), each entry with its name, how it was
    used and its weights (the file, hash or commit the source gives, or "not recorded")."""
    out, models = [], z.get("models")
    if not isinstance(models, list):
        return [f"{zid}: models must be a list of the models behind the labels (empty when none is recorded)"]
    for m in models:
        if not (isinstance(m, dict) and str(m.get("name") or "").strip() and m.get("used_as") in uses
                and str(m.get("weights") or "").strip()):
            out.append(f"{zid}: each entry of models gives a name, used_as (one of {sorted(uses)}) and weights "
                       f"(the file, hash or commit, or 'not recorded'): {m!r}")
    if not isinstance(z.get("models_complete"), bool):
        out.append(f"{zid}: models_complete must be true (these are all the models, and each label's model is known) "
                   "or false")
    if not models and set(z.get("categories") or []) & set(MODEL_MADE):
        out.append(f"{zid}: its labels were made with a model ({sorted(set(z['categories']) & set(MODEL_MADE))}) and "
                   "it names no model in models")
    return out


def catalogue_problems(cat: dict) -> list:
    """What a zone of the catalogue lacks for the library to state its facts: one line per problem, empty when the
    catalogue is complete. Run on every pull request that changes catalogue.json."""
    out, seen = [], set()
    cats = set(cat["categories"])
    for z in cat["zones"]:
        zid = z.get("id") or "?"
        if zid in seen:
            out.append(f"{zid}: the id is used twice")
        seen.add(zid)
        if z.get("scroll") not in cat["volumes"]:
            out.append(f"{zid}: scroll {z.get('scroll')!r} has no catalogued scan (catalogue 'volumes')")
        if not str(z.get("winners") or "").strip():
            out.append(f"{zid}: no authors ('winners'): the library names who made every label")
        if not z.get("categories") or set(z["categories"]) - cats:
            out.append(f"{zid}: categories {z.get('categories')} must be among {sorted(cats)}")
        if not str(z.get("licence") or "").strip():
            out.append(f"{zid}: no licence")
        if not z.get("urls"):
            out.append(f"{zid}: no urls: where the labels were published")
        if z.get("reserved_model") not in RESERVED_MODEL:
            out.append(f"{zid}: reserved_model must be one of {RESERVED_MODEL}, with its evidence")
        elif z["reserved_model"] != "not recorded" and not str(z.get("reserved_model_evidence") or "").strip():
            out.append(f"{zid}: reserved_model {z['reserved_model']!r} needs its evidence")
        if not str(z.get("licence_spdx") or "").strip():
            out.append(f"{zid}: no licence_spdx: the licence as one identifier (e.g. MIT, CC-BY-NC-4.0, CC-BY-4.0; "
                       "NOASSERTION where the source states none)")
        out += _model_problems(zid, z, set(cat.get("model_uses") or ()))
        if z.get("surface_snapped") not in SURFACE_SNAPPED:
            out.append(f"{zid}: surface_snapped must be one of {SURFACE_SNAPPED}: whether the surface was moved onto "
                       "the written face before it was published")
        elif z["surface_snapped"] == "yes" and not str(z.get("surface_snap_method") or "").strip():
            out.append(f"{zid}: surface_snapped 'yes' needs surface_snap_method (the tool, with its link)")
        ac = z.get("author_caution")
        if ac is not None and not (isinstance(ac, str) and ac.strip()):
            out.append(f"{zid}: author_caution is the author's own dated, sourced caution about the zone (text), or "
                       "absent")
    return out + scan_problems(cat)
