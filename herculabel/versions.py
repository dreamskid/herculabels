"""Versions of each annotation.

An annotation is one source canvas or file: its rows (`3d/...parquet`), its 2D canvas folder when it has one, and the
measures attached to it (sheet geometry, packing, written side). Its id never changes: the file's stem (the
canvas name), or the zone id where several files share a stem (the team's `labels.parquet`). Its version goes up by
one whenever anything about it changes: the author's drawing (`drawing`), a new measure of its geometry (`geometry`), a
corrected statement of where it comes from (`provenance`: category, authors). Nothing is deleted: a file replaced by a new version moves to
`versions/<id>/v<n>/<its path>` and the old version's entry points there, so every version stays readable.
An author who redraws an annotation on another canvas gives its files other names: that is still the next version of
the same annotation (`supersede`), the catalogue's entry of the new rows file names it (`"annotation": <id>`), and
the files of the version before move under `versions/` like any replaced file.

`versions.json` at the data root holds, per annotation, every version with its date, author of the change, the
repository commit of the code that made it, what changed and the files it reads. Loads take the latest version of
each annotation or a version pinned per annotation (`query.load(root, versions={"chen-20250628074500": 2})`); every
loaded row carries `annotation`, `annotation_version` and `geometry_version`, so a training records what it read."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

from . import catalogue as C

FORMAT = "herculabels versions 1"
CHANGES = ("initial", "drawing", "geometry", "provenance")
CANVAS_MASKS = ("ink.png", "vouched.png")   # the files of a 2D canvas checked one by one


def ids(cat: dict) -> Dict[str, str]:
    """File path -> annotation id: the file's stem, or its zone id where the stem is not unique."""
    stems = Counter(Path(f["path"]).stem for f in cat["files"])
    out = {}
    for f in cat["files"]:
        stem = Path(f["path"]).stem
        out[f["path"]] = f.get("annotation") or (stem if stems[stem] == 1 else f["zone"])
    if len(set(out.values())) != len(out):
        dup = [a for a, n in Counter(out.values()).items() if n > 1]
        raise ValueError(f"annotation ids used twice: {dup}")
    return out


def sha256(p: Path) -> Optional[str]:
    if not p.is_file():
        return None
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _rel(rows_path: str, prefix: str, suffix: str) -> str:
    return f"{prefix}/{rows_path[:-len('.parquet')]}{suffix}"


def files_of(root: Path, f: dict) -> Dict[str, dict]:
    """The files of one catalogue entry that exist at the data root, by role."""
    p = f["path"]
    cand = {"rows": p,
            "canvas_2d": "2d/" + p[len("3d/"):-len(".parquet")] if p.startswith("3d/") else None,
            "geometry": _rel(p, "geometry", ".geometry.parquet"),
            "packing": _rel(p, "geometry", ".packing.parquet"),
            "written_side": f.get("written_side_sidecar") or _rel(p, "written_side", ".side.parquet"),
            "scores": _rel(p, "scores", ".scores.parquet")}       # a model map's own 0-255 score of every point
    out = {}
    for role, rel in cand.items():
        if rel and (root / rel).exists():
            out[role] = {"path": rel, "sha256": sha256(root / rel)}
            if (root / rel).is_dir():
                out[role]["contents"] = masks_of(root / rel)
    return out


def masks_of(folder: Path) -> Dict[str, str]:
    return {m: sha256(folder / m) for m in CANVAS_MASKS if (folder / m).is_file()}


def initial(root, date: str, by: str, commit: str, geometry_version: Optional[int] = 1,
            geometry_versions: Optional[dict] = None, cat: Optional[dict] = None) -> dict:
    """Version 1 of every annotation of the catalogue, with the files it has today."""
    root = Path(root)
    cat = cat or C.load(root)
    ann = {}
    for path, aid in ids(cat).items():
        f = next(x for x in cat["files"] if x["path"] == path)
        fs = files_of(root, f)
        ann[aid] = {"zone": f["zone"], "versions": [{
            "version": 1, "date": date, "by": by, "commit": commit, "changes": ["initial"],
            "note": "the library as first published", "files": fs,
            "geometry_version": geometry_version if "geometry" in fs else None}]}
    return {"format": FORMAT, "geometry_versions": geometry_versions or {}, "annotations": ann}


