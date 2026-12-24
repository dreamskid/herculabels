"""Tests of the opt-in for the team's model maps (zones of kind team_model_map, category model_labels): never loaded by
default; loaded when asked by the flag, by naming the zone, or by asking the category."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from herculabel import catalogue as C  # noqa: E402
from herculabel import query as Q  # noqa: E402
from herculabel import records as R  # noqa: E402
from herculabel import versions as V  # noqa: E402
from test_versions import build_root, polyline_row  # noqa: E402


def add_model_map(root: Path):
    cat = json.loads((root / "catalogue.json").read_text())
    scroll = cat["zones"][0]["scroll"]
    cat["zones"].append({"id": "zm", "scroll": scroll, "kind": "team_model_map", "categories": ["model_labels"],
                         "reserved_model": "no", "reserved_model_basis": "documented"})
    rel = f"3d/9.36um/{scroll}/zm/cv-map.parquet"
    row = polyline_row(np.array([[60.0, 60.0], [60.0, 68.0]]), "m1", zone="zm", canvas="cv-map")
    row.update(category="model_labels")
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(R.from_rows(cat, [row]), root / rel)
    cat["files"].append({"path": rel, "zone": "zm", "rows": 1})
    (root / "catalogue.json").write_text(json.dumps(cat))
    V.save(root, V.initial(root, date="2026-12-21", by="library", commit="abc1234", geometry_version=None))


class ModelMaps(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        add_model_map(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def zones(self, **kw):
        return set(Q.load(self.root, **kw).column("zone").to_pylist())

    def test_not_loaded_by_default(self):
        self.assertNotIn("zm", self.zones())
        self.assertNotIn("zm", {f["zone"] for f in Q.files(self.root)})

    def test_loaded_with_the_flag(self):
        self.assertIn("zm", self.zones(include_model_maps=True))
        self.assertGreater(len(self.zones(include_model_maps=True)), 1)
        self.assertIn("zm", {f["zone"] for f in Q.files(self.root, include_model_maps=True)})

    def test_loaded_when_the_zone_is_named(self):
        self.assertEqual(self.zones(zones=["zm"]), {"zm"})

    def test_loaded_when_the_category_is_asked(self):
        self.assertEqual(self.zones(categories=["model_labels"]), {"zm"})

    def test_documented_only_does_not_bring_them(self):
        """A rule of the library that narrows the zones (documented_only) names none: the maps stay out."""
        import json
        cat = json.loads((self.root / "catalogue.json").read_text())
        for z in cat["zones"]:
            z.update(reserved_model="no", reserved_model_basis="documented")
        (self.root / "catalogue.json").write_text(json.dumps(cat))
        self.assertNotIn("zm", self.zones(documented_only=True))
        self.assertIn("zm", self.zones(documented_only=True, include_model_maps=True))

    def test_other_zones_unchanged(self):
        self.assertEqual(self.zones(include_model_maps=True) - {"zm"}, self.zones())


def add_scores(root: Path, scores=((7, 200),)):
    import pyarrow as pa
    rel = "scores/3d/9.36um/{}/zm/cv-map.scores.parquet"
    cat = json.loads((root / "catalogue.json").read_text())
    f = next(x for x in cat["files"] if x["zone"] == "zm")
    dst = root / ("scores/" + f["path"][:-len(".parquet")] + ".scores.parquet")
    dst.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table({"source_file": pa.array([f["path"]] * len(scores), pa.string()),
                             "source_row": pa.array(range(len(scores)), pa.int32()),
                             "score": pa.array([list(x) for x in scores], pa.list_(pa.uint8()))}), dst)
    return dst


def list_apart(root: Path):
    """The catalogue file as published: the model maps' files under `model_map_files`, out of `files`."""
    cat = json.loads((root / "catalogue.json").read_text())
    kinds = {z["id"] for z in cat["zones"] if z.get("kind") == "team_model_map"}
    cat["model_map_files"] = [f for f in cat["files"] if f["zone"] in kinds]
    cat["files"] = [f for f in cat["files"] if f["zone"] not in kinds]
    (root / "catalogue.json").write_text(json.dumps(cat))


