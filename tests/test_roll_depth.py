"""Roll depth: where a point sits between a roll's axis (0) and its outer outline (1), read on the coarse scan the
dataset holds per scroll (`atlas/<scroll>.meta.json`), and the `roll_depth` column `query.with_roll_depth` adds."""
from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

import numpy as np
import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parent))

from herculabel import query as Q
from herculabel import roll_depth as RD
from herculabel import vctomo as VT
from test_vctomo import _mini_root

SCALE = 32
ZONE_0841 = "studio_pherc0841"          # PHerc. 0841, 9.36 um
ZONE_0814 = "studio_pherc0814"          # PHerc. 0814, 9.36 um, one of the scrolls with a 2026-12-23 scan


def ring(cy, cx, radius, squash=1.0, n=36):
    """A closed outline as the atlas writes it: flat y, x; `squash` narrows it along x."""
    flat = []
    for k in range(n):
        a = 2 * math.pi * k / n
        flat += [cy + radius * math.sin(a), cx + squash * radius * math.cos(a)]
    return flat


def meta(scroll="PHerc0841", series="prize_9.36um", scale=SCALE, heights=(0.0, 100.0, 200.0), radius=50.0, lean=0.0,
         squash=1.0, radii=None, origin=(0, 0, 0)):
    """A roll's description: a straight (or leaning) axis and one outline per height, in coarse voxels."""
    radii = radii or [radius] * len(heights)
    return {
        "scroll": scroll, "series": series, "scale": scale, "origin_l5": list(origin),
        "umbilicus_l5": [[z, 100.0 + lean * z, 100.0] for z in heights],
        "shell_rings": [[z, ring(100.0 + lean * z, 100.0, r, squash)] for z, r in zip(heights, radii)],
        "segments": [],
    }


def at(z, dy, dx, scale=SCALE):
    """A point given in coarse voxels from the axis of the straight roll, as level-0 voxels (z, y, x)."""
    return [z * scale, (100.0 + dy) * scale, (100.0 + dx) * scale]