def add(root, vs: dict, cat: dict, aid: str, date: str, by: str, commit: str, note: str = "",
        geometry_version: Optional[int] = None) -> dict:
    """Version 1 of an annotation added after the first release (its file already in `cat`), with the files it has
    at the data root; every other annotation is left as it is. ValueError if `aid` is already listed. versions.json
    is saved."""
    if aid in vs["annotations"]:
        raise ValueError(f"{aid} is already listed: a change to it is a new version (bump)")
    root = Path(root)
    path = next((p for p, a in ids(cat).items() if a == aid), None)
    if path is None:
        raise ValueError(f"{aid} is not in the catalogue")
    f = next(x for x in cat["files"] if x["path"] == path)
    fs = files_of(root, f)
    vs["annotations"][aid] = {"zone": f["zone"], "versions": [{
        "version": 1, "date": date, "by": by, "commit": commit, "changes": ["initial"], "note": note, "files": fs,
        "geometry_version": geometry_version if "geometry" in fs else None}]}
    save(root, vs)
    return vs["annotations"][aid]["versions"][0]


def save(root, vs: dict) -> Path:
    """versions.json written whole or not at all: to a file beside it first, which then takes its place. Where
    versions.json is a link to a record kept elsewhere, that record is the one written and the link stays."""
    p = Path(root) / "versions.json"
    real = p.resolve() if p.is_symlink() else p
    text = json.dumps(vs, indent=1, sort_keys=True)
    tmp = real.with_name(f".versions.json.{os.getpid()}.tmp")
    try:
        tmp.write_text(text)
        os.replace(tmp, real)
    finally:
        if tmp.exists():
            tmp.unlink()
    return p


def load(root) -> dict:
    """versions.json of the data root; without one, version 1 of every annotation, as the catalogue lists it, with the
    geometry and packing sidecars found on disk beside it (geometry/<rows path>.geometry.parquet)."""
    root = Path(root)
    p = root / "versions.json"
    if p.exists():
        return json.loads(p.read_text())
    cat = C.load(root)
    aid_of = ids(cat)

    def files_on_disk(path: str) -> dict:
        out = {"rows": {"path": path, "sha256": None}}
        for role in ("geometry", "packing"):
            side = f"geometry/{path[:-len('.parquet')]}.{role}.parquet"
            if (root / side).exists():
                out[role] = {"path": side, "sha256": None}
        return out

    return {"format": FORMAT, "geometry_versions": {}, "annotations": {
        aid_of[f["path"]]: {"zone": f["zone"], "versions": [{"version": 1, "changes": ["initial"],
                                                            "geometry_version": None, "files": files_on_disk(f["path"])}]}
        for f in cat["files"]}}


def latest(vs: dict, aid: str) -> int:
    return vs["annotations"][aid]["versions"][-1]["version"]


def entry(vs: dict, aid: str, version: Optional[int] = None) -> dict:
    """One version of an annotation (the latest when version is None). KeyError for an unknown id or version."""
    if aid not in vs["annotations"]:
        raise KeyError(f"unknown annotation {aid!r}")
    vv = vs["annotations"][aid]["versions"]
    if version is None:
        return vv[-1]
    for e in vv:
        if e["version"] == version:
            return e
    raise KeyError(f"annotation {aid!r} has no version {version} (latest {vv[-1]['version']})")


