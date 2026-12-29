"""The library's measure of contributed letters against the ink map (checks/letter_checks.parquet): the letters
carry the measured share beside their author's own word, and the rows of a letter drawn off the map beyond the
threshold are left out of a load unless asked for."""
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
from herculabel import letters as L  # noqa: E402
from herculabel import modes as M  # noqa: E402
from herculabel import query as Q  # noqa: E402
from herculabel import letter_checks as LC  # noqa: E402
from test_versions import build_root  # noqa: E402

ONE = "3d/9.36um/PHercB/za/cv-one.parquet"               # rows 0 and 1: ink strokes; row 2: a vouched blank line


def box(sign, box_yx, share, rows, name=None, version=1, annotation="cv-one", **kw):
    return dict({"annotation": annotation, "annotation_version": version, "source_file": ONE, "scroll": "PHercB",
                 "zone": "za", "canvas": "cv-one", "sign": sign, "box_yx": box_yx, "name": name,
                 "ink_map": "reading.png", "cutoff": 120.0, "cutoff_origin": "author", "label_ink_px": 400, "measured_on": "drawn_ink",
                 "ink_beyond_map_share": share, "source_rows": rows, "date": "2026-12-24"}, **kw)


def write_checks(root, boxes, checked=None, threshold=LC.THRESHOLD):
    (root / "checks").mkdir(exist_ok=True)
    made = checked if checked is not None else {b["annotation"]: b["annotation_version"] for b in boxes}
    t = pa.Table.from_pylist(boxes, schema=LC.SCHEMA).replace_schema_metadata(
        {"herculabel_letter_check_rule": json.dumps({"measure": "the share of the drawn ink where the ink map shows none",
                                                     "threshold": threshold}),
         "herculabel_letters_checked": json.dumps(made)})
    pq.write_table(t, root / LC.PATH)


