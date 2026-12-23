"""Tests of per-annotation versions and of the review layer: ids, v1 everywhere, a new version keeps the old files
readable, pinned loads, the version columns on every row, and ink kept only where a reviewer saw it."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from herculabel import query as Q  # noqa: E402
from herculabel import records as R  # noqa: E402
from herculabel import versions as V  # noqa: E402

CAT = {
    "categories": {"hand_strokes": {"labels": ["ink", "no_ink"], "what": "drawn"}},
    "volumes": {"PHercB": {"volume": "222", "um": 9.362, "kev": 113, "z_size": None, "gp": False}},
    "prize_guard_margin_vx": 10,
    "grand_prize_scrolls": [],
    "zones": [{"id": "za", "scroll": "PHercB", "categories": ["hand_strokes"], "reserved_model": "no",
               "reserved_model_basis": "documented"},
              {"id": "zt", "scroll": "PHercB", "categories": ["hand_strokes"], "reserved_model": "no",
               "reserved_model_basis": "documented"}],
    "files": [],
}
SCALE = 0.25           # one grid point every 4 canvas pixels
HEIGHT, WIDTH = 200, 240        # canvas size in pixels


def flat_surface(tilt=0.0):
    i, j = np.mgrid[0:HEIGHT // 4 + 1, 0:WIDTH // 4 + 1].astype(np.float64)
    y, x = i / SCALE, j / SCALE
    return np.stack([10.0 + tilt * y, y, x], -1)


def write_surface(folder, zyx):
    import tifffile
    folder.mkdir(parents=True, exist_ok=True)
    for k, name in enumerate(("z.tif", "y.tif", "x.tif")):
        tifffile.imwrite(folder / name, zyx[..., k].astype(np.float32))
    (folder / "meta.json").write_text(json.dumps({"scale": [SCALE, SCALE]}))


def ink_image():
    ink = np.zeros((HEIGHT, WIDTH), bool)
    ink[50:55, 20:151] = True          # stroke 1: a bar across three cells of 58 px
    ink[100:171, 200:205] = True       # stroke 2: a bar down two cells
    return ink


def polyline_row(yx, sid, label="ink", zone="za", canvas="cv-one"):
    zyx = np.column_stack([np.full(len(yx), 9.5), yx[:, 0], yx[:, 1]])   # flat surface, ink 0.5 vx below
    return {"scroll": "PHercB", "volume": "222", "scribble_id": sid, "label": label, "grown": False,
            "parent_id": None, "points_zyx": zyx.tolist(), "normals_zyx": [[1.0, 0.0, 0.0]] * len(yx),
            "canvas": canvas, "category": "hand_strokes", "zone": zone}


def build_root(tmp: Path) -> Path:
    """A data root with two annotations of zone za (cv-one drawn on a canvas with a surface, cv-two without) and a
    team file named labels.parquet in zone zt."""
    from PIL import Image
    root = tmp / "root"
    cat = json.loads(json.dumps(CAT))
    bar = np.column_stack([np.full(44, 52.0), np.arange(20.0, 152.0, 3.0)])
    down = np.column_stack([np.arange(100.0, 171.0, 3.0), np.full(24, 202.0)])
    blank = np.column_stack([np.full(20, 150.0), np.arange(20.0, 80.0, 3.0)])
    files = {"3d/9.36um/PHercB/za/cv-one.parquet": [polyline_row(bar, "s1"), polyline_row(down, "s2"),
                                                     polyline_row(blank, "b1", "no_ink")],
             "3d/9.36um/PHercB/za/cv-two.parquet": [polyline_row(bar, "t1", canvas="cv-two")],
             "3d/9.36um/PHercB/zt/labels.parquet": [polyline_row(down, "u1", zone="zt", canvas="labels")]}
    for rel, rows in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(R.from_rows(cat, rows), root / rel)
        cat["files"].append({"path": rel, "zone": rel.split("/")[3], "rows": len(rows)})
    two_d = root / "2d/9.36um/PHercB/za/cv-one"
    two_d.mkdir(parents=True)
    Image.fromarray((ink_image() * 255).astype(np.uint8)).save(two_d / "ink.png")
    write_surface(two_d / "surface", flat_surface())
    (root / "catalogue.json").write_text(json.dumps(cat))
    return root


def pa_eq(t, col, v):
    import pyarrow.compute as pc
    return pc.equal(t.column(col), v)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        self.vs = V.initial(self.root, date="2026-12-20", by="library", commit="abc1234",
                            geometry_version=None)
        V.save(self.root, self.vs)

    def tearDown(self):
        shutil.rmtree(self.tmp)

class Ids(Base):
    def test_stem_unless_repeated_then_zone(self):
        cat = json.loads((self.root / "catalogue.json").read_text())
        ids = V.ids(cat)
        self.assertEqual(ids["3d/9.36um/PHercB/za/cv-one.parquet"], "cv-one")
        cat["files"].append({"path": "3d/9.36um/PHercB/za/labels.parquet", "zone": "za"})
        ids = V.ids(cat)
        self.assertEqual(ids["3d/9.36um/PHercB/zt/labels.parquet"], "zt")
        self.assertEqual(ids["3d/9.36um/PHercB/za/labels.parquet"], "za")


class Versions(Base):
    def test_everything_starts_at_v1_with_its_files(self):
        e = V.entry(self.vs, "cv-one")
        self.assertEqual(e["version"], 1)
        self.assertEqual(e["changes"], ["initial"])
        self.assertEqual(e["files"]["rows"]["path"], "3d/9.36um/PHercB/za/cv-one.parquet")
        self.assertEqual(e["files"]["canvas_2d"]["path"], "2d/9.36um/PHercB/za/cv-one")
        self.assertNotIn("canvas_2d", V.entry(self.vs, "cv-two")["files"])
        self.assertEqual(V.check(self.root, self.vs), [])

    def test_no_versions_file_means_v1_everywhere(self):
        (self.root / "versions.json").unlink()
        vs = V.load(self.root)
        self.assertEqual(V.latest(vs, "cv-two"), 1)

    def test_rows_carry_their_versions(self):
        t = Q.load(self.root)
        self.assertEqual(set(t.column("annotation").to_pylist()), {"cv-one", "cv-two", "labels"})
        self.assertEqual(set(t.column("annotation_version").to_pylist()), {1})
        self.assertIn("geometry_version", t.column_names)
        self.assertEqual(Q.versions_read(t), {"cv-one": 1, "cv-two": 1, "labels": 1})

    def test_a_new_drawing_keeps_the_old_one_readable(self):
        new = self.tmp / "new.parquet"
        cat = json.loads((self.root / "catalogue.json").read_text())
        rows = [polyline_row(np.array([[60.0, 30.0], [60.0, 33.0]]), "t9", canvas="cv-two")]
        pq.write_table(R.from_rows(cat, rows), new)
        n = V.bump(self.root, self.vs, "cv-two", "drawing", by="author", date="2026-12-21", commit="def5678",
                   note="the author corrected a stroke", replace={"rows": new})
        self.assertEqual(n, 2)
        old = V.entry(self.vs, "cv-two", 1)["files"]["rows"]["path"]
        self.assertTrue(old.startswith("versions/cv-two/v1/"))
        self.assertTrue((self.root / old).exists())
        self.assertEqual(V.check(self.root, self.vs), [])
        latest = Q.load(self.root, zones=["za"])
        self.assertIn("t9", latest.column("scribble_id").to_pylist())
        pinned = Q.load(self.root, zones=["za"], versions={"cv-two": 1})
        self.assertNotIn("t9", pinned.column("scribble_id").to_pylist())
        self.assertIn("t1", pinned.column("scribble_id").to_pylist())
        self.assertEqual(Q.versions_read(pinned)["cv-two"], 1)

    def test_a_pinned_version_that_was_not_downloaded_says_how_to_fetch_it(self):
        """The documented download leaves versions/ out: the latest version of everything loads without it, and a pin
        on an earlier one names the command that fetches that annotation's earlier files."""
        new = self.tmp / "new.parquet"
        shutil.copy(self.root / "3d/9.36um/PHercB/za/cv-two.parquet", new)
        V.bump(self.root, self.vs, "cv-two", "provenance", by="library", date="d", commit="c", replace={"rows": new})
        shutil.rmtree(self.root / "versions")
        self.assertEqual(Q.versions_read(Q.load(self.root, zones=["za"]))["cv-two"], 2)
        with self.assertRaises(FileNotFoundError) as cm:
            Q.load(self.root, zones=["za"], versions={"cv-two": 1})
        self.assertIn('--include "versions/cv-two/*"', str(cm.exception))
        self.assertIn("huggingface-cli download Dreamskid/herculabels --repo-type dataset", str(cm.exception))

    def test_unknown_pins_are_refused(self):
        with self.assertRaises(KeyError):
            Q.load(self.root, versions={"nope": 1})
        with self.assertRaises(KeyError):
            Q.load(self.root, versions={"cv-one": 7})

    def test_an_overwrite_without_a_version_is_caught(self):
        p = self.root / "3d/9.36um/PHercB/za/cv-two.parquet"
        p.write_bytes(p.read_bytes() + b"x")
        self.assertTrue(any("cv-two" in s for s in V.check(self.root, self.vs)))

    def test_a_changed_mask_of_the_canvas_is_caught(self):
        """The 2D canvas defines the review pieces: its ink.png and vouched.png are checked file by file."""
        from PIL import Image
        e = V.entry(self.vs, "cv-one")
        self.assertIn("ink.png", e["files"]["canvas_2d"]["contents"])
        ink = ink_image()
        ink[10, 10] = True
        Image.fromarray((ink * 255).astype(np.uint8)).save(self.root / "2d/9.36um/PHercB/za/cv-one/ink.png")
        self.assertTrue(any("ink.png" in p for p in V.check(self.root, self.vs)))

    def test_provenance_change_is_a_version(self):
        new = self.tmp / "new.parquet"
        shutil.copy(self.root / "3d/9.36um/PHercB/za/cv-two.parquet", new)
        n = V.bump(self.root, self.vs, "cv-two", "provenance", by="library", date="d", commit="c",
                   note="category corrected", replace={"rows": new})
        self.assertEqual((n, V.entry(self.vs, "cv-two")["changes"]), (2, ["provenance"]))

    def test_a_replacement_that_is_not_there_moves_nothing(self):
        """A new version whose new content cannot be found is refused before any file moves: the live file stays,
        nothing appears under versions/, the register is as it was, on disk and in memory."""
        live = self.root / "3d/9.36um/PHercB/za/cv-two.parquet"
        before, register = live.read_bytes(), (self.root / "versions.json").read_text()
        memory = json.dumps(self.vs, sort_keys=True)
        new = self.tmp / "new.parquet"
        shutil.copy(live, new)
        for kw in ({"replace": {"rows": self.tmp / "DOES_NOT_EXIST.parquet"}},
                   {"replace": {"rows": new}, "add": {"geometry": "geometry/not/there.geometry.parquet"}}):
            with self.assertRaises(FileNotFoundError):
                V.bump(self.root, self.vs, "cv-two", "provenance", by="library", date="d", commit="c", **kw)
            self.assertEqual(live.read_bytes(), before)
            self.assertFalse((self.root / "versions" / "cv-two").exists())
            self.assertEqual((self.root / "versions.json").read_text(), register)
            self.assertEqual(json.dumps(self.vs, sort_keys=True), memory)
            self.assertEqual(V.check(self.root, self.vs), [])

    def test_a_folder_added_is_recorded_file_by_file(self):
        """A canvas folder given as a new role is recorded like one given at version 1: with the hash of each mask."""
        from PIL import Image
        d = self.root / "2d/9.36um/PHercB/za/cv-two"
        d.mkdir(parents=True)
        Image.fromarray((ink_image() * 255).astype(np.uint8)).save(d / "ink.png")
        V.bump(self.root, self.vs, "cv-two", "provenance", by="library", date="d", commit="c",
               add={"canvas_2d": "2d/9.36um/PHercB/za/cv-two"})
        self.assertIn("ink.png", V.entry(self.vs, "cv-two")["files"]["canvas_2d"]["contents"])
        self.assertEqual(V.check(self.root, self.vs), [])

    def test_a_missing_canvas_folder_is_named_not_a_crash(self):
        shutil.rmtree(self.root / "2d/9.36um/PHercB/za/cv-one")
        problems = [p for p in V.check(self.root, self.vs) if "cv-one" in p and "canvas_2d" in p]
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("missing", problems[0])

    def test_a_mask_taken_out_of_its_canvas_is_named(self):
        (self.root / "2d/9.36um/PHercB/za/cv-one/ink.png").unlink()
        self.assertTrue(any("ink.png" in p and "missing" in p for p in V.check(self.root, self.vs)))

    def test_the_register_is_written_whole_or_not_at_all(self):
        """A register that cannot be written (a value JSON does not hold) leaves the one on disk as it was, and no
        half-written file beside it."""
        register = (self.root / "versions.json").read_text()
        broken = json.loads(register)
        broken["annotations"]["cv-one"]["versions"][0]["note"] = {1, 2}
        with self.assertRaises(TypeError):
            V.save(self.root, broken)
        self.assertEqual((self.root / "versions.json").read_text(), register)
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if "versions.json" in p.name), ["versions.json"])
        V.save(self.root, self.vs)
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if "versions.json" in p.name), ["versions.json"])