def bump(root, vs: dict, aid: str, change: str, by: str, date: str, commit: str, note: str = "",
         replace: Optional[Dict[str, Path]] = None, add: Optional[Dict[str, str]] = None,
         geometry_version: Optional[int] = None) -> int:
    """A new version of `aid`. replace: role -> a file (or folder) holding the new content; the current one moves to
    versions/<aid>/v<n>/ and the new content takes its place. add: role -> a path at the data root already written
    (a new measure). Refused before any file moves when a new content, a current file or a path of `add` is not
    there, or when the current version is already kept under versions/. Returns the new version number;
    versions.json is saved."""
    if change not in CHANGES[1:]:
        raise ValueError(f"change {change!r}: one of {CHANGES[1:]}")
    root = Path(root)
    replace = {k: Path(v) for k, v in (replace or {}).items()}
    old = entry(vs, aid)
    n = old["version"]
    missing = [r for r in replace if r not in old["files"]]
    if missing:
        raise ValueError(f"{aid}: nothing to replace for {missing}; give new roles in `add`")
    for role, src in replace.items():                    # everything is looked at before any file moves
        rel = old["files"][role]["path"]
        if not src.exists():
            raise FileNotFoundError(f"{src}: the new content of {role} is not there; nothing was moved")
        if not (root / rel).exists():
            raise FileNotFoundError(f"{root / rel}: the current {role} of {aid} is not there; nothing was moved")
        if (root / f"versions/{aid}/v{n}/{rel}").exists():
            raise FileExistsError(f"{root / f'versions/{aid}/v{n}/{rel}'}: version {n} of {aid} is already kept "
                                  "there; nothing was moved")
    for role, rel in (add or {}).items():
        if not (root / rel).exists():
            raise FileNotFoundError(f"{root / rel}: the new {role} of {aid} is not there; nothing was moved")
    files = json.loads(json.dumps(old["files"]))
    for role, src in replace.items():
        rel = old["files"][role]["path"]
        kept = f"versions/{aid}/v{n}/{rel}"
        (root / kept).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(root / rel), str(root / kept))
        for e in vs["annotations"][aid]["versions"]:    # every version that read this content now reads it there
            if e["files"].get(role, {}).get("path") == rel:
                e["files"][role]["path"] = kept
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(str(src), str(root / rel))
        files[role] = {"path": rel, "sha256": sha256(root / rel)}
        if (root / rel).is_dir():
            files[role]["contents"] = masks_of(root / rel)
    for role, rel in (add or {}).items():
        files[role] = {"path": rel, "sha256": sha256(root / rel)}
        if (root / rel).is_dir():
            files[role]["contents"] = masks_of(root / rel)
    vs["annotations"][aid]["versions"].append({
        "version": n + 1, "date": date, "by": by, "commit": commit, "changes": [change], "note": note,
        "geometry_version": old.get("geometry_version") if geometry_version is None else geometry_version,
        "files": files})
    save(root, vs)
    return n + 1


def supersede(root, vs: dict, cat: dict, aid: str, by: str, date: str, commit: str, note: str = "",
              change: str = "drawing", geometry_version: Optional[int] = None) -> int:
    """A new version of `aid` under other file names: its author redrew it on another canvas. The catalogue already
    lists the new rows file with `"annotation": aid` (its stem is no longer the id), and the new files are at the data
    root. Every file of the current version moves to versions/<aid>/v<n>/ and stays readable, the letters published
    with the old canvas too (letters/<old rows>.letters.parquet: the versions that read the old rows name them); the
    new version reads the files found beside the new rows file. Refused, before any file moves, when no file of the
    catalogue names the annotation or when that file is the one the current version reads (a change in place is
    `bump`). Returns the new version number; versions.json is saved."""
    if change not in CHANGES[1:]:
        raise ValueError(f"change {change!r}: one of {CHANGES[1:]}")
    root = Path(root)
    old = entry(vs, aid)
    n = old["version"]
    path = next((p for p, a in ids(cat).items() if a == aid), None)
    if path is None:
        raise ValueError(f"{aid}: no file of the catalogue names this annotation")
    if path == old["files"]["rows"]["path"]:
        raise ValueError(f"{aid}: the catalogue lists the file version {n} reads; a change in place is a bump")
    files = files_of(root, next(f for f in cat["files"] if f["path"] == path))
    if "rows" not in files:
        raise FileNotFoundError(root / path)
    old_rows = old["files"]["rows"]["path"]
    for f in old["files"].values():
        rel = f["path"]
        if rel.startswith("versions/"):
            continue
        kept = f"versions/{aid}/v{n}/{rel}"
        (root / kept).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(root / rel), str(root / kept))
        for e in vs["annotations"][aid]["versions"]:    # every version that read this content now reads it there
            for g in e["files"].values():
                if g["path"] == rel:
                    g["path"] = kept
    letters = "letters/" + old_rows[:-len(".parquet")] + ".letters.parquet"
    if not old_rows.startswith("versions/") and (root / letters).is_file():
        kept = f"versions/{aid}/v{n}/{letters}"
        (root / kept).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(root / letters), str(root / kept))
        for e in vs["annotations"][aid]["versions"]:
            if e["files"]["rows"]["path"] == old["files"]["rows"]["path"]:
                e["files"]["letters"] = {"path": kept, "sha256": sha256(root / kept)}
    vs["annotations"][aid]["versions"].append({
        "version": n + 1, "date": date, "by": by, "commit": commit, "changes": [change], "note": note,
        "geometry_version": geometry_version if "geometry" in files else None, "files": files})
    save(root, vs)
    return n + 1


