"""Tests of one label per place among the files of one model-map zone that lie on one sheet.

A model map comes one file per segment, and a segment is meant to be one turn of the sheet. Where the team traced a
sheet twice (PHerc. 0139: w045 and w046, w041 and w042) the catalogue says so per file (`same_sheet`), and the map's ink
of that place is in the zone twice. `one_per_place` keeps one: among the files the catalogue states on one sheet for a
fifth or more of either file's points, the file that comes first by name is kept whole, and a row of a later file is
dropped when more than half of its points lie on the sheet of a file of its pair taken before it. A row of the later
file that lies on another sheet stays, as do the files that only touch a neighbour in places."""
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

from herculabel import query as Q  # noqa: E402
from herculabel import records as R  # noqa: E402
from herculabel import versions as V  # noqa: E402
from test_herculabel import CAT  # noqa: E402

ZONE = "zm"
A, B, N = (f"3d/9.36um/PHercB/{ZONE}/{name}.parquet" for name in ("20260126-first", "20260325-second", "20260401-near"))
RULE = {"along_normal_um": 28.0, "in_plane_um": 56.0, "points": "one in 10", "floor": 0.02}


def line(sid, z, x, y0=0.0, n=12, zone=ZONE, label="ink", category="model_labels"):
    """A row: n points one voxel apart along y, on the plane z (normal along z), at the column x."""
    return {"scroll": "PHercB", "volume": "222", "scribble_id": sid, "label": label, "grown": False, "parent_id": None,
            "points_zyx": [[float(z), y0 + float(i), float(x)] for i in range(n)], "normals_zyx": [[1.0, 0.0, 0.0]] * n,
            "canvas": "c", "category": category, "zone": zone}


def catalogue(share=0.7, near=0.05, um=None):
    """The test catalogue with a model-map zone of three files: the first two on one sheet for `share` of their points,
    the third touching the first for `near`."""
    cat = json.loads(json.dumps(CAT))
    if um is not None:
        cat["volumes"]["PHercB"]["um"] = um
    cat["zones"].append({"id": ZONE, "scroll": "PHercB", "kind": "team_model_map", "categories": ["model_labels"],
                         "reserved_model": "no", "reserved_model_basis": "documented", "held_out_by": None,
                         "team_split": None})
    cat["same_sheet"] = dict(RULE)
    cat["files"] = [
        {"path": A, "zone": ZONE, "rows": 5, "same_sheet": [{"file": B, "share": share}, {"file": N, "share": near}]},
        {"path": B, "zone": ZONE, "rows": 5, "same_sheet": [{"file": A, "share": share}]},
        {"path": N, "zone": ZONE, "rows": 1, "same_sheet": [{"file": A, "share": near}]}]
    return cat


ROWS = {
    A: [line(f"a{x}", 100.0, x) for x in (0, 4, 8, 12, 16)],                 # the first trace of the sheet
    B: [line("b-same-1", 101.0, 2), line("b-same-2", 99.0, 6),               # the second trace, one voxel off: same sheet
        line("b-next-1", 112.0, 2), line("b-next-2", 112.0, 6),              # 12 voxels along the normal: the next sheet
        line("b-far", 100.0, 300)],                                          # the same plane, 3 mm further: not traced by A
    N: [line("n-touch", 102.0, 10)],                                         # a neighbour pressed on the first sheet there
}


def table(cat, files=(A, B, N), rows=ROWS):
    """The rows of the files as `load` gives them: with the catalogue path of each row's file."""
    parts = []
    for f in files:
        t = R.from_rows(cat, rows[f])
        parts.append(t.append_column("source_file", pa.array([f] * t.num_rows, pa.string())))
    return pa.concat_tables(parts)


def ids(t):
    return sorted(t.column("scribble_id").to_pylist())


class SameSheetPairs(unittest.TestCase):
    def test_pairs_of_a_fifth_or_more_only(self):
        pairs = Q.same_sheet_pairs(catalogue())
        self.assertEqual(pairs, {A: {B}, B: {A}})

    def test_either_share_counts(self):
        """A small file wholly on a large one: the large file's share back is small, the pair is still one sheet."""
        cat = catalogue()
        cat["files"][0]["same_sheet"] = [{"file": B, "share": 0.03}]
        self.assertEqual(Q.same_sheet_pairs(cat), {A: {B}, B: {A}})

    def test_a_catalogue_without_the_measure_has_no_pair(self):
        self.assertEqual(Q.same_sheet_pairs(CAT), {})
        cat = catalogue()
        cat["files"][0]["same_sheet"] = "not measured"
        cat["files"][1]["same_sheet"] = "not measured"
        self.assertEqual(Q.same_sheet_pairs(cat), {})