class Superseded(Base):
    """An author redraws an annotation on another canvas, under another file name: it is a new version of the same
    annotation. Nothing is deleted: the old files move under versions/ and a pinned load still reads them."""

    NEW = "3d/9.36um/PHercB/za/cv-one-wide.parquet"

    def redraw(self, annotation="cv-one"):
        from PIL import Image
        cat = json.loads((self.root / "catalogue.json").read_text())
        rows = [polyline_row(np.array([[60.0, 30.0], [60.0, 33.0], [60.0, 36.0]]), "w1", canvas="cv-one-wide"),
                polyline_row(np.array([[90.0, 30.0], [90.0, 33.0]]), "w2", canvas="cv-one-wide")]
        pq.write_table(R.from_rows(cat, rows), self.root / self.NEW)
        two_d = self.root / "2d/9.36um/PHercB/za/cv-one-wide"
        two_d.mkdir(parents=True)
        Image.fromarray((ink_image() * 255).astype(np.uint8)).save(two_d / "ink.png")
        write_surface(two_d / "surface", flat_surface())
        old = next(f for f in cat["files"] if f["path"].endswith("/cv-one.parquet"))
        old.update(path=self.NEW, rows=len(rows))
        if annotation:
            old["annotation"] = annotation
        (self.root / "catalogue.json").write_text(json.dumps(cat))
        return cat

    def test_the_new_canvas_is_the_next_version_and_the_old_one_stays_readable(self):
        cat = self.redraw()
        self.assertEqual(V.ids(cat)[self.NEW], "cv-one")
        n = V.supersede(self.root, self.vs, cat, "cv-one", by="author", date="2026-12-22", commit="def5678",
                        note="redrawn on a wider canvas")
        self.assertEqual(n, 2)
        v1, v2 = V.entry(self.vs, "cv-one", 1), V.entry(self.vs, "cv-one")
        self.assertEqual({r: f["path"] for r, f in v1["files"].items()},
                         {"rows": "versions/cv-one/v1/3d/9.36um/PHercB/za/cv-one.parquet",
                          "canvas_2d": "versions/cv-one/v1/2d/9.36um/PHercB/za/cv-one"})
        self.assertTrue((self.root / v1["files"]["rows"]["path"]).is_file())
        self.assertTrue((self.root / v1["files"]["canvas_2d"]["path"] / "ink.png").is_file())
        self.assertFalse((self.root / "3d/9.36um/PHercB/za/cv-one.parquet").exists())
        self.assertFalse((self.root / "2d/9.36um/PHercB/za/cv-one").exists())
        self.assertEqual((v2["version"], v2["changes"], v2["note"], v2["by"]),
                         (2, ["drawing"], "redrawn on a wider canvas", "author"))
        self.assertEqual({r: f["path"] for r, f in v2["files"].items()},
                         {"rows": self.NEW, "canvas_2d": "2d/9.36um/PHercB/za/cv-one-wide"})
        self.assertIn("ink.png", v2["files"]["canvas_2d"]["contents"])
        self.assertEqual(V.check(self.root, self.vs), [])
        self.assertEqual(json.loads((self.root / "versions.json").read_text()), self.vs)       # saved

    def test_loads_read_the_new_canvas_and_a_pin_reads_the_old_one(self):
        cat = self.redraw()
        V.supersede(self.root, self.vs, cat, "cv-one", by="author", date="2026-12-22", commit="def5678")
        t = Q.load(self.root, zones=["za"])
        mine = t.filter(pa_eq(t, "annotation", "cv-one"))
        self.assertEqual(sorted(mine.column("scribble_id").to_pylist()), ["w1", "w2"])
        self.assertEqual(set(mine.column("annotation_version").to_pylist()), {2})
        self.assertEqual(set(mine.column("source_file").to_pylist()), {self.NEW})
        p = Q.load(self.root, zones=["za"], versions={"cv-one": 1})
        mine = p.filter(pa_eq(p, "annotation", "cv-one"))
        self.assertEqual(sorted(mine.column("scribble_id").to_pylist()), ["b1", "s1", "s2"])
        self.assertEqual(Q.versions_read(p)["cv-one"], 1)

    def test_the_measures_found_beside_the_new_rows_join_the_version(self):
        cat = self.redraw()
        geo = self.root / "geometry" / (self.NEW[:-len(".parquet")] + ".geometry.parquet")
        geo.parent.mkdir(parents=True)
        geo.write_bytes(b"measures")
        V.supersede(self.root, self.vs, cat, "cv-one", by="library", date="d", commit="c", geometry_version=2)
        e = V.entry(self.vs, "cv-one")
        self.assertEqual(e["files"]["geometry"]["path"], str(geo.relative_to(self.root)))
        self.assertEqual(e["geometry_version"], 2)
        self.assertEqual(V.check(self.root, self.vs), [])

    def test_a_pinned_old_canvas_joins_its_own_geometry(self):
        """The measures of the old canvas moved with it: a pinned load joins them, a default load never does."""
        Joins.geometry_sidecar(self)
        V.supersede(self.root, self.vs, self.redraw(), "cv-one", by="author", date="d", commit="c")
        self.assertEqual(V.entry(self.vs, "cv-one", 1)["files"]["geometry"]["path"],
                         "versions/cv-one/v1/geometry/3d/9.36um/PHercB/za/cv-one.geometry.parquet")
        p = Q.with_geometry(self.root, Q.load(self.root, zones=["za"], versions={"cv-one": 1}))
        mine = p.filter(pa_eq(p, "annotation", "cv-one"))
        self.assertEqual(set(mine.column("source_file").to_pylist()),      # the path it had when it was current
                         {"3d/9.36um/PHercB/za/cv-one.parquet"})
        for r, off in zip(mine.column("source_row").to_pylist(), mine.column("face_offset").to_pylist()):
            self.assertEqual(off, [float(r * 1000 + k) for k in range(len(off))])
        t = Q.with_geometry(self.root, Q.load(self.root, zones=["za"]))
        mine = t.filter(pa_eq(t, "annotation", "cv-one"))
        self.assertEqual(sorted(mine.column("scribble_id").to_pylist()), ["w1", "w2"])
        self.assertTrue(all(v is None for v in mine.column("face_offset").to_pylist()))   # not measured yet

    def test_the_letters_published_with_the_old_canvas_are_kept_with_it(self):
        """The letter boxes of the old canvas are data too: they move with it and the versions that read the old rows
        name them; the new canvas's letters are not touched."""
        old_letters = self.root / "letters/3d/9.36um/PHercB/za/cv-one.letters.parquet"
        new_letters = self.root / ("letters/" + self.NEW[:-len(".parquet")] + ".letters.parquet")
        old_letters.parent.mkdir(parents=True)
        old_letters.write_bytes(b"letters of the first canvas")
        new_letters.write_bytes(b"letters of the wide canvas")
        V.supersede(self.root, self.vs, self.redraw(), "cv-one", by="author", date="d", commit="c")
        v1, v2 = V.entry(self.vs, "cv-one", 1), V.entry(self.vs, "cv-one")
        kept = "versions/cv-one/v1/letters/3d/9.36um/PHercB/za/cv-one.letters.parquet"
        self.assertEqual(v1["files"]["letters"]["path"], kept)
        self.assertEqual((self.root / kept).read_bytes(), b"letters of the first canvas")
        self.assertFalse(old_letters.exists())
        self.assertNotIn("letters", v2["files"])               # rebuilt at every release, not a versioned file
        self.assertEqual(new_letters.read_bytes(), b"letters of the wide canvas")
        self.assertEqual(V.check(self.root, self.vs), [])

    def test_refused_before_any_file_moves(self):
        cat = json.loads((self.root / "catalogue.json").read_text())
        before = json.loads(json.dumps(self.vs))
        with self.assertRaises(ValueError):                   # the catalogue still lists the file this version reads
            V.supersede(self.root, self.vs, cat, "cv-one", by="a", date="d", commit="c")
        with self.assertRaises(ValueError):                   # no file of the catalogue names this annotation
            V.supersede(self.root, self.vs, self.redraw(annotation=None), "cv-one", by="a", date="d", commit="c")
        with self.assertRaises(ValueError):
            V.supersede(self.root, self.vs, self.redraw_again(), "cv-one", by="a", date="d", commit="c", change="initial")
        self.assertEqual(self.vs, before)
        self.assertTrue((self.root / "3d/9.36um/PHercB/za/cv-one.parquet").is_file())

    def redraw_again(self):
        cat = json.loads((self.root / "catalogue.json").read_text())
        next(f for f in cat["files"] if f["path"] == self.NEW)["annotation"] = "cv-one"
        return cat


