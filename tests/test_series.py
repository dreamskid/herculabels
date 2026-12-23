"""Tests of the physical series: the prize scans (8.64 um and 9.36 um) load by default; the 2.40 um / 78 keV and 7.91 um / 53 keV shelves
load only when asked, and a scroll of another series asked without its series is an explicit error."""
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
sys.path.insert(0, str(Path(__file__).resolve().parent))

from herculabel import catalogue as C  # noqa: E402
from herculabel import query as Q  # noqa: E402
from herculabel import records as R  # noqa: E402
from herculabel import versions as V  # noqa: E402
from test_versions import build_root, polyline_row  # noqa: E402


def add_fine(root: Path):
    cat = json.loads((root / "catalogue.json").read_text())
    cat["volumes"]["PHercF"] = {"volume": "333", "um": 2.4, "kev": 78, "z_size": None, "gp": False}
    cat["zones"].append({"id": "zf", "scroll": "PHercF", "categories": ["hand_strokes"], "reserved_model": "no",
                         "reserved_model_basis": "documented"})
    rel = "3d/2.40um/PHercF/zf/cv-fine.parquet"
    row = polyline_row(np.array([[40.0, 40.0], [40.0, 48.0]]), "f1", zone="zf", canvas="cv-fine")
    row.update(scroll="PHercF", volume="333")
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(R.from_rows(cat, [row]), root / rel)
    cat["files"].append({"path": rel, "zone": "zf", "rows": 1})
    (root / "catalogue.json").write_text(json.dumps(cat))
    vs = V.initial(root, date="2026-12-21", by="library", commit="abc1234", geometry_version=None)
    V.save(root, vs)


def add_other_prize_scan(root: Path):
    """A scroll of the other scan setting of the prize series: 8.64 um, 116 keV (the root's own are 9.36 um, 113 keV)."""
    cat = json.loads((root / "catalogue.json").read_text())
    cat["volumes"]["PHercE"] = {"volume": "444", "um": 8.64, "kev": 116, "z_size": None, "gp": False}
    cat["zones"].append({"id": "ze", "scroll": "PHercE", "categories": ["hand_strokes"], "reserved_model": "no",
                         "reserved_model_basis": "documented"})
    rel = "3d/8.64um/PHercE/ze/cv-e.parquet"
    row = polyline_row(np.array([[40.0, 40.0], [40.0, 48.0]]), "e1", zone="ze", canvas="cv-e")
    row.update(scroll="PHercE", volume="444")
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(R.from_rows(cat, [row]), root / rel)
    cat["files"].append({"path": rel, "zone": "ze", "rows": 1})
    (root / "catalogue.json").write_text(json.dumps(cat))
    V.save(root, V.initial(root, date="2026-12-21", by="library", commit="abc1234", geometry_version=None))