class OnePerSheet(unittest.TestCase):
    def test_the_second_trace_of_a_sheet_is_dropped_where_it_doubles_the_first(self):
        cat = catalogue()
        t = Q.one_per_sheet(table(cat), cat)
        self.assertEqual(ids(t), ["a0", "a12", "a16", "a4", "a8", "b-far", "b-next-1", "b-next-2", "n-touch"])

    def test_the_first_file_by_name_is_kept_whole(self):
        cat = catalogue()
        t = Q.one_per_sheet(table(cat, files=(B, A, N)), cat)            # the order of the rows does not decide
        self.assertEqual([i for i in ids(t) if i.startswith("a")], ["a0", "a12", "a16", "a4", "a8"])
        self.assertNotIn("b-same-1", ids(t))

    def test_files_that_only_touch_are_left_alone(self):
        """The third file lies within 28 um of the first in places (5 % of its points): two sheets pressed together,
        not a second trace. Nothing of it is dropped, though its row is as close as the doubled ones."""
        cat = catalogue()
        self.assertIn("n-touch", ids(Q.one_per_sheet(table(cat), cat)))
        both = catalogue(near=0.7)                                       # the same row, were the files one sheet
        both["files"][2]["same_sheet"] = [{"file": A, "share": 0.7}]
        self.assertNotIn("n-touch", ids(Q.one_per_sheet(table(both), both)))

    def test_a_row_mostly_elsewhere_stays(self):
        """A row is dropped when MORE than half of its points lie on the other file's sheet."""
        cat = catalogue()
        rows = dict(ROWS)
        half = line("b-half", 101.0, 2, n=12)
        for i in range(6, 12):                                           # its second half leaves for the next sheet
            half["points_zyx"][i][0] = 112.0
        most = line("b-most", 101.0, 6, n=12)
        for i in range(7, 12):
            most["points_zyx"][i][0] = 112.0
        rows[B] = [half, most]
        self.assertEqual([i for i in ids(Q.one_per_sheet(table(cat, rows=rows), cat)) if i.startswith("b")], ["b-half"])

    def test_distances_are_micrometres(self):
        """28 um along the normal is 3 voxels at 9.362 um and 11.7 voxels at 2.40 um: a row 8 voxels off is the next
        sheet on a prize scan and the same sheet on a fine scan."""
        rows = dict(ROWS)
        rows[B] = [line("b-8-off", 108.0, 2)]
        coarse = catalogue()
        self.assertIn("b-8-off", ids(Q.one_per_sheet(table(coarse, rows=rows), coarse)))
        fine = catalogue(um=2.4)
        self.assertNotIn("b-8-off", ids(Q.one_per_sheet(table(fine, rows=rows), fine)))

    def test_a_rescaled_table_keeps_the_same_papyrus(self):
        """At pyramid level 2 a voxel is four times larger: a row 8 voxels off (2 voxels there) is still the next sheet."""
        cat = catalogue()
        rows = dict(ROWS)
        rows[B] = ROWS[B] + [line("b-8-off", 108.0, 2)]
        t = table(cat, rows=rows)
        small = Q.rescale(t, 2)
        self.assertIn("b-8-off", ids(Q.one_per_sheet(small, cat)))
        self.assertEqual(ids(Q.one_per_sheet(small, cat)), ids(Q.one_per_sheet(t, cat)))

    def test_a_row_without_normals_is_judged_on_distance_alone(self):
        cat = catalogue()
        rows = dict(ROWS)
        bare = line("b-bare", 101.0, 2)
        bare["normals_zyx"] = None
        rows[B] = [bare]
        rows[A] = [dict(r, normals_zyx=None) for r in ROWS[A]]           # no normal on either side: 28 um all round
        self.assertNotIn("b-bare", ids(Q.one_per_sheet(table(cat, rows=rows), cat)))
        rows[B] = [dict(line("b-bare-4-off", 104.0, 2), normals_zyx=None)]   # 37 um away: another place
        self.assertIn("b-bare-4-off", ids(Q.one_per_sheet(table(cat, rows=rows), cat)))

    def test_a_sheet_pressed_on_the_first_is_another_place(self):
        """Packed papyrus: a row 4 voxels (37 um) along the normal, right above the first trace's lines, is the next
        sheet and stays; 3 voxels (28 um) is the same sheet."""
        cat = catalogue()
        rows = dict(ROWS)
        rows[B] = [line("b-4-off", 104.0, 2)]
        self.assertIn("b-4-off", ids(Q.one_per_sheet(table(cat, rows=rows), cat)))
        rows[B] = [line("b-2.9-off", 102.9, 2)]
        self.assertNotIn("b-2.9-off", ids(Q.one_per_sheet(table(cat, rows=rows), cat)))

    def test_the_sheet_ends_where_the_first_trace_ends(self):
        """On the plane of the first trace but 6.5 voxels (61 um) beyond its last line: not traced there, the row stays."""
        cat = catalogue()
        rows = dict(ROWS)
        rows[B] = [dict(line("b-beyond", 100.5, 22.5))]
        self.assertIn("b-beyond", ids(Q.one_per_sheet(table(cat, rows=rows), cat)))
        rows[B] = [dict(line("b-within", 100.5, 21.5))]                  # 5.5 voxels (51 um): still the traced sheet
        self.assertNotIn("b-within", ids(Q.one_per_sheet(table(cat, rows=rows), cat)))

    def test_points_that_are_not_numbers_do_not_break_it(self):
        cat = catalogue()
        rows = dict(ROWS)
        holed = line("b-holed", 101.0, 2)
        holed["points_zyx"][3] = [float("nan")] * 3
        rows[B] = [holed, line("b-next-1", 112.0, 2)]
        self.assertEqual([i for i in ids(Q.one_per_sheet(table(cat, rows=rows), cat)) if i.startswith("b")], ["b-next-1"])

    def test_a_row_leaves_only_for_rows_that_stay(self):
        """Three files in a chain, the third paired with the second only. A row of the second that left for the first
        holds no place any more: a row of the third that lies on it stays, or the place would have no label at all.
        A row of the third that lies on a row of the second that stayed leaves."""
        cat = catalogue()
        c = f"3d/9.36um/PHercB/{ZONE}/20260501-third.parquet"
        cat["files"].append({"path": c, "zone": ZONE, "rows": 2, "same_sheet": [{"file": B, "share": 0.6}]})
        cat["files"][1]["same_sheet"].append({"file": c, "share": 0.6})
        rows = dict(ROWS)
        rows[B] = [line("b-on-first", 101.0, 2, n=8) | {"points_zyx": [[101.0, float(i), 2.0] for i in range(8)]
                                                        + [[101.0, 400.0 + i, 2.0] for i in range(4)],
                                                        "normals_zyx": [[1.0, 0.0, 0.0]] * 12},
                   line("b-next-1", 112.0, 2)]
        rows[c] = [line("c-where-b-left", 101.0, 2, y0=400.0, n=4),      # on the part of b-on-first that the first does not hold
                   line("c-on-b-that-stays", 113.0, 2)]                  # on b-next-1, which stays
        t = Q.one_per_sheet(table(cat, files=(A, B, N, c), rows=rows), cat)
        self.assertNotIn("b-on-first", ids(t))                           # two thirds of it lie on the first trace
        self.assertEqual([i for i in ids(t) if i.startswith("c")], ["c-where-b-left"])

    def test_a_second_pass_changes_nothing(self):
        cat = catalogue()
        c = f"3d/9.36um/PHercB/{ZONE}/20260501-third.parquet"
        cat["files"].append({"path": c, "zone": ZONE, "rows": 2, "same_sheet": [{"file": B, "share": 0.6}]})
        cat["files"][1]["same_sheet"].append({"file": c, "share": 0.6})
        rows = dict(ROWS)
        rows[c] = [line("c-same", 102.0, 2), line("c-next", 113.0, 2)]
        once = Q.one_per_sheet(table(cat, files=(A, B, N, c), rows=rows), cat)
        self.assertEqual(ids(Q.one_per_sheet(once, cat)), ids(once))

    def test_a_point_that_is_null_is_not_a_number(self):
        """A row with a null in place of a point (a table built by hand): the point counts as one that is not a
        number, the row keeps its other points and nothing is shifted to the next row."""
        cat = catalogue()
        t = table(cat)
        pts = t.column("points_zyx").to_pylist()
        k = t.column("scribble_id").to_pylist().index("b-same-1")
        pts[k][3] = None
        t = t.set_column(t.column_names.index("points_zyx"), "points_zyx", pa.array(pts, R.SCHEMA.field("points_zyx").type))
        out = Q.one_per_sheet(t, cat)
        self.assertEqual([i for i in ids(out) if i.startswith("b")], ["b-far", "b-next-1", "b-next-2"])
        self.assertEqual(Q._rows_with_points(t).tolist(), [True] * t.num_rows)
        only = t.slice(k, 1)
        self.assertEqual(Q.one_per_place(only, cat=cat).num_rows, 1)

    def test_nothing_changes_without_a_pair_in_the_table(self):
        cat = catalogue()
        only_b = table(cat, files=(B, N))
        self.assertEqual(Q.one_per_sheet(only_b, cat).num_rows, only_b.num_rows)
        plain = json.loads(json.dumps(CAT))
        t = table(catalogue())
        self.assertEqual(Q.one_per_sheet(t, plain).num_rows, t.num_rows)      # a catalogue without the measure

    def test_other_columns_and_order_are_kept(self):
        cat = catalogue()
        t = table(cat)
        out = Q.one_per_sheet(t, cat)
        self.assertEqual(out.schema, t.schema)
        kept = [i for i in t.column("scribble_id").to_pylist() if i not in ("b-same-1", "b-same-2")]
        self.assertEqual(out.column("scribble_id").to_pylist(), kept)

    def test_a_table_without_its_files_is_refused(self):
        cat = catalogue()
        t = table(cat).drop_columns(["source_file"])
        with self.assertRaises(ValueError) as e:
            Q.one_per_sheet(t, cat)
        self.assertIn("source_file", str(e.exception))