class Measure(unittest.TestCase):
    """The measure anyone can make again: a letter's drawn ink against the ink map its author drew on."""

    def setUp(self):
        self.map = np.zeros((40, 60), np.uint8)
        self.map[10:20, 10:50] = 200                              # a bar of the ink map
        self.ink = np.zeros((40, 60), np.uint8)

    def test_a_label_on_the_map_has_nothing_beyond_it(self):
        self.ink[12:18, 12:48] = 255
        m = LC.measure(self.ink, self.map, [5, 5, 25, 55], cutoff=128)
        self.assertEqual((m["ink_beyond_map_share"], m["label_ink_px"], m["cutoff"], m["cutoff_origin"]),
                         (0.0, 6 * 36, 128.0, "author"))

    def test_a_label_half_off_the_map(self):
        self.ink[15:25, 10:50] = 255                               # rows 15..19 on the bar, 20..24 below it
        self.assertAlmostEqual(LC.measure(self.ink, self.map, [5, 5, 30, 55], cutoff=128)["ink_beyond_map_share"], 0.5)

    def test_the_middle_of_a_stroke_wider_than_the_ink_is_on_the_map(self):
        import numpy as np
        ink, grey = np.zeros((80, 200), np.uint8), np.zeros((80, 200), np.uint8)
        ink[20:60, 10:190] = 255                           # a pen of 40 pixels
        grey[35:45, 10:100] = 200                          # ink of 10 pixels under its first half
        box, line = [20, 10, 60, 190], [[[10, 40], [190, 40]]]
        self.assertGreater(LC.measure(ink, grey, box, 128)["ink_beyond_map_share"], 0.8)
        got = LC.measure_stroke_middle(ink, grey, box, line, 128)
        self.assertAlmostEqual(got["ink_beyond_map_share"], 0.5, delta=0.06)
        self.assertEqual(got["label_ink_px"], 40 * 180)
        with self.assertRaises(ValueError):
            LC.measure_stroke_middle(ink, grey, box, [[[10, 40]]], 128)

    def test_only_the_ink_in_the_box_counts(self):
        self.ink[12:18, 12:48] = 255
        self.ink[30:35, 0:5] = 255                                 # off the map, outside the box
        self.assertEqual(LC.measure(self.ink, self.map, [5, 5, 25, 55], cutoff=128)["ink_beyond_map_share"], 0.0)

    def test_without_a_cutoff_otsu_of_the_map_in_the_box(self):
        self.ink[12:18, 12:48] = 255
        m = LC.measure(self.ink, self.map, [5, 5, 25, 55])
        self.assertEqual(m["cutoff_origin"], "otsu_in_box")
        self.assertTrue(0 < m["cutoff"] <= 200)
        self.assertEqual(m["ink_beyond_map_share"], 0.0)
        self.assertEqual(LC.otsu(np.array([[10, 12, 11, 240, 250, 245]], np.uint8)), 13)

    def test_the_cutoff_counts_as_ink_from_its_level_on(self):
        self.ink[12:18, 12:48] = 255
        self.assertEqual(LC.measure(self.ink, self.map, [5, 5, 25, 55], cutoff=200)["ink_beyond_map_share"], 0.0)
        self.assertEqual(LC.measure(self.ink, self.map, [5, 5, 25, 55], cutoff=201)["ink_beyond_map_share"], 1.0)

    def test_what_cannot_be_measured_is_refused(self):
        with self.assertRaises(ValueError):                        # no drawn ink in the box
            LC.measure(self.ink, self.map, [5, 5, 25, 55], cutoff=128)
        self.ink[12:18, 12:48] = 255
        with self.assertRaises(ValueError):                        # a box that leaves the canvas
            LC.measure(self.ink, self.map, [5, 5, 25, 61], cutoff=128)
        with self.assertRaises(ValueError):                        # two grids
            LC.measure(self.ink, self.map[:, :50], [5, 5, 25, 45], cutoff=128)

    def test_a_map_of_one_grey_level_in_the_box_has_no_cutoff_of_its_own(self):
        # Otsu splits two populations: a box where the map holds one level (20 everywhere, no stroke) has none, and
        # the level it would return (1) would call the whole box ink
        self.ink[12:18, 12:48] = 255
        flat = np.full_like(self.map, 20)
        with self.assertRaises(ValueError) as e:
            LC.measure(self.ink, flat, [5, 5, 25, 55])
        self.assertIn("one grey level", str(e.exception))
        with self.assertRaises(ValueError):
            LC.otsu(flat)
        self.assertEqual(LC.measure(self.ink, flat, [5, 5, 25, 55], cutoff=128)["ink_beyond_map_share"], 1.0)

    def test_the_map_is_grey_levels_0_to_255(self):
        self.ink[12:18, 12:48] = 255
        for other in (self.map.astype(np.float32) / 255, self.map.astype(np.uint16) * 257, self.map.astype(bool)):
            with self.assertRaises(ValueError) as e:
                LC.measure(self.ink, other, [5, 5, 25, 55], cutoff=128)
            self.assertIn("uint8", str(e.exception))


class Table(unittest.TestCase):
    def test_the_threshold(self):
        self.assertEqual(LC.THRESHOLD, 0.20)

    def test_the_schema_names_the_box_the_measure_and_the_rows(self):
        for name in ("annotation", "annotation_version", "canvas", "box_yx", "ink_map", "cutoff", "cutoff_origin",
                     "label_ink_px", "ink_beyond_map_share", "source_rows"):
            self.assertIn(name, LC.SCHEMA.names)

    def test_it_holds_no_verdict(self):
        for name in ("verdict", "kept_by", "note"):
            self.assertNotIn(name, LC.SCHEMA.names)

    def test_a_share_that_is_not_a_share_is_a_problem(self):
        t = pa.Table.from_pylist([box("1", [0, 0, 5, 5], 1.4, [0])], schema=LC.SCHEMA)
        self.assertTrue(any("share" in p for p in LC.check(t)))

    def test_an_unknown_origin_of_the_cutoff_is_a_problem(self):
        t = pa.Table.from_pylist([box("1", [0, 0, 5, 5], 0.1, [0], cutoff_origin="by eye")], schema=LC.SCHEMA)
        self.assertTrue(any("cutoff_origin" in p for p in LC.check(t)))

    def test_a_box_without_drawn_ink_is_a_problem(self):
        t = pa.Table.from_pylist([box("1", [0, 0, 5, 5], 0.1, [0], label_ink_px=0)], schema=LC.SCHEMA)
        self.assertTrue(any("no drawn ink" in p for p in LC.check(t)))

    def test_a_row_in_two_boxes_is_a_problem(self):
        t = pa.Table.from_pylist([box("1", [0, 0, 5, 5], 0.0, [0]),
                                  box("2", [9, 0, 15, 5], 0.0, [0, 1])], schema=LC.SCHEMA)
        self.assertTrue(any("two boxes" in p for p in LC.check(t)))

    def test_a_sound_table_has_no_problem(self):
        t = pa.Table.from_pylist([box("1", [0, 0, 5, 5], 0.02, [0]), box("2", [9, 0, 15, 5], 0.6, [1])],
                                 schema=LC.SCHEMA)
        self.assertEqual(LC.check(t), [])

    def test_the_rows_of_letters_off_the_map(self):
        t = pa.Table.from_pylist([box("1", [0, 0, 5, 5], 0.20, [0]), box("2", [9, 0, 15, 5], 0.21, [1, 2])],
                                 schema=LC.SCHEMA)
        self.assertEqual(LC.rows_off_map(t), {("cv-one", 1): {1, 2}})          # 20 % itself is still on the map
        self.assertEqual(LC.rows_off_map(t, 0.1), {("cv-one", 1): {0, 1, 2}})
        self.assertEqual(LC.rows_off_map(t, 0.5), {})