class NewAnnotation(Base):
    """An annotation added after the first release starts at version 1 with the files it has, the others untouched."""

    def add_file(self):
        cat = json.loads((self.root / "catalogue.json").read_text())
        src = self.root / "3d/9.36um/PHercB/za/cv-one.parquet"
        new = self.root / "3d/9.36um/PHercB/za/cv-new.parquet"
        shutil.copy2(src, new)
        cat["files"].append(dict(next(f for f in cat["files"] if f["path"].endswith("cv-one.parquet")),
                                 path="3d/9.36um/PHercB/za/cv-new.parquet"))
        (self.root / "catalogue.json").write_text(json.dumps(cat))
        return cat

    def test_starts_at_v1(self):
        cat = self.add_file()
        before = json.loads(json.dumps(self.vs["annotations"]))
        V.add(self.root, self.vs, cat, "cv-new", date="2026-12-21", by="library", commit="def5678",
              note="added in release 2026.12.21.1", geometry_version=2)
        e = V.entry(self.vs, "cv-new")
        self.assertEqual((e["version"], e["changes"], e["geometry_version"]), (1, ["initial"], None))
        self.assertEqual(e["files"]["rows"]["path"], "3d/9.36um/PHercB/za/cv-new.parquet")
        self.assertEqual(self.vs["annotations"]["cv-new"]["zone"], "za")
        self.assertEqual({k: v for k, v in self.vs["annotations"].items() if k != "cv-new"}, before)
        self.assertEqual(V.check(self.root, self.vs), [])

    def test_an_annotation_already_listed_is_refused(self):
        cat = self.add_file()
        with self.assertRaises(ValueError):
            V.add(self.root, self.vs, cat, "cv-one", date="2026-12-21", by="library", commit="def5678")


