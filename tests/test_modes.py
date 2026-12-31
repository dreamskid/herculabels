"""Tests of the trust modes: every row is sure_human, sure_model, not_sure or junk, from facts the catalogue already
holds (the row's category, its zone's author caution), and carries that fact beside the mode."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from herculabel import catalogue as C  # noqa: E402
from herculabel import modes as M  # noqa: E402
from herculabel import query as Q  # noqa: E402
from test_model_maps import add_model_map  # noqa: E402
from test_versions import build_root  # noqa: E402

CAUTION = "2026-12-21, the author: experimental, do not train on it"


class Rule(unittest.TestCase):
    def test_four_modes(self):
        self.assertEqual(tuple(M.MODES), ("sure_human", "sure_model", "not_sure", "junk"))

    def test_every_category_of_the_catalogue_has_a_rule(self):
        self.assertEqual(set(C.load()["categories"]) - set(M.BY_CATEGORY), set())

    def test_every_rule_names_a_mode_or_none_and_a_fact(self):
        for cat, (mode, basis) in M.BY_CATEGORY.items():
            self.assertIn(mode, tuple(M.MODES) + (None,), cat)
            self.assertTrue(basis.strip(), cat)

    def test_a_person_s_stroke_is_sure_human(self):
        for cat in ("hand_strokes", "model_assisted_strokes", "ai_proposed_strokes", "fine_scan_labels", "fine_scan_transfer"):
            self.assertEqual(M.of(cat)[0], "sure_human", cat)

    def test_a_model_s_ink_nobody_checked_is_not_sure(self):
        for cat in ("model_labels", "raw_winner_map"):
            self.assertEqual(M.of(cat)[0], "not_sure", cat)

    def test_a_reader_s_ink_inside_a_letter_a_person_read_is_sure_human(self):
        self.assertEqual(M.of("read_letters")[0], "sure_human")      # the viewer's « Sure · human »: drawn, read or corrected

    def test_no_category_is_sure_model_or_junk_by_itself(self):
        self.assertEqual({m for m, _ in M.BY_CATEGORY.values()} & {"sure_model", "junk"}, set())   # only a person's verdict

    def test_the_author_s_caution_comes_first(self):
        mode, basis = M.of("hand_strokes", cautioned=True)
        self.assertEqual(mode, "not_sure")
        self.assertIn("author", basis)

    def test_what_nobody_labelled_has_no_mode(self):
        self.assertIsNone(M.of("halo")[0])

    def test_unknown_category(self):
        with self.assertRaises(KeyError):
            M.of("no_such_category")


class OnALibrary(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        add_model_map(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def caution(self, zone):
        cat = json.loads((self.root / "catalogue.json").read_text())
        for z in cat["zones"]:
            if z["id"] == zone:
                z["author_caution"] = CAUTION
        (self.root / "catalogue.json").write_text(json.dumps(cat))

    def modes(self, **kw):
        t = Q.with_mode(self.root, Q.load(self.root, **kw))
        return list(zip(t.column("zone").to_pylist(), t.column("mode").to_pylist()))

    def test_columns(self):
        t = Q.with_mode(self.root, Q.load(self.root))
        self.assertIn("mode", t.column_names)
        self.assertIn("mode_basis", t.column_names)
        self.assertEqual(set(t.column("mode").to_pylist()), {"sure_human"})
        self.assertTrue(all(b for b in t.column("mode_basis").to_pylist()))

    def test_a_model_map_is_not_sure(self):
        got = dict(self.modes(include_model_maps=True))
        self.assertEqual(got["zm"], "not_sure")
        self.assertEqual(got["za"], "sure_human")

    def test_a_cautioned_zone_is_not_sure(self):
        self.caution("za")
        got = dict(self.modes(include_cautioned=True))
        self.assertEqual(got["za"], "not_sure")
        self.assertEqual(got["zt"], "sure_human")

    def test_load_keeps_the_modes_asked(self):
        t = Q.load(self.root, include_model_maps=True, modes=["not_sure"])
        self.assertEqual(set(t.column("zone").to_pylist()), {"zm"})
        self.assertEqual(set(t.column("mode").to_pylist()), {"not_sure"})

    def test_modes_only_sort_what_the_other_choices_loaded(self):
        self.assertEqual(Q.load(self.root, modes=["not_sure"]).num_rows, 0)     # the model map was not asked for

    def test_a_row_of_another_mode_never_takes_the_place_of_one_asked_for(self):
        self.caution("za")                                # za and zt hold the same stroke; za is preferred, and cautioned
        t = Q.load(self.root, include_cautioned=True, one_per_place=True, prefer=["za"], modes=["sure_human"])
        self.assertEqual(set(t.column("zone").to_pylist()), {"zt"})
        self.assertEqual(t.column("scribble_id").to_pylist(), ["u1"])

    def test_load_without_modes_is_unchanged(self):
        self.assertNotIn("mode", Q.load(self.root).column_names)

    def test_an_unknown_mode_is_refused(self):
        with self.assertRaises(ValueError):
            Q.load(self.root, modes=["sure"])

    def test_counts(self):
        t = Q.load(self.root, include_model_maps=True)
        self.assertEqual(Q.mode_counts(self.root, t), {"sure_human": t.num_rows - 1, "sure_model": 0, "not_sure": 1, "junk": 0})


class Checked(unittest.TestCase):
    """A model map's rows that a person's labels of the same segment confirm or contradict (checks/hand_checks.parquet)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = build_root(self.tmp)
        add_model_map(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def check(self, verdict, version=1, row=0):
        import pyarrow as pa
        import pyarrow.parquet as pq
        t = Q.load(self.root, zones=["zm"])
        (self.root / "checks").mkdir(exist_ok=True)
        pq.write_table(pa.table({"annotation": t.column("annotation").to_pylist()[:1],
                                 "annotation_version": pa.array([version], pa.int32()),
                                 "source_row": pa.array([row], pa.int32()), "verdict": [verdict],
                                 "by": pa.array([["labels"]], pa.list_(pa.string()))}),
                       self.root / "checks" / "hand_checks.parquet")

    def mode(self):
        t = Q.with_mode(self.root, Q.load(self.root, zones=["zm"]))
        return t.column("mode").to_pylist()[0], t.column("mode_basis").to_pylist()[0]

    def test_no_check_no_change(self):
        self.assertIsNone(Q.checks(self.root))
        self.assertEqual(self.mode()[0], "not_sure")

    def test_a_row_a_person_confirms_is_sure_model(self):
        self.check("confirmed")
        mode, basis = self.mode()
        self.assertEqual(mode, "sure_model")
        self.assertIn("person", basis)
        self.assertIn("labels", basis)                    # the person's file that judged it is named

    def test_a_row_a_person_contradicts_is_junk(self):
        self.check("contradicted")
        self.assertEqual(self.mode()[0], "junk")

    def test_a_check_of_another_version_of_the_rows_does_not_apply(self):
        self.check("contradicted", version=7)
        self.assertEqual(self.mode()[0], "not_sure")

    def test_a_check_of_another_row_does_not_apply(self):
        self.check("contradicted", row=5)
        self.assertEqual(self.mode()[0], "not_sure")

    def test_a_person_s_rows_are_never_touched(self):
        self.check("contradicted")
        t = Q.with_mode(self.root, Q.load(self.root))
        self.assertEqual(set(t.column("mode").to_pylist()), {"sure_human"})

    def test_load_by_mode_reads_the_checks(self):
        self.check("contradicted")
        self.assertEqual(Q.load(self.root, include_model_maps=True, modes=["junk"]).column("zone").to_pylist(), ["zm"])
        self.assertEqual(Q.load(self.root, include_model_maps=True, modes=["not_sure"]).num_rows, 0)

    def test_the_table_of_checks(self):
        self.check("confirmed")
        self.assertEqual(Q.checks(self.root).column("verdict").to_pylist(), ["confirmed"])


if __name__ == "__main__":
    unittest.main()