class OnALibrary(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def check(self, **kw):
        write_checks(self.root, [box("1", [40, 10, 64, 160], 0.1, [0], name="τ", **kw),
                                  box("2", [90, 190, 180, 214], 0.6, [1], **kw)])

    def rows(self, **kw):
        t = Q.load(self.root, zones=["za"], **kw)
        return sorted(zip(t.column("canvas").to_pylist(), t.column("source_row").to_pylist()))

    def test_no_table_no_change(self):
        self.assertIsNone(Q.letter_checks(self.root))
        self.assertEqual(self.rows(), [("cv-one", 0), ("cv-one", 1), ("cv-one", 2), ("cv-two", 0)])

    def test_the_table(self):
        self.check()
        t = Q.letter_checks(self.root)
        self.assertEqual([round(v, 2) for v in t.column("ink_beyond_map_share").to_pylist()], [0.1, 0.6])
        self.assertIn("ink map", Q.letter_check_rule(self.root)["measure"])
        self.assertEqual(Q.letter_check_rule(self.root)["threshold"], 0.20)

    def test_a_load_leaves_out_the_rows_of_a_letter_drawn_off_the_map(self):
        self.check()
        # row 1 lies in the letter measured at 60 %; row 2 lies in no measured box and cv-two was not measured
        self.assertEqual(self.rows(), [("cv-one", 0), ("cv-one", 2), ("cv-two", 0)])

    def test_they_come_when_asked_for(self):
        self.check()
        self.assertEqual(self.rows(max_ink_beyond_map=None),
                         [("cv-one", 0), ("cv-one", 1), ("cv-one", 2), ("cv-two", 0)])
        self.assertEqual(self.rows(max_ink_beyond_map=0.75), self.rows(max_ink_beyond_map=None))

    def test_a_harder_threshold_leaves_out_more(self):
        self.check()
        self.assertEqual(self.rows(max_ink_beyond_map=0.05), [("cv-one", 2), ("cv-two", 0)])

    def test_naming_the_zone_does_not_open_them(self):
        self.check()
        self.assertNotIn(("cv-one", 1), self.rows())                      # `rows` names the zone

    def test_a_measure_of_another_version_of_the_rows_does_not_apply(self):
        self.check(version=7)
        self.assertEqual(len(self.rows()), 4)

    def test_the_mode_of_a_row_of_a_letter_off_the_map_is_not_sure(self):
        self.check()
        t = Q.with_mode(self.root, Q.load(self.root, zones=["za"], max_ink_beyond_map=None))
        got = {(c, r): (m, b) for c, r, m, b in zip(t.column("canvas").to_pylist(), t.column("source_row").to_pylist(),
                                                     t.column("mode").to_pylist(), t.column("mode_basis").to_pylist())}
        self.assertEqual(got["cv-one", 0][0], "sure_human")
        self.assertEqual(got["cv-one", 1], M.OFF_INK_MAP)
        self.assertEqual(got["cv-one", 2][0], "sure_human")               # in no measured box: as its category says
        self.assertEqual(got["cv-two", 0][0], "sure_human")
        self.assertIn("ink map", M.OFF_INK_MAP[1])
        self.assertIn("20%", M.OFF_INK_MAP[1])

    def test_the_mode_keeps_the_package_s_threshold_whatever_the_load_asked(self):
        self.check()
        t = Q.with_mode(self.root, Q.load(self.root, zones=["za"], max_ink_beyond_map=0.05))
        self.assertEqual(sorted(set(t.column("mode").to_pylist())), ["sure_human"])

    def test_a_plain_load_the_modes_and_the_counts_use_one_threshold(self):
        # a table published with another share in its metadata: the package's own threshold decides everywhere, so
        # that the rows a plain load leaves out are the rows with_mode calls not_sure and the counts call off the map
        write_checks(self.root, [box("1", [40, 10, 64, 160], 0.1, [0]), box("2", [90, 190, 180, 214], 0.6, [1])],
                     threshold=0.05)
        self.assertEqual(Q.letter_check_rule(self.root)["threshold"], 0.05)
        self.assertEqual(self.rows(), [("cv-one", 0), ("cv-one", 2), ("cv-two", 0)])
        t = Q.with_mode(self.root, Q.load(self.root, zones=["za"], max_ink_beyond_map=None))
        self.assertEqual([r for r, m in zip(t.column("source_row").to_pylist(), t.column("mode_basis").to_pylist())
                          if m == M.OFF_INK_MAP[1]], [1])
        self.assertEqual(Q.letter_check_counts(self.root), {"za": {"letters": 2, "on_ink_map": 1, "off_ink_map": 1}})
        self.assertEqual(LC.rows_off_map(Q.letter_checks(self.root)), {("cv-one", 1): {1}})

    def test_the_author_s_caution_on_the_zone_comes_before_the_measure(self):
        self.check()
        cat = json.loads((self.root / "catalogue.json").read_text())
        for z in cat["zones"]:
            if z["id"] == "za":
                z["author_caution"] = "its author asks for care with these labels"
        t = Q.with_mode(self.root, Q.load(self.root, zones=["za"], max_ink_beyond_map=None, include_cautioned=True), cat)
        self.assertEqual({b for r, b in zip(t.column("source_row").to_pylist(), t.column("mode_basis").to_pylist())
                          if r == 1}, {M.CAUTIONED[1]})

    def test_load_by_mode_reads_the_measure(self):
        self.check()
        t = Q.load(self.root, zones=["za"], max_ink_beyond_map=None, modes=["not_sure"])
        self.assertEqual(sorted(t.column("source_row").to_pylist()), [1])
        self.assertEqual(Q.load(self.root, zones=["za"], modes=["not_sure"]).num_rows, 0)    # a mode opens nothing

    def test_counts_of_what_a_load_leaves_out(self):
        self.check()
        self.assertEqual(Q.letter_check_counts(self.root), {"za": {"letters": 2, "on_ink_map": 1, "off_ink_map": 1}})
        self.assertEqual(Q.letter_check_counts(self.root, 0.05), {"za": {"letters": 2, "on_ink_map": 0, "off_ink_map": 2}})

    def test_the_not_sure_mode_names_the_ink_map(self):
        self.assertIn("ink map", M.MODES["not_sure"])


class ACopyWithoutTheTable(unittest.TestCase):
    """A copy of the data whose catalogue says the letters of a zone were measured, without the table of that measure
    (a download that names its files and leaves checks/ out): the letters drawn off the map cannot be told there, so
    nothing that rests on the measure goes on in silence."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        cat = json.loads((self.root / "catalogue.json").read_text())
        cat["letter_checks"] = {"path": LC.PATH, "threshold": LC.THRESHOLD, "by_zone": {"za": {"letters": 2}}}
        (self.root / "catalogue.json").write_text(json.dumps(cat))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_a_plain_load_of_the_measured_zone_is_refused_and_says_what_to_fetch(self):
        for kw in ({"zones": ["za"]}, {}, {"max_ink_beyond_map": 0.5}):
            with self.assertRaises(FileNotFoundError) as e:
                Q.load(self.root, **kw)
            for word in ("checks/letter_checks.parquet", '--include "checks/*"', "max_ink_beyond_map=None", "za"):
                self.assertIn(word, str(e.exception), word)

    def test_every_letter_still_loads_when_asked_for(self):
        self.assertEqual(Q.load(self.root, zones=["za"], max_ink_beyond_map=None).num_rows, 4)

    def test_a_zone_that_was_not_measured_loads_as_before(self):
        self.assertEqual(Q.load(self.root, zones=["zt"]).num_rows, 1)

    def test_the_mode_of_a_measured_zone_s_rows_is_not_guessed(self):
        rows = Q.load(self.root, zones=["za"], max_ink_beyond_map=None)
        with self.assertRaises(FileNotFoundError) as e:
            Q.with_mode(self.root, rows)
        self.assertIn('--include "checks/*"', str(e.exception))
        with self.assertRaises(FileNotFoundError):
            Q.load(self.root, zones=["za"], max_ink_beyond_map=None, modes=["sure_human"])
        self.assertEqual(Q.with_mode(self.root, Q.load(self.root, zones=["zt"])).num_rows, 1)

    def test_with_the_table_the_load_goes_on(self):
        write_checks(self.root, [box("1", [40, 10, 64, 160], 0.1, [0], name="τ"),
                                  box("2", [90, 190, 180, 214], 0.6, [1])])
        self.assertEqual(Q.load(self.root, zones=["za"]).num_rows, 3)
        self.assertEqual(Q.with_mode(self.root, Q.load(self.root, zones=["za"], max_ink_beyond_map=None)).num_rows, 4)


class Letters(unittest.TestCase):
    """query.letters: the author's word (certainty) and the library's figure (ink_beyond_map_share) side by side."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp
        base = {"annotation": "cv-one", "scroll": "PHercB", "zone": "za", "canvas": "cv-one", "pixel_um": 9.36,
                "size_mm": [1.0, 1.0], "prize_3d": True, "z_min": 10.0, "z_max": 20.0, "read_by": "A",
                "box_placed_by": "A", "box_origin": "published", "read_date": "2026-12-20", "source_url": "u"}
        rows = [dict(base, letter="Τ", candidates=["Τ"], raw_reading="τ", certainty="sure", certainty_raw="sure",
                     box_yx=[40, 10, 64, 160], source_sign_id="1"),
                dict(base, letter="Ι", candidates=["Ι"], raw_reading="ι̣", certainty="uncertain", certainty_raw=None,
                     box_yx=[90, 190, 180, 214], source_sign_id="2"),
                dict(base, annotation="cv-two", canvas="cv-two", letter="Α", candidates=["Α"], raw_reading="α",
                     certainty="sure", certainty_raw=None, box_yx=[5, 5, 30, 30], source_sign_id="3")]
        p = self.root / L.path_of(ONE)
        p.parent.mkdir(parents=True)
        pq.write_table(L.table(rows), p)
        write_checks(self.root, [box("1", [40, 10, 64, 160], 0.1, [0], name="τ"),
                                  box("2", [90, 190, 180, 214], 0.6, [1])])

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def shares(self, **kw):
        t = Q.letters(self.root, **kw)
        return sorted((i, c, None if s is None else round(s, 2)) for i, c, s in zip(
            t.column("source_sign_id").to_pylist(), t.column("certainty").to_pylist(),
            t.column("ink_beyond_map_share").to_pylist()))

    def test_every_letter_carries_the_figure_beside_its_author_s_certainty(self):
        self.assertEqual(self.shares(), [("1", "sure", 0.1), ("2", "uncertain", 0.6), ("3", "sure", None)])

    def test_a_filter_that_leaves_no_letter_gives_an_empty_table(self):
        t = Q.letters(self.root, letter="ψ", max_ink_beyond_map=0.2)       # no psi in the fixture: nothing to filter
        self.assertEqual(t.num_rows, 0)
        self.assertEqual(t.column_names, L.SCHEMA.names + ["ink_beyond_map_share"])
        self.assertEqual(Q.letters(self.root, max_ink_beyond_map=0.0, certainty="no_such_word").num_rows, 0)

    def test_filter_on_the_figure_keeps_what_was_not_measured(self):
        self.assertEqual(self.shares(max_ink_beyond_map=0.2), [("1", "sure", 0.1), ("3", "sure", None)])
        self.assertEqual(self.shares(max_ink_beyond_map=0.05), [("3", "sure", None)])

    def test_without_a_table_the_column_is_there_and_empty(self):
        (self.root / LC.PATH).unlink()
        t = Q.letters(self.root)
        self.assertEqual(t.column("ink_beyond_map_share").to_pylist(), [None, None, None])

    def test_without_the_table_a_measured_zone_s_letters_are_not_given_as_unmeasured(self):
        (self.root / LC.PATH).unlink()
        (self.root / "catalogue.json").write_text(json.dumps(
            {"zones": [], "files": [], "letter_checks": {"path": LC.PATH, "by_zone": {"za": {"letters": 2}}}}))
        for kw in ({}, {"max_ink_beyond_map": 0.2}):
            with self.assertRaises(FileNotFoundError) as e:
                Q.letters(self.root, **kw)
            self.assertIn('--include "checks/*"', str(e.exception))
        self.assertEqual(Q.letters(self.root, letter="ψ").num_rows, 0)        # no letter of a measured zone: nothing to tell

    def test_letters_fetched_alone_are_held_to_the_catalogue_shipped_with_the_package(self):
        """A copy that holds the letters and neither catalogue nor table: what was measured is read in the package's
        own catalogue, so the letters of a measured zone are not given as unmeasured there either."""
        from unittest import mock
        (self.root / LC.PATH).unlink()
        shipped = {"zones": [], "files": [], "letter_checks": {"path": LC.PATH, "by_zone": {"za": {"letters": 2}}}}
        with mock.patch.object(Q.C, "load", side_effect=lambda path=None: shipped) as load:
            with self.assertRaises(FileNotFoundError):
                Q.letters(self.root, max_ink_beyond_map=0.2)
            self.assertEqual(load.call_args.args, ())                      # the shipped copy, not the data root's

    def test_the_other_filters_still_work(self):
        self.assertEqual(Q.letters(self.root, certainty="sure", max_ink_beyond_map=0.2).num_rows, 2)
        self.assertEqual([round(s, 2) for s in Q.letters(self.root, letter="Ι").column("ink_beyond_map_share").to_pylist()],
                         [0.6])


class Documented(unittest.TestCase):
    """The measure is said where a user of the library reads: what it is, how to make it again, how to load the rest."""
    ROOT = Path(__file__).resolve().parents[1]

    def test_readme(self):
        r = (self.ROOT / "README.md").read_text()
        for word in ("checks/letter_checks.parquet", "query.letter_checks", "max_ink_beyond_map=None",
                     "ink_beyond_map_share", "letter_checks.measure", "<!-- LETTER_CHECKS -->"):
            self.assertIn(word, r, word)
        self.assertIn("it holds no verdict on its strokes", r)        # a measure is a fact, not a verdict

    def test_a_documented_download_of_one_scroll_fetches_the_table(self):
        """A download that names its files (`allow_patterns`) names checks/ too: without the table the letters drawn
        off the map could not be left out."""
        import re
        seen = 0
        for name in ("README.md", "CONTRIBUTING.md", "AGENTS.md", "llms.txt", "hf/dataset_card.md",
                     "examples/prize_rows_for_stos.py"):
            for m in re.finditer(r"allow_patterns=\[(.*?)\]", (self.ROOT / name).read_text(), re.S):
                seen += 1
                self.assertIn('"checks/*"', m.group(1), name)
        self.assertGreaterEqual(seen, 2)

    def test_the_dataset_card_names_the_table_and_how_to_load_every_letter(self):
        c = (self.ROOT / "hf" / "dataset_card.md").read_text()
        for word in ("checks/letter_checks.parquet", "max_ink_beyond_map=None", "<!-- LETTER_CHECKS -->",
                     "<!-- /LETTER_CHECKS -->"):
            self.assertIn(word, c, word)

    def test_the_readme_says_a_copy_without_the_table_is_refused(self):
        r = " ".join((self.ROOT / "README.md").read_text().split())
        self.assertIn("A copy of the data without the table is refused", r)

    def test_agents_and_llms(self):
        a = (self.ROOT / "AGENTS.md").read_text()
        for word in ("max_ink_beyond_map", "query.letter_checks", "ink_beyond_map_share"):
            self.assertIn(word, a, word)
        self.assertIn("letter_checks", (self.ROOT / "llms.txt").read_text())

    def test_no_text_speaks_of_reviews_by_language_models(self):
        for name in ("README.md", "CONTRIBUTING.md", "AGENTS.md", "llms.txt"):
            t = (self.ROOT / name).read_text()
            for word in ("language models", "not_confirmed", "include_unconfirmed", "ink_check"):
                self.assertNotIn(word, t, f"{name}: {word}")


if __name__ == "__main__":
    unittest.main()