class LargeTables(unittest.TestCase):
    """A zone of model maps is large: dropping the doubled rows of two files must not copy the other files."""

    def big(self):
        cat = catalogue()
        other = f"3d/9.36um/PHercB/{ZONE}/20260101-other.parquet"
        rows = dict(ROWS)
        rows[other] = [line(f"o{i}", 400.0 + 20 * i, 0) for i in range(6)]
        parts = []
        for f in (other, A, B, N):                                       # as load gives them: one piece per file
            t = R.from_rows(cat, rows[f])
            parts.append(t.append_column("source_file", pa.array([f] * t.num_rows, pa.string())))
        return cat, pa.concat_tables(parts)

    def address(self, t, chunk):
        return t.column("points_zyx").chunk(chunk).flatten().flatten().buffers()[1].address

    def test_untouched_files_are_not_copied(self):
        cat, t = self.big()
        out = Q.one_per_sheet(t, cat)
        self.assertEqual(out.num_rows, t.num_rows - 2)
        self.assertEqual(self.address(out, 0), self.address(t, 0))       # the first file: the very same memory

    def test_same_rows_as_a_plain_filter(self):
        rng = np.random.default_rng(3)
        cat, t = self.big()
        for share in (0.0, 0.1, 0.5, 0.9, 1.0):
            keep = rng.random(t.num_rows) >= share
            for stretch in (1, 3, 4096):
                got = Q._filter_rows(t, keep, stretch=stretch)
                self.assertTrue(got.equals(t.filter(pa.array(keep))), (share, stretch))
                self.assertEqual(got.schema.metadata, t.schema.metadata)

    def test_a_rescaled_table_keeps_its_level(self):
        cat, t = self.big()
        small = Q.rescale(t, 2)
        self.assertEqual(Q.one_per_sheet(small, cat).schema.metadata, small.schema.metadata)