class TestMeasure(unittest.TestCase):
    def depth(self, points, m=None):
        return RD.depth(np.asarray(points, np.float64), RD.frame_of(m or meta()))

    def test_half_way_out_towards_a_vertex(self):
        self.assertAlmostEqual(self.depth([at(100, 0, 25)])[0], 0.5, places=9)

    def test_between_two_vertices_the_outline_is_a_chord(self):
        a = math.radians(5)
        got = self.depth([at(100, 25 * math.sin(a), 25 * math.cos(a))])[0]
        self.assertAlmostEqual(got, 25 / (50 * math.cos(a)), places=9)

    def test_on_the_axis_is_zero_and_beyond_the_outline_is_above_one(self):
        got = self.depth([at(100, 0, 0), at(100, 0, 60)])
        self.assertEqual(got[0], 0.0)
        self.assertAlmostEqual(got[1], 1.2, places=9)

    def test_points_are_level_0_voxels_of_the_scan(self):
        m = meta(scale=128)
        self.assertAlmostEqual(self.depth([at(100, 0, 25, scale=128)], m)[0], 0.5, places=9)

    def test_the_cropped_box_does_not_move_the_measure(self):
        # the axis and the outlines are written in the whole coarse scan, like a point's voxel over the scale
        self.assertAlmostEqual(self.depth([at(100, 0, 25)], meta(origin=(40, 30, 20)))[0], 0.5, places=9)

    def test_an_even_squash_changes_nothing(self):
        rng = np.random.default_rng(3)
        d = rng.uniform(-30, 30, (40, 2))
        round_ = self.depth([at(100, y, x) for y, x in d])
        flat = self.depth([at(100, y, 0.4 * x) for y, x in d], meta(squash=0.4))
        np.testing.assert_allclose(flat, round_, rtol=1e-9)

    def test_a_leaning_roll_reads_the_outline_around_the_axis_at_the_outline_height(self):
        m = meta(lean=0.2)                    # the axis moves 0.2 voxel in y per voxel of height
        z = 40.0                              # nearest outline: the one at height 0, centred 8 voxels away in y
        p = [z * SCALE, (100.0 + 0.2 * z) * SCALE, (100.0 + 25.0) * SCALE]
        self.assertAlmostEqual(self.depth([p], m)[0], 0.5, places=9)

    def test_the_nearest_outline_in_height_and_the_lower_one_on_a_tie(self):
        m = meta(radii=[50.0, 80.0, 80.0])
        got = self.depth([at(50, 0, 25), at(51, 0, 25)], m)
        self.assertAlmostEqual(got[0], 25 / 50, places=9)
        self.assertAlmostEqual(got[1], 25 / 80, places=9)

    def test_above_and_below_the_described_heights_the_ends_are_used(self):
        got = self.depth([at(-30, 0, 25), at(260, 0, 25)])
        np.testing.assert_allclose(got, [0.5, 0.5], rtol=1e-9)

    def test_the_outer_face_is_the_farthest_crossing(self):
        # an outline with a bay: the ray leaves the roll, comes back in and leaves again
        m = meta()
        yx = [(-50, -50), (-50, 20), (20, 20), (20, 30), (-50, 30), (-50, 50), (50, 50), (50, -50)]
        flat = [v for y, x in yx for v in (100.0 + y, 100.0 + x)]
        m["shell_rings"] = [[z, flat] for z in (0.0, 100.0, 200.0)]
        self.assertAlmostEqual(self.depth([at(100, 0, 25)], m)[0], 0.5, places=9)

    def test_no_measure_when_the_axis_is_outside_the_outline(self):
        # the outline lies beside the axis, in the direction of the point: a ray would cross it, and mean nothing
        m = meta()
        m["shell_rings"] = [[z, ring(100.0, 300.0, 50.0)] for z in (0.0, 100.0, 200.0)]
        self.assertTrue(np.isnan(self.depth([at(100, 0, 25)], m)[0]))

    def test_no_measure_without_an_outline_or_an_axis_or_a_finite_point(self):
        for key in ("shell_rings", "umbilicus_l5"):
            m = meta()
            m[key] = []
            self.assertTrue(np.isnan(self.depth([at(100, 0, 25)], m)[0]), key)
        m = meta()
        m["shell_rings"] = [[0.0, [100.0, 150.0, 100.0, 50.0]]]       # two vertices: no outline
        self.assertTrue(np.isnan(self.depth([at(100, 0, 25)], m)[0]))
        got = self.depth([[float("nan"), 0, 0], at(100, 0, 25)])
        self.assertTrue(np.isnan(got[0]))
        self.assertAlmostEqual(got[1], 0.5, places=9)

    def test_no_point_gives_no_value(self):
        self.assertEqual(self.depth(np.zeros((0, 3))).shape, (0,))

    def test_many_points_at_once_agree_with_one_at_a_time(self):
        rng = np.random.default_rng(5)
        m = meta(lean=0.1, squash=0.6, radii=[40.0, 55.0, 70.0])
        pts = np.column_stack([rng.uniform(-20, 220, 5000) * SCALE, rng.uniform(40, 180, 5000) * SCALE,
                               rng.uniform(60, 140, 5000) * SCALE])
        fr = RD.frame_of(m)
        together = RD.depth(pts, fr)
        alone = np.array([RD.depth(p[None, :], fr)[0] for p in pts[:300]])
        np.testing.assert_allclose(together[:300], alone, rtol=1e-12, equal_nan=True)
        self.assertEqual(together.shape, (5000,))

    def test_an_axis_out_of_order_is_refused(self):
        m = meta()
        m["umbilicus_l5"] = [m["umbilicus_l5"][1], m["umbilicus_l5"][0], m["umbilicus_l5"][2]]
        with self.assertRaisesRegex(ValueError, "axis"):
            RD.frame_of(m)

    def test_outlines_out_of_order_are_refused(self):
        # « the lower outline on a tie » holds only when the outlines run upwards, as the atlas writes them
        m = meta()
        m["shell_rings"] = [m["shell_rings"][2], m["shell_rings"][0], m["shell_rings"][1]]
        with self.assertRaisesRegex(ValueError, "outlines"):
            RD.frame_of(m)

    def test_whole_numbers_and_single_precision_read_the_same(self):
        pts = np.array([at(100, 0, 10), at(40, 7, -22), at(160, -30, 3)], np.float64)
        want = self.depth(pts)
        np.testing.assert_allclose(self.depth(pts.astype(np.int64)), want, atol=1e-12)
        np.testing.assert_allclose(self.depth(pts.astype(np.float32)), want, atol=1e-6)

    def test_the_points_given_are_not_copied_whole(self):
        # a file of a model map holds millions of points: they are turned into coarse voxels a block at a time, so
        # the measure costs its result (8 bytes a point) and the work of one block, not a second copy of the points
        import tracemalloc
        n = 2_000_000
        pts = np.tile(np.array([at(100, 0, 10)], np.float32), (n, 1))          # 24 MB
        fr = RD.frame_of(meta())
        tracemalloc.start()
        try:
            got = RD.depth(pts, fr)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        np.testing.assert_allclose(got, 0.2, atol=1e-6)
        self.assertLess(peak, 8 * n + 40e6)                     # a whole float64 copy would add 48 MB to this