class Commands(Base):
    def test_init_never_restarts_and_check_passes(self):
        with self.assertRaises(SystemExit):
            V.main(["init", str(self.root), "--date", "d", "--by", "b", "--commit", "c"])
        (self.root / "versions.json").unlink()
        self.assertEqual(V.main(["init", str(self.root), "--date", "d", "--by", "b", "--commit", "c"]), 0)
        self.assertEqual(V.entry(V.load(self.root), "cv-one")["geometry_version"], None)   # no geometry file here
        self.assertEqual(V.main(["check", str(self.root)]), 0)

class Joins(Base):
    """Loaded rows say where they come from (file, row), so the per-point sidecars join to them after any filter;
    with_geometry does the join (finding of the audit of 2026-12-20)."""

    def geometry_sidecar(self, left_out=(), no_basis=()):
        """The geometry file of cv-one: one line per point; `left_out`: (row, point) pairs with no line (not measured);
        `no_basis`: pairs whose face_basis is missing."""
        import pyarrow as pa
        rel = "geometry/3d/9.36um/PHercB/za/cv-one.geometry.parquet"
        t = pq.read_table(self.root / "3d/9.36um/PHercB/za/cv-one.parquet")
        rows, pts, off, basis, pk = [], [], [], [], []
        for r, p in enumerate(t.column("points_zyx").to_pylist()):
            for k in range(len(p)):
                if (r, k) in left_out:
                    continue
                rows.append(r); pts.append(k); off.append(float(r * 1000 + k)); pk.append(1)
                basis.append(None if (r, k) in no_basis else 1)
        (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table({"row": pa.array(rows, pa.int32()), "point": pa.array(pts, pa.int32()),
                                 "face_offset": pa.array(off, pa.float32()), "face_basis": pa.array(basis, pa.int8()),
                                 "packing": pa.array(pk, pa.int8())}), self.root / rel)
        self.vs["annotations"]["cv-one"]["versions"][-1]["files"]["geometry"] = {"path": rel, "sha256": V.sha256(self.root / rel)}
        V.save(self.root, self.vs)

    def of_cv_one(self, t, column):
        return [v for f, v in zip(t.column("source_file").to_pylist(), t.column(column).to_pylist())
                if f.endswith("cv-one.parquet")]

    def test_geometry_asked_twice_is_there_once(self):
        self.geometry_sidecar()
        t = Q.with_geometry(self.root, Q.load(self.root, zones=["za"]))
        again = Q.with_geometry(self.root, t)
        self.assertEqual(again.column_names, t.column_names)
        self.assertEqual(again.column("face_offset").to_pylist(), t.column("face_offset").to_pylist())

    def test_a_whole_number_column_keeps_its_gaps_and_its_type(self):
        """A value missing in a whole-number column of the geometry file stays missing, in a column of whole numbers."""
        self.geometry_sidecar(no_basis={(0, 1)})
        t = Q.with_geometry(self.root, Q.load(self.root, zones=["za"]))
        self.assertEqual(str(t.schema.field("face_basis").type.value_type), "int8")
        got = self.of_cv_one(t, "face_basis")
        self.assertEqual(got[0][:3], [1, None, 1])
        self.assertEqual(sum(b.count(None) for b in got), 1)

    def test_a_point_not_measured_is_null_among_the_points_of_its_row(self):
        self.geometry_sidecar(left_out={(1, 0), (1, 2)})
        t = Q.with_geometry(self.root, Q.load(self.root, zones=["za"]))
        rows = t.column("source_row").to_pylist()
        for r, off, pts in zip(self.of_cv_one(t, "source_row"), self.of_cv_one(t, "face_offset"),
                               self.of_cv_one(t, "points_zyx")):
            want = [None if (r, k) in {(1, 0), (1, 2)} else float(r * 1000 + k) for k in range(len(pts))]
            self.assertEqual(off, want)
        self.assertTrue(rows)

    def test_the_values_follow_the_rows_in_any_order(self):
        self.geometry_sidecar()
        t = Q.load(self.root, zones=["za"])
        mixed = t.take(pa.array(list(range(t.num_rows))[::-1]))
        g = Q.with_geometry(self.root, mixed)
        for f, r, off in zip(g.column("source_file").to_pylist(), g.column("source_row").to_pylist(),
                             g.column("face_offset").to_pylist()):
            if f.endswith("cv-one.parquet"):
                self.assertEqual(off, [float(r * 1000 + k) for k in range(len(off))])
            else:
                self.assertIsNone(off)

    def test_an_empty_table_takes_the_types_of_the_data(self):
        self.geometry_sidecar()
        t = Q.load(self.root, zones=["za"])
        self.assertEqual(Q.with_geometry(self.root, t.slice(0, 0)).schema, Q.with_geometry(self.root, t).schema)

    def test_a_row_without_points_keeps_an_empty_list(self):
        self.geometry_sidecar()
        t = Q.load(self.root, zones=["za"])
        k = t.column("source_file").to_pylist().index("3d/9.36um/PHercB/za/cv-one.parquet")
        pts = t.column("points_zyx").to_pylist()
        pts[k] = []
        t = t.set_column(t.column_names.index("points_zyx"), "points_zyx", pa.array(pts, t.schema.field("points_zyx").type))
        self.assertEqual(Q.with_geometry(self.root, t).column("face_offset").to_pylist()[k], [])

    def test_rows_carry_their_source(self):
        t = Q.load(self.root, zones=["za"])
        self.assertEqual(set(t.column("source_file").to_pylist()),
                         {"3d/9.36um/PHercB/za/cv-one.parquet", "3d/9.36um/PHercB/za/cv-two.parquet"})
        self.assertEqual(t.filter(pa_eq(t, "scribble_id", "s2")).column("source_row").to_pylist(), [1])

    def test_geometry_joins_after_a_filter(self):
        self.geometry_sidecar()
        t = Q.load(self.root, zones=["za"])
        t = t.filter(pa_eq(t, "label", "ink"))
        t = Q.with_geometry(self.root, t)
        n = 0
        for r, off in zip(t.column("source_row").to_pylist(), t.column("face_offset").to_pylist()):
            if t.column("source_file")[0].as_py().endswith("cv-one.parquet") and off and off[0] is not None:
                self.assertEqual(off, [float(r * 1000 + k) for k in range(len(off))])
                n += 1
        self.assertEqual(n, 2)

    def test_geometry_without_versions_file(self):
        """A user who downloads catalogue.json, 3d/ and geometry/ but not versions.json still gets the geometry."""
        self.geometry_sidecar()
        (self.root / "versions.json").unlink()
        t = Q.with_geometry(self.root, Q.load(self.root, zones=["za"]))
        got = [o for f, o in zip(t.column("source_file").to_pylist(), t.column("face_offset").to_pylist())
               if f.endswith("cv-one.parquet")]
        self.assertTrue(got and all(o and o[0] is not None for o in got))

    def test_no_geometry_gives_nulls(self):
        t = Q.with_geometry(self.root, Q.load(self.root, zones=["zt"]))
        self.assertTrue(all(v is None for v in t.column("face_offset").to_pylist()))