class ThroughOnePerPlace(unittest.TestCase):
    def test_one_per_place_keeps_one_per_sheet_in_a_zone(self):
        cat = catalogue()
        t = Q.one_per_place(table(cat), cat=cat)
        self.assertNotIn("b-same-1", ids(t))
        self.assertNotIn("b-same-2", ids(t))
        self.assertIn("b-next-1", ids(t))
        self.assertIn("n-touch", ids(t))

    def test_the_share_asked_of_one_per_place_holds_inside_a_zone_too(self):
        """A row of the second trace with two fifths of its points on the first: kept at the default (half), dropped
        when the caller asks for a stricter share."""
        cat = catalogue()
        rows = dict(ROWS)
        part = line("b-part", 101.0, 2, n=10)
        part["points_zyx"] = [[101.0, float(i), 2.0] for i in range(4)] + [[101.0, 400.0 + i, 2.0] for i in range(6)]
        rows[B] = [part]
        t = table(cat, files=(A, B), rows=rows)
        self.assertIn("b-part", ids(Q.one_per_place(t, cat=cat)))
        self.assertNotIn("b-part", ids(Q.one_per_place(t, cat=cat, max_share=0.2)))

    def test_a_table_without_its_files_passes_as_before(self):
        """Rows built by hand carry no file: the zones are still compared, the files of one zone are not."""
        cat = catalogue()
        t = table(cat).drop_columns(["source_file"])
        self.assertEqual(Q.one_per_place(t, cat=cat).num_rows, t.num_rows)

    def test_one_source_alone_is_returned_as_it_was(self):
        """One zone in the table: nothing to compare. As when several are compared, a row without a point that is a
        number leaves; every other row stays, in its order."""
        cat = catalogue()
        f1 = "3d/9.36um/PHercB/zc/one.parquet"
        empty = line("h-empty", 100.0, 8, zone="zc", category="hand_strokes")
        empty["points_zyx"] = [[float("nan")] * 3] * 4
        empty["normals_zyx"] = [[1.0, 0.0, 0.0]] * 4
        rows = {f1: [line("h1", 100.0, 0, zone="zc", category="hand_strokes"), empty,
                     line("h2", 100.5, 1, zone="zc", category="hand_strokes")]}
        t = table(cat, files=(f1,), rows=rows)
        self.assertEqual(Q.one_per_place(t, cat=cat).column("scribble_id").to_pylist(), ["h1", "h2"])
        two = "3d/9.36um/PHercB/zb/two.parquet"                          # the same rows beside another source: same fate
        rows[two] = [line("far", 400.0, 0, zone="zb", category="hand_strokes")]
        both = Q.one_per_place(table(cat, files=(f1, two), rows=rows), cat=cat)
        self.assertEqual(sorted(both.column("scribble_id").to_pylist()), ["far", "h1", "h2"])

    def test_hand_files_of_one_zone_never_remove_each_other(self):
        """Two files of a person's zone at one place: no pair in the catalogue, both stay."""
        cat = catalogue()
        f1, f2 = "3d/9.36um/PHercB/zc/one.parquet", "3d/9.36um/PHercB/zc/two.parquet"
        rows = {f1: [line("h1", 100.0, 0, zone="zc", category="hand_strokes")],
                f2: [line("h2", 100.5, 1, zone="zc", category="hand_strokes")]}
        t = Q.one_per_place(table(cat, files=(f1, f2), rows=rows), cat=cat)
        self.assertEqual(ids(t), ["h1", "h2"])

    def test_a_hand_zone_still_takes_the_place_first(self):
        """A person's row on the doubled sheet: both maps' rows of that place go, the person's stays."""
        cat = catalogue()
        hand = "3d/9.36um/PHercB/zc/hand.parquet"
        rows = dict(ROWS)
        rows[hand] = [line("h-on-a0", 100.0, 0, zone="zc", category="hand_strokes"),
                      line("h-on-b", 100.0, 2, zone="zc", category="hand_strokes")]
        t = Q.one_per_place(table(cat, files=(A, B, N, hand), rows=rows), cat=cat)
        self.assertIn("h-on-a0", ids(t))
        self.assertNotIn("a0", ids(t))
        self.assertNotIn("b-same-1", ids(t))


