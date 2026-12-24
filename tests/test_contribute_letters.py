"""Letters contributed as a small JSON list of boxes (python -m herculabel.contribute --letters boxes.json)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from herculabel import catalogue as C  # noqa: E402
from herculabel import contribute as N  # noqa: E402
from herculabel import letters as L  # noqa: E402

CANVAS = "demeij-w040-letters-sure"
BASE = {"canvas": CANVAS, "letter": "α", "box_yx": [10, 20, 60, 70], "read_by": "A. Reader",
        "source_url": "https://example.org/reading"}


class Letters(unittest.TestCase):
    def setUp(self):
        self.cat = C.load()

    def one(self, **kw):
        t, problems = N.prepare_letters(self.cat, [dict(BASE, **kw)])
        self.assertEqual(problems, [])
        return t.to_pylist()[0]

    def test_minimal_entry_is_a_checked_row(self):
        r = self.one()
        self.assertEqual((r["letter"], r["candidates"], r["certainty"]), ("Α", ["Α"], "sure"))
        self.assertEqual((r["scroll"], r["zone"]), ("PHerc0306B", "pherc0306b_demeij_w040"))
        self.assertEqual(r["annotation"], CANVAS)
        self.assertEqual((r["box_origin"], r["box_placed_by"], r["raw_reading"]), ("published", "A. Reader", "α"))
        self.assertTrue(r["prize_3d"])                 # not a Grand Prize scroll and every row of the file allowed

    def test_underdot_means_uncertain(self):
        self.assertEqual(self.one(letter="α\u0323")["certainty"], "uncertain")

    def test_candidates_keep_the_reading_first(self):
        r = self.one(letter="ε", candidates=["σ", "ε"])
        self.assertEqual((r["letter"], r["candidates"]), ("Ε", ["Ε", "Σ"]))

    def test_pixel_size_gives_size(self):
        self.assertEqual(self.one(pixel_um=10.0)["size_mm"], [0.5, 0.5])

    def test_canvas_record_in_a_data_copy(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "2d/8.64um/PHerc0306B/pherc0306b_demeij_w040" / CANVAS
            (c / "surface").mkdir(parents=True)
            (c / "record.json").write_text(json.dumps({"pixel_um": 8.64}))
            ink = np.zeros((100, 100), np.uint8)
            ink[30:40, 30:40] = 255
            Image.fromarray(ink).save(c / "ink.png")
            import tifffile
            tifffile.imwrite(c / "surface" / "z.tif", np.full((5, 5), 1234.0, np.float32))
            (c / "surface" / "meta.json").write_text(json.dumps({"scale": [0.05, 0.05]}))
            t, problems = N.prepare_letters(self.cat, [BASE], root=d)
            self.assertEqual(problems, [])
            r = t.to_pylist()[0]
            self.assertAlmostEqual(r["pixel_um"], 8.64, places=4)
            self.assertEqual((r["z_min"], r["z_max"]), (1234.0, 1234.0))
            _, problems = N.prepare_letters(self.cat, [dict(BASE, box_yx=[60, 60, 90, 90])], root=d)
            self.assertTrue(any("no ink" in p for p in problems))

    def data_copy(self, d, canvas=CANVAS, folder="2d/8.64um/PHerc0306B/pherc0306b_demeij_w040", ink=None, mask=None,
                  scale=(0.05, 0.05)):
        """A canvas folder as the dataset holds it, in the folder `d`."""
        from PIL import Image
        import tifffile
        c = Path(d) / folder / canvas
        (c / "surface").mkdir(parents=True)
        (c / "record.json").write_text(json.dumps({"pixel_um": 8.64}))
        if ink is None:
            ink = np.zeros((100, 100), np.uint8)
            ink[30:40, 30:40] = 255
        Image.fromarray(ink).save(c / "ink.png")
        if mask is not None:
            Image.fromarray(mask).save(c / "prize_3d.png")
        tifffile.imwrite(c / "surface" / "z.tif", np.full((5, 5), 1234.0, np.float32))
        (c / "surface" / "meta.json").write_text(json.dumps({"scale": scale if scale is None else
                                                             (list(scale) if isinstance(scale, tuple) else scale)}))
        return d

    def test_a_canvas_larger_than_the_picture_library_refuses_by_default(self):
        """The library's large canvases (over 300 million pixels) are read: the picture library's ceiling is lifted."""
        from unittest import mock
        from PIL import Image
        with tempfile.TemporaryDirectory() as d, mock.patch.object(Image, "MAX_IMAGE_PIXELS", 2000):
            t, problems = N.prepare_letters(self.cat, [BASE], root=self.data_copy(d))
            self.assertEqual(problems, [])
            self.assertEqual(t.num_rows, 1)

    def test_a_box_beyond_the_canvas_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            self.data_copy(d)
            for box in ([10, 20, 60, 170], [10, 20, 160, 70], [0, 0, 999999, 999999]):
                t, problems = N.prepare_letters(self.cat, [dict(BASE, box_yx=box)], root=d)
                self.assertIsNone(t)
                self.assertTrue(any("beyond the canvas" in p and "100 x 100" in p for p in problems), problems)
            t, problems = N.prepare_letters(self.cat, [dict(BASE, box_yx=[0, 0, 100, 100])], root=d)
            self.assertEqual(problems, [])                 # the whole canvas is inside the canvas

    def test_true_and_false_are_not_pixels(self):
        t, problems = N.prepare_letters(self.cat, [dict(BASE, box_yx=[False, True, 60, 70])])
        self.assertIsNone(t)
        self.assertTrue(any("box_yx" in p for p in problems), problems)

    def test_the_grid_scale_given_as_one_number(self):
        with tempfile.TemporaryDirectory() as d:
            t, problems = N.prepare_letters(self.cat, [BASE], root=self.data_copy(d, scale=0.05))
            self.assertEqual(problems, [])
            self.assertEqual((t.to_pylist()[0]["z_min"], t.to_pylist()[0]["z_max"]), (1234.0, 1234.0))

    def test_a_canvas_whose_files_cannot_be_read_is_a_problem_not_a_crash(self):
        with tempfile.TemporaryDirectory() as d:
            self.data_copy(d, scale="wide")
            t, problems = N.prepare_letters(self.cat, [BASE], root=d)
            self.assertIsNone(t)
            self.assertTrue(any("meta.json" in p for p in problems), problems)

    def test_a_letter_without_ink_on_a_grand_prize_scroll_follows_its_box(self):
        """On a Grand Prize scroll the flag is read on the canvas's prize_3d.png: under the ink of the box, or, for a
        letter the canvas's labels do not cover (no ink in its box), under the whole box."""
        canvas, folder = "pommeret-PHerc0358_siteB_X5c", "2d/9.36um/PHerc0358/pherc0358_siteB_X5c"
        self.assertIn("PHerc0358", self.cat["grand_prize_scrolls"])
        ink = np.zeros((100, 100), np.uint8)
        ink[30:40, 30:40] = 255
        mask = np.zeros((100, 100), np.uint8)
        mask[:, :50] = 255                                 # the left half is allowed
        base = dict(BASE, canvas=canvas)
        with tempfile.TemporaryDirectory() as d:
            self.data_copy(d, canvas, folder, ink, mask)
            flag = lambda **kw: N.prepare_letters(self.cat, [dict(base, **kw)], root=d)[0].to_pylist()[0]["prize_3d"]
            self.assertTrue(flag(box_yx=[20, 20, 45, 45]))                          # ink, all of it allowed
            self.assertTrue(flag(box_yx=[20, 20, 45, 70]))                          # ink allowed, the box goes further
            self.assertTrue(flag(box_yx=[60, 10, 90, 40], no_ink_known=True))       # no ink, the whole box allowed
            self.assertFalse(flag(box_yx=[60, 30, 90, 70], no_ink_known=True))      # no ink, part of the box is not

    def test_problems_are_named(self):
        for kw, word in ((dict(canvas="no-such-canvas"), "canvas"), (dict(box_yx=[60, 20, 10, 70]), "box_yx"),
                         (dict(letter="ab"), "letter"), (dict(read_by=""), "read_by"),
                         (dict(source_url=None), "source_url")):
            t, problems = N.prepare_letters(self.cat, [dict(BASE, **kw)])
            self.assertIsNone(t)
            self.assertTrue(any(word in p for p in problems), (kw, problems))

    def test_missing_field_and_wrong_shape(self):
        e = {k: v for k, v in BASE.items() if k != "source_url"}
        t, problems = N.prepare_letters(self.cat, [e, "not an object"])
        self.assertIsNone(t)
        self.assertTrue(any("source_url is missing" in p for p in problems))
        self.assertTrue(any("entry 1" in p for p in problems))

    def test_table_passes_the_library_check(self):
        t, _ = N.prepare_letters(self.cat, [BASE, dict(BASE, box_yx=[70, 20, 120, 70], letter="Β")])
        self.assertEqual(L.check(t), [])

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "boxes.json", Path(d) / "letters.parquet"
            src.write_text(json.dumps([BASE]))
            self.assertEqual(N.main(["--letters", str(src), "--out", str(out)]), 0)
            import pyarrow.parquet as pq
            self.assertEqual(pq.read_table(out).num_rows, 1)