class PrizeScansApart(unittest.TestCase):
    """The prize series holds two scan settings, 8.64 um at 116 keV and 9.36 um at 113 keV: a load reads both by
    default, as it always did, and either one alone when its name is given."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        add_fine(self.root)
        add_other_prize_scan(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def scrolls(self, **kw):
        return set(Q.load(self.root, **kw).column("scroll").to_pylist())

    def test_the_default_still_reads_both(self):
        self.assertEqual(self.scrolls(), {"PHercB", "PHercE"})
        self.assertEqual(self.scrolls(series="prize_9um"), {"PHercB", "PHercE"})
        self.assertEqual(C.series_of("3d/8.64um/PHercE/ze/cv-e.parquet"), "prize_9um")

    def test_one_scan_setting_alone(self):
        self.assertEqual(self.scrolls(series="prize_8.64um"), {"PHercE"})
        self.assertEqual(self.scrolls(series="prize_9.36um"), {"PHercB"})
        self.assertEqual(self.scrolls(series=["prize_8.64um", "fine_2.4um"]), {"PHercE", "PHercF"})
        self.assertEqual(self.scrolls(series="all"), {"PHercB", "PHercE", "PHercF"})

    def test_a_file_names_its_scan_setting(self):
        cat = C.load(self.root)
        got = {f["path"].split("/")[2]: C.file_part(cat, f) for f in cat["files"]}
        self.assertEqual((got["PHercE"], got["PHercB"], got["PHercF"]), ("prize_8.64um", "prize_9.36um", None))
        self.assertEqual(C.part_of_um(8.64), "prize_8.64um")
        self.assertEqual(C.part_of_um(9.366), "prize_9.36um")
        self.assertIsNone(C.part_of_um(2.4))
        self.assertEqual(C.PARTS_SCAN, {"prize_8.64um": {"um": 8.64, "kev": 116}, "prize_9.36um": {"um": 9.36, "kev": 113}})

    def test_a_scroll_of_the_other_setting_is_an_error_naming_it(self):
        with self.assertRaises(ValueError) as e:
            Q.load(self.root, scroll="PHercE", series="prize_9.36um")
        self.assertIn("prize_8.64um", str(e.exception))
        with self.assertRaises(ValueError) as e:                 # two zones, one in each setting: never dropped silently
            Q.load(self.root, zones=["ze", next(z for z in C.load(self.root)["zones"] if z["scroll"] == "PHercB")["id"]],
                   series="prize_8.64um")
        self.assertIn("prize_9.36um", str(e.exception))

    def test_an_unknown_name_lists_the_settings_too(self):
        with self.assertRaises(ValueError) as e:
            Q.load(self.root, series="prize_8um")
        self.assertIn("prize_8.64um", str(e.exception))


class Series(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        add_fine(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_series_of_a_path(self):
        self.assertEqual(C.series_of("3d/9.36um/PHercB/za/x.parquet"), "prize_9um")
        self.assertEqual(C.series_of("3d/8.64um/PHercB/za/x.parquet"), "prize_9um")
        self.assertEqual(C.series_of("2d/2.40um/PHercF/zf/x"), "fine_2.4um")
        self.assertEqual(C.series_of("3d/7.91um/PHercS/zs/x.parquet"), "low_kev_7.91um")
        with self.assertRaises(ValueError):
            C.series_of("3d/4.00um/PHercX/zx/x.parquet")

    def test_the_default_load_stays_on_the_9um_scans(self):
        t = Q.load(self.root)
        self.assertNotIn("PHercF", set(t.column("scroll").to_pylist()))

    def test_another_series_is_read_when_asked(self):
        t = Q.load(self.root, series="fine_2.4um")
        self.assertEqual(set(t.column("scroll").to_pylist()), {"PHercF"})
        t = Q.load(self.root, series="all")
        self.assertEqual(set(t.column("scroll").to_pylist()), {"PHercB", "PHercF"})
        t = Q.load(self.root, series=["prize_9um", "fine_2.4um"])
        self.assertEqual(set(t.column("scroll").to_pylist()), {"PHercB", "PHercF"})

    def test_documented_only_names_no_zone(self):
        """documented_only narrows the zones by a rule of the library: the caller named none, so the documented zones
        of another series are left out without an error (2026-12-22: it raised as if the caller had asked them)."""
        cat = json.loads((self.root / "catalogue.json").read_text())
        for z in cat["zones"]:
            z.update(reserved_model="no", reserved_model_basis="documented")
        (self.root / "catalogue.json").write_text(json.dumps(cat))
        t = Q.load(self.root, documented_only=True)
        self.assertEqual(set(t.column("scroll").to_pylist()), {"PHercB"})
        t = Q.load(self.root, series="fine_2.4um", documented_only=True)
        self.assertEqual(set(t.column("scroll").to_pylist()), {"PHercF"})
        with self.assertRaises(ValueError):                       # zones the caller did name are still never dropped
            Q.load(self.root, zones=["za", "zf"], documented_only=True)

    def test_a_scroll_of_another_series_needs_its_series(self):
        with self.assertRaises(ValueError) as e:
            Q.load(self.root, scroll="PHercF")
        self.assertIn("fine_2.4um", str(e.exception))
        with self.assertRaises(ValueError):
            Q.files(self.root, zones=["zf"])

    def test_zones_of_two_series_are_refused_together(self):
        """Asking for zones that lie in two series under one series must not drop one of them silently."""
        za = Q.files(self.root)[0]["zone"]
        with self.assertRaises(ValueError) as e:
            Q.files(self.root, zones=[za, "zf"])
        self.assertIn("zf", str(e.exception))
        self.assertEqual({f["zone"] for f in Q.files(self.root, zones=[za, "zf"], series="all")}, {za, "zf"})

    def test_a_scroll_in_two_series_loads_its_default_series(self):
        """A scroll with files on two shelves, asked by name only, reads the asked series without error."""
        import json as _j
        cat = _j.loads((self.root / "catalogue.json").read_text())
        cat["zones"].append({"id": "zb2", "scroll": "PHercB", "volume": "333b", "categories": ["hand_strokes"],
                             "reserved_model": "no", "reserved_model_basis": "documented"})
        cat.setdefault("other_volumes", {})["PHercB"] = [{"volume": "333b", "um": 2.4, "kev": 78}]
        cat["files"].append({"path": "3d/2.40um/PHercB/zb2/x.parquet", "zone": "zb2", "rows": 1})
        got = Q.files(self.root, cat, scroll="PHercB")
        self.assertTrue(got and all(f["zone"] != "zb2" for f in got))

    def test_overlaps_not_measured(self):
        """A file whose overlaps were not measured (the separate shelves) is kept by exclude_overlapping."""
        import json as _j
        cat = _j.loads((self.root / "catalogue.json").read_text())
        for f in cat["files"]:
            if f["zone"] == "zf":
                f["overlaps"] = "not measured"
        self.assertEqual(len(Q.files(self.root, cat, series="fine_2.4um", exclude_overlapping=["za"])), 1)

    def test_rescale_level_must_be_a_coarser_level(self):
        t = Q.load(self.root, series="fine_2.4um")
        for bad in (-1, 0, 1.5):
            with self.assertRaises(ValueError):
                Q.rescale(t, level=bad)

    def test_unknown_series_is_refused(self):
        with self.assertRaises(ValueError):
            Q.load(self.root, series="2um")

    def test_rescale_to_a_coarser_level(self):
        t = Q.load(self.root, series="fine_2.4um")
        r = Q.rescale(t, level=2)
        p0 = np.array(t.column("points_zyx").to_pylist()[0])
        p2 = np.array(r.column("points_zyx").to_pylist()[0])
        np.testing.assert_allclose(p2, (p0 + 0.5) / 4 - 0.5, atol=1e-5)
        self.assertEqual(r.column("normals_zyx").to_pylist(), t.column("normals_zyx").to_pylist())


if __name__ == "__main__":
    unittest.main()


class ZoneScan(unittest.TestCase):
    """A zone may name its own scan (`volume`, among the scroll's catalogued scans) and its `series`: a scroll can then
    sit on two shelves (a prize scan and a 2.40 um scan) without one row passing for the other."""

    def cat(self):
        return {"volumes": {"PHercX": {"volume": "111", "um": 8.64, "kev": 116},
                            "PHercF": {"volume": "333", "um": 2.4, "kev": 78}},
                "other_volumes": {"PHercX": [{"volume": "222", "um": 2.4, "kev": 78}]},
                "categories": {"hand_strokes": {"labels": ["ink"]}},
                "zones": [{"id": "z9", "scroll": "PHercX"},
                          {"id": "z2", "scroll": "PHercX", "volume": "222", "series": "fine_2.4um"},
                          {"id": "zf", "scroll": "PHercF"}]}

    def test_the_scan_of_a_zone(self):
        cat = self.cat()
        self.assertEqual(C.zone_scan(cat, C.zone(cat, "z9"))["volume"], "111")
        self.assertEqual(C.zone_scan(cat, C.zone(cat, "z2"))["volume"], "222")
        self.assertEqual(C.zone_series(cat, C.zone(cat, "z2")), "fine_2.4um")
        self.assertEqual(C.zone_series(cat, C.zone(cat, "zf")), "fine_2.4um")
        self.assertEqual(C.zone_series(cat, C.zone(cat, "z9")), "prize_9um")

    def test_a_zone_naming_an_uncatalogued_scan_or_a_wrong_series_is_a_problem(self):
        cat = self.cat()
        cat["zones"][1]["volume"] = "999"
        self.assertTrue(any("999" in p for p in C.scan_problems(cat)))
        cat = self.cat()
        cat["zones"][1]["series"] = "prize_9um"
        self.assertTrue(any("z2" in p and "series" in p for p in C.scan_problems(cat)))
        self.assertEqual(C.scan_problems(self.cat()), [])

    def test_a_file_on_the_shelf_of_the_other_prize_setting_is_a_problem(self):
        """The two prize settings (8.64 um and 9.36 um) are two shelves: a file of a zone scanned at one of them does
        not sit on the other's."""
        cat = self.cat()
        cat["volumes"]["PHercN"] = {"volume": "444", "um": 9.366, "kev": 113}
        cat["zones"].append({"id": "zn", "scroll": "PHercN"})
        cat["files"] = [{"path": "3d/9.36um/PHercX/z9/c.parquet", "zone": "z9"},
                        {"path": "3d/8.64um/PHercX/z9/d.parquet", "zone": "z9"},
                        {"path": "3d/9.36um/PHercN/zn/e.parquet", "zone": "zn"},
                        {"path": "3d/8.64um/PHercN/zn/g.parquet", "zone": "zn"}]
        probs = C.scan_problems(cat)
        self.assertTrue(any("c.parquet" in p and "8.64" in p for p in probs), probs)
        self.assertTrue(any("g.parquet" in p and "9.36" in p for p in probs), probs)
        self.assertFalse(any("d.parquet" in p or "e.parquet" in p for p in probs), probs)

    def test_a_file_on_the_wrong_shelf_for_its_zone_is_a_problem(self):
        cat = self.cat()
        cat["files"] = [{"path": "3d/8.64um/PHercX/z2/a.parquet", "zone": "z2"},
                        {"path": "3d/2.40um/PHercX/z2/b.parquet", "zone": "z2"}]
        probs = C.scan_problems(cat)
        self.assertTrue(any("a.parquet" in p for p in probs))
        self.assertFalse(any("b.parquet" in p for p in probs))


class RescaleLengths(unittest.TestCase):
    """rescale moves the points AND every length in voxels (sheet geometry, ink depth) to the level's voxels, so that
    points_zyx + face_offset * normals_zyx still lands on the written face; classes and ratios are unchanged."""

    def table(self):
        return pa.table({"points_zyx": [[[3.5, 7.5, 11.5]]], "face_offset": [[8.0]], "thickness": [[None]],
                         "packing": [[2]], "written_contrast": [[0.4]], "ink_depth_vx": [4.0]})

    def test_lengths_follow_the_points(self):
        t = Q.rescale(self.table(), 2)
        self.assertEqual(t.column("points_zyx").to_pylist(), [[[0.5, 1.5, 2.5]]])
        self.assertEqual(t.column("face_offset").to_pylist(), [[2.0]])
        self.assertEqual(t.column("thickness").to_pylist(), [[None]])
        self.assertEqual(t.column("packing").to_pylist(), [[2]])
        self.assertAlmostEqual(t.column("written_contrast").to_pylist()[0][0], 0.4, places=6)
        self.assertEqual(t.column("ink_depth_vx").to_pylist(), [1.0])

    def test_rows_and_values_that_are_missing_stay_missing(self):
        """A row without points, a row whose list is missing, a length that is missing: each comes back as it was."""
        t = pa.table({"points_zyx": pa.array([[[3.5, 7.5, 11.5], [7.5, 3.5, -0.5]], None, []],
                                              pa.list_(pa.list_(pa.float32(), 3))),
                      "face_offset": pa.array([[8.0, None], None, []], pa.list_(pa.float32())),
                      "packing": pa.array([[2, 1], None, []], pa.list_(pa.int8())),
                      "ink_depth_vx": pa.array([4.0, None, -2.0], pa.float32())})
        r = Q.rescale(t, 2)
        self.assertEqual(r.schema.types, t.schema.types)
        self.assertEqual(r.column("points_zyx").to_pylist(), [[[0.5, 1.5, 2.5], [1.5, 0.5, -0.5]], None, []])
        self.assertEqual(r.column("face_offset").to_pylist(), [[2.0, None], None, []])
        self.assertEqual(r.column("packing").to_pylist(), [[2, 1], None, []])
        self.assertEqual(r.column("ink_depth_vx").to_pylist(), [1.0, None, -0.5])

    def test_a_table_in_several_pieces(self):
        one = pa.table({"points_zyx": pa.array([[[3.5, 7.5, 11.5]]], pa.list_(pa.list_(pa.float32(), 3))),
                        "face_offset": pa.array([[8.0]], pa.list_(pa.float32()))})
        two = pa.table({"points_zyx": pa.array([[[7.5, 7.5, 7.5]], [[-0.5, 3.5, 3.5]]], pa.list_(pa.list_(pa.float32(), 3))),
                        "face_offset": pa.array([[4.0], [None]], pa.list_(pa.float32()))})
        r = Q.rescale(pa.concat_tables([one, two.slice(1)]), 1)
        self.assertEqual(r.column("points_zyx").to_pylist(), [[[1.5, 3.5, 5.5]], [[-0.5, 1.5, 1.5]]])
        self.assertEqual(r.column("face_offset").to_pylist(), [[4.0], [None]])

    def test_twice_or_geometry_after_is_refused(self):
        t = Q.rescale(self.table(), 2)
        with self.assertRaisesRegex(ValueError, "already"):
            Q.rescale(t, 2)
        with self.assertRaisesRegex(ValueError, "before rescale"):
            Q.with_geometry(Path("."), t)


class OnePerPlaceVoxels(unittest.TestCase):
    """one_per_place's distances are voxels of the prize scans: on a 2.40 um scan the same papyrus spans about 3.75
    times as many voxels."""

    def test_distances_follow_the_voxel_size(self):
        import copy
        import pyarrow as pa
        from herculabel import query as Q
        from herculabel import records as R
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_herculabel import CAT, row
        cat = copy.deepcopy(CAT)
        cat["volumes"]["PHercB"].update(um=2.4, kev=78)
        rows = [row("PHercB", "zb", 5.0, sid="b1"), row("PHercB", "zc", 13.0, sid="c1")]   # 8 voxels: 19 um at 2.4 um
        t = R.from_rows(CAT, rows)
        self.assertEqual(Q.one_per_place(t, prefer=["zb"], cat=CAT).num_rows, 2)          # 9 um voxels: 72 um, kept
        self.assertEqual(Q.one_per_place(t, prefer=["zb"], cat=cat).num_rows, 1)          # the same sheet: one kept
        r = t.replace_schema_metadata({**(t.schema.metadata or {}), Q.LEVEL_KEY: b"2"})
        self.assertEqual(Q.one_per_place(r, prefer=["zb"], cat=cat).num_rows, 2)          # level 2: 8 vx = 77 um
        other = copy.deepcopy(CAT)                         # the zones' own scan counts, not the scroll's main one
        other["other_volumes"] = {"PHercB": [{"volume": "999", "um": 2.4, "kev": 78}]}
        for z in other["zones"]:
            if z["id"] in ("zb", "zc"):
                z["volume"] = "999"
        self.assertEqual(Q.one_per_place(t, prefer=["zb"], cat=other).num_rows, 1)


class PublicPictureLevels(unittest.TestCase):
    """The public picture tool reads a 2.40 um scan at level 2 and registers a scan of compressed chunks."""

    def test_scan_view(self):
        from herculabel import picture as P
        yy, xx = np.mgrid[0:3, 0:3].astype(float)
        s = P.Surface(zyx=np.stack([400 + 0 * yy, 40 * yy, 40 * xx], -1), valid=np.ones((3, 3), bool), scale=1.0)
        cat = {"volumes": {"PHercF": {"volume": "333", "um": 2.4}, "PHercS": {"volume": "444", "um": 7.91,
                                                                             "compressor": "blosc"}}}
        t, key, lv = P.scan_view(cat, "PHercF", s, "PHercF/volumes/x.zarr/0")
        self.assertEqual((key, lv), ("PHercF/volumes/x.zarr/2", 2))
        np.testing.assert_allclose(t.zyx[0, 0], (s.zyx[0, 0] + 0.5) / 4 - 0.5)
        t, key, lv = P.scan_view(cat, "PHercS", s, "PHercS/volumes/y.zarr/0")
        self.assertEqual((key, lv), ("PHercS/volumes/y.zarr/0", 0))
        self.assertEqual(P.COMPRESSORS["PHercS/volumes/y.zarr"], "blosc")