class ListedApart(unittest.TestCase):
    """The published catalogue lists the model maps' files apart (`model_map_files`): a reader written before them
    walks `files` and never meets them, whatever it was asked; this package reads both lists as one."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        add_model_map(self.root)
        list_apart(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def zones(self, **kw):
        return set(Q.load(self.root, **kw).column("zone").to_pylist())

    def test_an_older_reader_never_meets_them(self):
        raw = json.loads((self.root / "catalogue.json").read_text())
        self.assertNotIn("zm", {f["zone"] for f in raw["files"]})
        self.assertEqual({f["zone"] for f in raw["model_map_files"]}, {"zm"})

    def test_this_package_reads_both_lists_as_one(self):
        cat = C.load(self.root)
        self.assertIn("zm", {f["zone"] for f in cat["files"]})
        self.assertNotIn("model_map_files", cat)
        self.assertEqual(C.load(self.root / "catalogue.json")["files"], cat["files"])

    def test_same_rules_of_loading(self):
        self.assertNotIn("zm", self.zones())
        self.assertEqual(self.zones(zones=["zm"]), {"zm"})
        self.assertIn("zm", self.zones(include_model_maps=True))
        self.assertEqual(self.zones(categories=["model_labels"]), {"zm"})

    def test_versions_know_them_without_a_versions_file(self):
        (self.root / "versions.json").unlink()
        self.assertEqual(self.zones(zones=["zm"]), {"zm"})

    def test_the_shipped_catalogue_lists_them_apart(self):
        raw = json.loads((Path(C.__file__).parent / "catalogue.json").read_text())
        kinds = {z["id"] for z in raw["zones"] if z.get("kind") == "team_model_map"}
        self.assertEqual([f["path"] for f in raw["files"] if f["zone"] in kinds], [])
        self.assertTrue(all(f["zone"] in kinds for f in raw.get("model_map_files", [])))
        self.assertEqual(raw["totals"]["files"], len(raw["files"]))
        self.assertEqual(raw["totals"]["rows"], sum(f["rows"] for f in raw["files"]))
        if raw.get("model_map_files"):
            self.assertEqual(raw["model_map_totals"]["files"], len(raw["model_map_files"]))
            self.assertEqual(raw["model_map_totals"]["rows"], sum(f["rows"] for f in raw["model_map_files"]))


class NotDownloaded(unittest.TestCase):
    """The documented download leaves the model maps out: asking for them without their files says how to fetch them;
    every other load works without them."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        add_model_map(self.root)
        cat = json.loads((self.root / "catalogue.json").read_text())
        (self.root / next(f["path"] for f in cat["files"] if f["zone"] == "zm")).unlink()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_default_load_does_not_need_them(self):
        self.assertGreater(Q.load(self.root).num_rows, 0)

    def test_asking_for_them_says_how_to_fetch(self):
        with self.assertRaises(FileNotFoundError) as e:
            Q.load(self.root, include_model_maps=True)
        self.assertIn('--include "*zm*"', str(e.exception))


class Scores(unittest.TestCase):
    """The map's raw 0-255 score of every point (scores/<rows path>.scores.parquet) is a file of the annotation's
    version, and joins the loaded rows point by point."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        add_model_map(self.root)
        self.scores = add_scores(self.root)
        (self.root / "versions.json").unlink()
        V.save(self.root, V.initial(self.root, date="2026-12-21", by="library", commit="abc1234", geometry_version=None))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_the_version_records_the_scores_file(self):
        vs = V.load(self.root)
        e = V.entry(vs, "cv-map")
        self.assertEqual(e["files"]["scores"]["path"], str(self.scores.relative_to(self.root)))
        self.assertEqual(V.check(self.root, vs), [])
        self.scores.write_bytes(b"changed")
        self.assertTrue(any("scores" in b for b in V.check(self.root, vs)))

    def test_scores_join_the_points(self):
        t = Q.with_scores(self.root, Q.load(self.root, include_model_maps=True))
        by = dict(zip(t.column("zone").to_pylist(), t.column("score").to_pylist()))
        self.assertEqual(by["zm"], [7, 200])
        self.assertTrue(all(v is None for z, v in by.items() if z != "zm"))      # hand labels carry no score
        self.assertEqual(len(by["zm"]), len(t.filter(pa_eq(t, "zm")).column("points_zyx")[0]))

    def test_a_length_mismatch_is_refused(self):
        add_scores(self.root, scores=((7, 200, 9),))
        with self.assertRaises(ValueError):
            Q.with_scores(self.root, Q.load(self.root, include_model_maps=True))


def pa_eq(t, zone):
    import pyarrow.compute as pc
    return pc.equal(t.column("zone"), zone)