if __name__ == "__main__":
    unittest.main()


class Forms(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_contributing_links_the_three_forms_first(self):
        import re
        text = (self.ROOT / "CONTRIBUTING.md").read_text()
        names = re.findall(r"issues/new\?template=([\w-]+\.yml)", text)
        self.assertEqual(names, ["add-letters.yml", "add-labels.yml", "report-mistake.yml"])
        self.assertLess(text.index("template=add-letters.yml"), text.index("pull request"))
        for n in names:
            form = (self.ROOT / ".github/ISSUE_TEMPLATE" / n).read_text()
            self.assertIn("name:", form)
            self.assertIn("required: true", form)

    def test_the_labels_form_asks_what_a_training_pipeline_filters_on(self):
        import re
        form = (self.ROOT / ".github/ISSUE_TEMPLATE/add-labels.yml").read_text()
        for field in ("models", "reserved", "surface", "licence"):
            block = re.search(rf"id: {field}\n(.*?)(?=\n  - type:|\Z)", form, re.S)
            self.assertIsNotNone(block, field)
            self.assertIn("required: true", block.group(1), field)
        guide = (self.ROOT / "CONTRIBUTING.md").read_text()
        for word in ("`models`", "`models_complete`", "`licence_spdx`", "`surface_snapped`", "`yes`"):
            self.assertIn(word, guide, word)

    def test_no_form_text_breaks_the_yaml(self):
        # an unquoted value holding ": " or " #" ends the value there, and GitHub then drops the whole form
        import re
        for f in sorted((self.ROOT / ".github/ISSUE_TEMPLATE").glob("*.yml")):
            for line in f.read_text().splitlines():
                m = re.match(r"\s*(?:- )?(?:label|description|placeholder|title|name|about): (.*)$", line)
                if m and not m.group(1).startswith(('"', "'")):
                    self.assertNotRegex(m.group(1), r": | #", (f.name, line.strip()[:60]))

    def test_guide_says_what_happens_to_a_pull_request(self):
        # a contributor reads, before opening one, that the library measures every letter against its ink map, that a
        # letter drawn off it enters marked and loads only when asked for, that what is not a whole letter does not enter, that
        # the list comes back and that the pull request is closed with the revision that carries it
        guide = (self.ROOT / "CONTRIBUTING.md").read_text()
        head = "### What happens to a pull request"
        self.assertIn(head, guide)
        self.assertLess(guide.index("### Then, for ink labels"), guide.index(head))
        self.assertLess(guide.index(head), guide.index("### Changing labels already in the library"))
        section = guide[guide.index(head):guide.index("### Changing labels already in the library")]
        for word in ("flat scan", "ink map", "selection", "unchanged", "list", "closed", "Drawing guidance",
                     "max_ink_beyond_map", "checks/letter_checks.parquet", "letter_checks.measure", "20 %"):
            self.assertIn(word, section, word)
        self.assertNotIn("stays out", section)                   # a whole letter drawn off the map enters, marked
        self.assertNotIn("Once merged", guide)                   # the catalogue is generated: nothing is merged by hand
        for f in ("README.md", "AGENTS.md"):
            self.assertIn("What happens to a pull request", (self.ROOT / f).read_text(), f)

    def test_letters_command_documented_for_agents(self):
        for f in ("CONTRIBUTING.md", "AGENTS.md"):
            self.assertIn("herculabel.contribute --letters", (self.ROOT / f).read_text())