class TestFrameFile(unittest.TestCase):
    def test_read_from_the_atlas_of_the_data(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "atlas").mkdir()
            (root / "atlas" / "PHerc0841.meta.json").write_text(json.dumps(meta()))
            fr = RD.frame(root, "PHerc0841")
            self.assertEqual((fr["scroll"], fr["series"], fr["scale"]), ("PHerc0841", "prize_9.36um", 32))
            self.assertAlmostEqual(RD.depth(np.array([at(100, 0, 25)]), fr)[0], 0.5, places=9)
            self.assertIsNone(RD.frame(root, "PHerc0814"))       # a scroll the atlas does not describe

    def test_a_copy_of_the_data_without_the_atlas_says_what_to_fetch(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(FileNotFoundError, r'--include "atlas/\*\.meta\.json"'):
                RD.frame(Path(d), "PHerc0841")

    def test_the_scan_of_a_file(self):
        self.assertEqual(RD.scan_of("3d/9.36um/PHerc0841/z/f.parquet"), "prize_9.36um")
        self.assertEqual(RD.scan_of("3d/8.64um/PHerc0009B/z/f.parquet"), "prize_8.64um")
        self.assertEqual(RD.scan_of("3d/2.40um/PHerc1667/z/f.parquet"), "fine_2.4um")
        self.assertEqual(RD.scan_of("3d/7.91um/PHerc0172/z/f.parquet"), "low_kev_7.91um")
        self.assertIsNone(RD.scan_of("somewhere/f.parquet"))


def rows_at(*places):
    """One row per place; a place is a list of (z, dy, dx) in coarse voxels from the straight roll's axis."""
    return [{"points_zyx": [at(z, dy, dx) for z, dy, dx in pts]} for pts in places]


class TestColumn(unittest.TestCase):
    def root(self, d, entries, metas):
        root = _mini_root(Path(d), entries)
        (root / "atlas").mkdir()
        for m in metas:
            (root / "atlas" / f"{m['scroll']}.meta.json").write_text(json.dumps(m))
        return root

    def test_one_value_per_row_the_median_of_its_points(self):
        with tempfile.TemporaryDirectory() as d:
            rows = rows_at([(100, 0, 10), (100, 0, 20), (100, 0, 40)],        # 0.2, 0.4, 0.8 -> 0.4
                           [(100, 0, 10), (100, 0, 20)],                      # 0.2, 0.4 -> 0.3
                           [(100, 0, 0)])                                     # on the axis -> 0
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows)], [meta()])
            t = Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841"))
            self.assertEqual(t.schema.field("roll_depth").type, pa.float32())
            np.testing.assert_allclose(t.column("roll_depth").to_pylist(), [0.4, 0.3, 0.0], atol=1e-6)
            self.assertEqual(t.column_names[-1], "roll_depth")

    def test_a_row_without_points_has_no_value(self):
        with tempfile.TemporaryDirectory() as d:
            rows = rows_at([(100, 0, 10)]) + [{"points_zyx": []}]
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows)], [meta()])
            got = Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841")).column("roll_depth").to_pylist()
            self.assertAlmostEqual(got[0], 0.2, places=6)
            self.assertIsNone(got[1])

    def test_a_scroll_the_atlas_does_not_describe_has_no_value(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)])),
                                 ("PHerc0814", ZONE_0814, "b", rows_at([(100, 0, 10)]))], [meta()])
            with self.assertWarnsRegex(UserWarning, r"PHerc0814 \(no atlas description\)"):
                t = Q.with_roll_depth(root, Q.load(root, zones=[ZONE_0841, ZONE_0814]))
            got = dict(zip(t.column("scroll").to_pylist(), t.column("roll_depth").to_pylist()))
            self.assertAlmostEqual(got["PHerc0841"], 0.2, places=6)
            self.assertIsNone(got["PHerc0814"])

    def test_rows_of_another_scan_of_the_scroll_have_no_value(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)]))], [meta(series="fine_2.4um")])
            with self.assertWarnsRegex(UserWarning, r"PHerc0841 \(rows of prize_9\.36um, atlas of fine_2\.4um\)"):
                got = Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841")).column("roll_depth").to_pylist()
            self.assertEqual(got, [None])

    def test_rows_that_all_get_a_value_raise_no_warning(self):
        import warnings
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)]) + [{"points_zyx": []}])], [meta()])
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841"))

    def test_asked_twice_the_column_is_there_once(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)]))], [meta()])
            t = Q.with_roll_depth(root, Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841")))
            self.assertEqual(t.column_names.count("roll_depth"), 1)

    def test_an_empty_table_gets_an_empty_column(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)]))], [meta()])
            t = Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841").slice(0, 0))
            self.assertEqual((t.num_rows, t.schema.field("roll_depth").type), (0, pa.float32()))

    def test_many_rows_in_several_stretches_keep_their_order(self):
        with tempfile.TemporaryDirectory() as d:
            want = [round(0.02 * (k % 45), 2) for k in range(130)]
            rows = rows_at(*[[(100, 0, 50 * w)] for w in want])
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows)], [meta()])
            t = Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841"), points_at_once=40)
            np.testing.assert_allclose(t.column("roll_depth").to_pylist(), want, atol=1e-6)

    def test_stretches_are_cut_on_points_not_on_rows(self):
        # rows of a model map hold from a few points to thousands: a stretch is bounded by its points
        parts = [p.tolist() for p in Q._stretches(np.array([7, 8, 9, 10, 11]), np.array([2, 2, 2, 5, 1]), 4)]
        self.assertEqual(parts, [[7, 8], [9], [10], [11]])
        self.assertEqual([p.tolist() for p in Q._stretches(np.array([3, 4]), np.array([0, 0]), 4)], [[3, 4]])
        self.assertEqual([p.tolist() for p in Q._stretches(np.array([5]), np.array([900]), 4)], [[5]])
        self.assertEqual(list(Q._stretches(np.array([], np.int64), np.array([], np.int64), 4)), [])

    def test_rows_of_uneven_sizes_in_small_stretches_read_as_in_one(self):
        with tempfile.TemporaryDirectory() as d:
            rng = np.random.default_rng(4)
            rows = rows_at(*[[(100, 0, float(v)) for v in rng.uniform(1, 45, int(n))] for n in rng.integers(1, 9, 60)])
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows[:25]), ("PHerc0841", ZONE_0841, "b", rows[25:])],
                             [meta()])
            t = Q.load(root, scroll="PHerc0841")
            whole = Q.with_roll_depth(root, t).column("roll_depth").to_pylist()
            self.assertEqual(Q.with_roll_depth(root, t, points_at_once=7).column("roll_depth").to_pylist(), whole)
            # the rows of the two files mixed: each row keeps its value
            mixed = rng.permutation(t.num_rows)
            got = Q.with_roll_depth(root, t.take(pa.array(mixed)), points_at_once=7).column("roll_depth").to_pylist()
            self.assertEqual(got, [whole[k] for k in mixed])

    def test_rows_at_a_height_where_the_outline_does_not_hold_the_axis_are_counted(self):
        with tempfile.TemporaryDirectory() as d:
            m = meta()
            m["shell_rings"][1][1] = ring(400.0, 400.0, 50.0)       # at height 100 the outline lies away from the axis
            rows = rows_at([(100, 0, 10)], [(0, 0, 10)], [(100, 0, 20)]) + [{"points_zyx": []}]
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows)], [m])
            with self.assertWarnsRegex(UserWarning, r"2 rows of PHerc0841 that hold points and get no measure"):
                got = Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841")).column("roll_depth").to_pylist()
            self.assertEqual([got[0], got[2], got[3]], [None, None, None])
            self.assertAlmostEqual(got[1], 0.2, places=6)

    def test_rows_without_a_file_name_get_no_value_and_are_counted(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)], [(100, 0, 20)], [(100, 0, 30)]))],
                             [meta()])
            t = Q.load(root, scroll="PHerc0841")
            names = t.column("source_file").to_pylist()
            k = t.column_names.index("source_file")
            t = t.set_column(k, "source_file", pa.array([names[0], None, None], t.schema.field("source_file").type))
            with self.assertWarnsRegex(UserWarning, r"2 rows without a source_file"):
                got = Q.with_roll_depth(root, t).column("roll_depth").to_pylist()
            self.assertAlmostEqual(got[0], 0.2, places=6)
            self.assertEqual(got[1:], [None, None])

    def test_a_copy_of_the_data_without_the_atlas_says_what_to_fetch(self):
        with tempfile.TemporaryDirectory() as d:
            root = _mini_root(Path(d), [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)]))])
            with self.assertRaisesRegex(FileNotFoundError, r'--include "atlas/\*\.meta\.json"'):
                Q.with_roll_depth(root, Q.load(root, scroll="PHerc0841"))

    def test_file_names_already_coded_and_cut_down_read_as_plain_ones(self):
        """A column of file names stored as codes keeps, once rows are taken out, the names no row carries any more."""
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)], [(100, 0, 20)])),
                                 ("PHerc0841", ZONE_0841, "b", rows_at([(100, 0, 30)]))], [meta()])
            t = Q.load(root, scroll="PHerc0841")
            plain = Q.with_roll_depth(root, t).column("roll_depth").to_pylist()
            names = t.column("source_file").to_pylist()
            k = t.column_names.index("source_file")
            coded = t.set_column(k, "source_file", pa.array(names).dictionary_encode())
            keep = pa.array([n == names[0] for n in names])
            self.assertEqual(len(coded.filter(keep).column("source_file").combine_chunks().dictionary), 2)
            with warnings.catch_warnings():
                warnings.simplefilter("error")
                got = Q.with_roll_depth(root, coded.filter(keep)).column("roll_depth").to_pylist()
            self.assertEqual(got, [v for v, n in zip(plain, names) if n == names[0]])

    def test_a_table_not_given_by_load_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)]))], [meta()])
            t = Q.load(root, scroll="PHerc0841").drop_columns(["source_file"])
            with self.assertRaisesRegex(ValueError, "source_file"):
                Q.with_roll_depth(root, t)

    def test_a_rescaled_table_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.root(d, [("PHerc0841", ZONE_0841, "a", rows_at([(100, 0, 10)]))], [meta()])
            with self.assertRaisesRegex(ValueError, "before rescale"):
                Q.with_roll_depth(root, Q.rescale(Q.load(root, scroll="PHerc0841"), 2))

    def test_the_new_scans_come_after_the_measure(self):
        with tempfile.TemporaryDirectory() as d:
            rows = rows_at([(100, 0, 10)], [(120, 5, 30)])
            root = self.root(d, [("PHerc0814", ZONE_0814, "b", rows)], [meta(scroll="PHerc0814")])
            with self.assertRaisesRegex(ValueError, "original scans"):
                Q.with_roll_depth(root, Q.load(root, scroll="PHerc0814", volume="vctomo"))
            measured = Q.with_roll_depth(root, Q.load(root, scroll="PHerc0814"))
            moved = VT.to_vctomo(measured)
            self.assertEqual(moved.column("roll_depth").to_pylist(), measured.column("roll_depth").to_pylist())
            self.assertNotEqual(moved.column("points_zyx").to_pylist(), measured.column("points_zyx").to_pylist())