class ThroughLoad(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "root"
        cat = catalogue()
        for rel in (A, B, N):
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(R.from_rows(cat, ROWS[rel]), self.root / rel)
        (self.root / "catalogue.json").write_text(json.dumps(cat))
        V.save(self.root, V.initial(self.root, date="2026-12-23", by="library", commit="abc1234", geometry_version=None))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_everything_is_loaded_without_the_option(self):
        t = Q.load(self.root, include_model_maps=True)
        self.assertEqual(t.num_rows, 11)

    def test_one_per_place_drops_the_doubled_rows(self):
        t = Q.load(self.root, include_model_maps=True, one_per_place=True)
        self.assertEqual(ids(t), ["a0", "a12", "a16", "a4", "a8", "b-far", "b-next-1", "b-next-2", "n-touch"])

    def test_the_catalogue_read_is_the_data_folder_s(self):
        """The pairs come from the catalogue beside the rows, not from the one shipped with the package."""
        cat = json.loads((self.root / "catalogue.json").read_text())
        for f in cat["files"]:
            f["same_sheet"] = []
        (self.root / "catalogue.json").write_text(json.dumps(cat))
        self.assertEqual(Q.load(self.root, include_model_maps=True, one_per_place=True).num_rows, 11)


if __name__ == "__main__":
    unittest.main()