class Dependencies(unittest.TestCase):
    def test_scipy_is_a_core_dependency(self):
        """one_per_place uses scipy's KD-tree: a plain `pip install herculabel` must bring it."""
        import re
        text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()
        core = re.search(r"^dependencies = \[(.*?)\]", text, re.M).group(1)
        self.assertIn('"scipy"', core)


class Version(unittest.TestCase):
    def test_package_version_is_the_release(self):
        import re
        import herculabel
        pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()
        self.assertEqual(herculabel.__version__, re.search(r'^version = "([^"]+)"', pyproject, re.M).group(1))



class SaveThroughALink(unittest.TestCase):
    """versions.json of a data root may be a link to the record kept elsewhere (a stage folder linking the kept
    record): saving writes the record the link points to and leaves the link in place. Found 2026-12-23: the save
    put a separate file in place of the link, and the kept record no longer followed."""

    def test_the_kept_record_is_written_and_the_link_stays(self):
        import json
        import tempfile
        from pathlib import Path
        from herculabel import versions as V
        with tempfile.TemporaryDirectory() as d:
            kept, stage = Path(d) / "kept", Path(d) / "stage"
            kept.mkdir(); stage.mkdir()
            (kept / "versions.json").write_text(json.dumps({"annotations": {}}))
            (stage / "versions.json").symlink_to(kept / "versions.json")
            V.save(stage, {"annotations": {"a": {"versions": []}}})
            self.assertTrue((stage / "versions.json").is_symlink())
            self.assertEqual(json.loads((kept / "versions.json").read_text()), {"annotations": {"a": {"versions": []}}})
            self.assertEqual(sorted(p.name for p in kept.iterdir()), ["versions.json"])        # no temporary file left
            self.assertEqual(sorted(p.name for p in stage.iterdir()), ["versions.json"])

    def test_a_plain_file_is_replaced_whole(self):
        import json
        import tempfile
        from pathlib import Path
        from herculabel import versions as V
        with tempfile.TemporaryDirectory() as d:
            V.save(d, {"annotations": {}})
            V.save(d, {"annotations": {"a": {"versions": []}}})
            self.assertFalse((Path(d) / "versions.json").is_symlink())
            self.assertEqual(json.loads((Path(d) / "versions.json").read_text()), {"annotations": {"a": {"versions": []}}})
            self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["versions.json"])


if __name__ == "__main__":
    unittest.main()


class NoReviewLayer(Base):
    """The library states facts; the eye's verdicts (ink seen or read only) belong to the curated kits built on it,
    not to the library (decision of 2026-12-20)."""

    def test_no_seen_loads(self):
        with self.assertRaises(TypeError):
            Q.load(self.root, seen=True)

    def test_no_review_change(self):
        self.assertNotIn("review", V.CHANGES)

    def test_no_review_module(self):
        import importlib
        with self.assertRaises(ImportError):
            importlib.import_module("herculabel.reviews")

    def test_provenance_replaces_rows(self):
        new = self.tmp / "new.parquet"
        shutil.copy(self.root / "3d/9.36um/PHercB/za/cv-one.parquet", new)
        self.assertEqual(V.bump(self.root, self.vs, "cv-one", "provenance", by="a", date="d", commit="c",
                                replace={"rows": new}), 2)