class TestDocumented(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_the_accompanying_texts_name_the_measure(self):
        for name in ("README.md", "AGENTS.md", "llms.txt", "hf/dataset_card.md"):
            self.assertIn("with_roll_depth", (self.ROOT / name).read_text(), name)

    def test_every_text_says_it_counts_no_winding(self):
        for name in ("README.md", "AGENTS.md", "llms.txt"):
            self.assertIn("counts no winding", " ".join((self.ROOT / name).read_text().split()), name)

    def test_the_counted_measures_say_which_load_they_were_made_on(self):
        """A plain load leaves out the rows of letters off their ink map: 60,439 rows on PHerc. 0841, not the 62,380
        the measures count (5 of the 57 numbered files of the contribution then have no row at all)."""
        text = " ".join((self.ROOT / "README.md").read_text().split())
        part = text[text.index("**Roll depth.**"):text.index("## Contributing")]
        for figure in ("62,380", "45,532", "the 57 files", "the 44 files"):
            self.assertIn(figure, part)
        self.assertEqual(part.count("max_ink_beyond_map=None"), 2, "once at the rank agreement, once at the rows above 1")

    def test_the_viewer_s_tab_is_named_as_the_page_names_it(self):
        for name in ("README.md", "hf/dataset_card.md", "herculabel/roll_depth.py"):
            text = " ".join((self.ROOT / name).read_text().split())
            self.assertNotIn("Explore 3D tab", text, name)
            self.assertIn("Explore tab", text, name)


if __name__ == "__main__":
    unittest.main()