def check(root, vs: dict) -> List[str]:
    """Problems (empty: good): a file of a version that is missing, or whose content differs from what the version
    recorded (a file overwritten without a new version)."""
    root = Path(root)
    out = []
    for aid, a in vs["annotations"].items():
        for e in a["versions"]:
            for role, f in e["files"].items():
                p = root / f["path"]
                if not p.exists():
                    out.append(f"{aid} v{e['version']}: {role} {f['path']} is missing")
                    continue
                if f.get("sha256") and sha256(p) != f["sha256"]:
                    out.append(f"{aid} v{e['version']}: {role} {f['path']} changed without a new version")
                for m, h in (f.get("contents") or {}).items():
                    if not (p / m).is_file():
                        out.append(f"{aid} v{e['version']}: {role} {f['path']}/{m} is missing")
                    elif sha256(p / m) != h:
                        out.append(f"{aid} v{e['version']}: {role} {f['path']}/{m} changed without a new version")
    return out


GEOMETRY_V1 = {"1": {"date": "2026-12-19", "what": (
    "per point: both faces of the annotated sheet, its thickness, the neighbouring sheets and the gaps, air or packed "
    "against the written face; per stroke: the written face read once (face_offset, face_basis)")}}


def main(argv=None) -> int:
    """python -m herculabel.versions init ROOT --date D --by WHO --commit C   (version 1 of every annotation)
    python -m herculabel.versions record-masks ROOT                         (hashes of each canvas's masks, once)
    python -m herculabel.versions check ROOT                                (files missing or changed: exit 1)"""
    import argparse
    import sys
    a = argparse.ArgumentParser(description=main.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("action", choices=["init", "check", "record-masks"])
    a.add_argument("root")
    for k in ("date", "by", "commit"):
        a.add_argument("--" + k)
    o = a.parse_args(sys.argv[1:] if argv is None else argv)
    root = Path(o.root)
    if o.action == "init":
        if (root / "versions.json").exists():
            raise SystemExit(f"{root / 'versions.json'} exists: versions are never restarted")
        if not (o.date and o.by and o.commit):
            raise SystemExit("init needs --date, --by and --commit")
        vs = initial(root, o.date, o.by, o.commit, geometry_version=1, geometry_versions=GEOMETRY_V1)
        save(root, vs)
        print(json.dumps({"annotations": len(vs["annotations"])}))
        return 0
    if o.action == "record-masks":
        vs = load(root)
        n = 0
        for a in vs["annotations"].values():
            for e in a["versions"]:
                f = e["files"].get("canvas_2d")
                if f and "contents" not in f:
                    f["contents"] = masks_of(root / f["path"])
                    n += 1
        save(root, vs)
        print(json.dumps({"canvas entries": n}))
        return 0
    bad = check(root, load(root))
    print("\n".join(bad) or "versions: every file present and unchanged")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
