"""Letters read on the canvases: one row per physical sign."""
import json
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from herculabel import letters as L
from herculabel import query


def sign(**kw):
    row = {"annotation": "a1", "scroll": "PHerc0306B", "zone": "z", "canvas": "c", "letter": "Χ", "candidates": ["Χ"],
           "raw_reading": "χ", "certainty": "sure", "certainty_raw": "sure", "box_yx": [10, 20, 40, 60],
           "pixel_um": 8.45, "size_mm": [0.25, 0.34], "prize_3d": True, "z_min": 100.0, "z_max": 120.0, "line": 1,
           "position_in_line": 1, "source_sign_id": "1", "context": None, "read_by": "R", "box_placed_by": "R",
           "box_origin": "published", "read_date": "2026-10-22", "source_url": "https://example.org", "licence": "MIT",
           "note": None}
    row.update(kw)
    return row


class Normalize(unittest.TestCase):
    def test_a_plain_letter(self):
        self.assertEqual(L.normalize("χ"), ("Χ", False))

    def test_the_underdot_marks_doubt_and_goes(self):
        self.assertEqual(L.normalize("α̣"), ("Α", True))

    def test_accents_breathings_and_iota_subscript_go(self):
        self.assertEqual(L.normalize("ἱ"), ("Ι", False))
        self.assertEqual(L.normalize("ὸ"), ("Ο", False))
        self.assertEqual(L.normalize("ῃ"), ("Η", False))

    def test_lunate_and_final_sigma_are_sigma(self):
        for s in ("ϲ", "Ϲ", "ς", "σ"):
            self.assertEqual(L.normalize(s)[0], "Σ")
        self.assertEqual(L.normalize("ϲ̣"), ("Σ", True))

    def test_names_of_letters(self):
        self.assertEqual(L.normalize("theta"), ("Θ", False))

    def test_not_one_greek_letter_is_refused(self):
        for bad in ("ab", "x", "", "αβ", "[ν"):
            with self.assertRaises(ValueError):
                L.normalize(bad)

    def test_restored_letters_are_dropped_from_a_reading(self):
        self.assertEqual(L.read_signs("γινόμε[νον"), ["γ", "ι", "ν", "ό", "μ", "ε"])
        self.assertEqual(L.read_signs("ἀ̣νθρώπ̣[ου"), ["ἀ̣", "ν", "θ", "ρ", "ώ", "π̣"])
        self.assertEqual(L.read_signs("ἔ]λεγον"), ["λ", "ε", "γ", "ο", "ν"])
        self.assertEqual(L.read_signs("δι᾽ αὑτὸ"), ["δ", "ι", "α", "ὑ", "τ", "ὸ"])


class Check(unittest.TestCase):
    def test_a_good_table(self):
        self.assertEqual(L.check(L.table([sign()])), [])

    def test_the_primary_letter_is_among_the_candidates(self):
        self.assertTrue(L.check(L.table([sign(letter="Ο", candidates=["Ε"])])))

    def test_candidates_are_canonical_capitals(self):
        self.assertTrue(L.check(L.table([sign(candidates=["Χ", "x"])])))

    def test_box_origin_and_certainty_are_known_words(self):
        self.assertTrue(L.check(L.table([sign(box_origin="guessed")])))
        self.assertTrue(L.check(L.table([sign(certainty="maybe")])))

    def test_box_is_ordered_y0_x0_y1_x1(self):
        self.assertTrue(L.check(L.table([sign(box_yx=[40, 20, 10, 60])])))
        self.assertTrue(L.check(L.table([sign(box_yx=[10, 20, 40])])))

    def test_one_row_per_sign(self):
        self.assertTrue(L.check(L.table([sign(), sign()])))

    def test_a_trace_without_primary_letter_is_allowed(self):
        self.assertEqual(L.check(L.table([sign(letter=None, candidates=[], raw_reading="·")])), [])

    def test_ai_placed_origin_is_known_and_flagged(self):
        self.assertIn("placed_by_ai_from_edition", L.BOX_ORIGINS)
        self.assertIn("placed_by_ai_from_edition", L.AI_PLACED)
        self.assertNotIn("placed_by_ai_from_edition", L.DRAWN_BY_AUTHOR)
        self.assertEqual(L.check(L.table([sign(box_origin="placed_by_ai_from_edition")])), [])


class AiPlacedLettersLeftOutOfACopy(unittest.TestCase):
    """The documented download leaves the model maps' zones out (`*team_2um_map_*`), and with them the letters files
    of the boxes placed by AI agents on those maps. Asked for and not there, they are refused with the command that
    fetches them: an answer without them would read as « this library holds none »."""
    AI_FILE = "letters/3d/2.40um/PHerc1667/team_2um_map_pherc1667/seg1.letters.parquet"

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.root = Path(self.d.name)
        p = self.root / L.path_of("3d/8.64um/PHerc0306B/z/c.parquet")
        p.parent.mkdir(parents=True)
        pq.write_table(L.table([sign(source_sign_id="1")]), p)

    def tearDown(self):
        self.d.cleanup()

    def catalogue(self, **more):
        (self.root / "catalogue.json").write_text(json.dumps(dict({"zones": [], "files": []}, **more)))

    def put_ai_file(self):
        p = self.root / self.AI_FILE
        p.parent.mkdir(parents=True)
        pq.write_table(L.table([sign(source_sign_id="4", scroll="PHerc1667", zone="team_2um_map_pherc1667",
                                     canvas="seg1", box_origin="placed_by_ai_from_edition")]), p)

    def test_asked_for_and_not_in_the_copy_they_are_refused_with_the_command_that_fetches_them(self):
        self.catalogue(ai_placed_letters={"rows": 1, "files": [self.AI_FILE]})
        with self.assertRaises(FileNotFoundError) as e:
            query.letters(self.root, include_ai_placed=True)
        said = str(e.exception)
        self.assertIn('--include "letters/*"', said)
        self.assertIn("Dreamskid/herculabels", said)
        self.assertIn(self.AI_FILE, said)
        self.assertIn("1 of 1", said)
        # with snapshot_download the pattern that leaves the model maps out wins over `allow_patterns`: the call
        # that fetches these files is one of its own, without it
        self.assertIn('allow_patterns=["letters/*"]', said)
        self.assertIn("without the `ignore_patterns` that leave the model maps out", said)
        self.assertNotIn("among the `allow_patterns`", said)

    def test_not_asked_for_the_copy_is_read_as_before(self):
        self.catalogue(ai_placed_letters={"rows": 1, "files": [self.AI_FILE]})
        self.assertEqual(query.letters(self.root).num_rows, 1)

    def test_in_the_copy_they_are_read(self):
        self.catalogue(ai_placed_letters={"rows": 1, "files": [self.AI_FILE]})
        self.put_ai_file()
        self.assertEqual(query.letters(self.root, include_ai_placed=True).num_rows, 2)

    def test_a_copy_whose_catalogue_lists_none_is_read_as_it_is(self):
        self.catalogue()
        self.assertEqual(query.letters(self.root, include_ai_placed=True).num_rows, 1)

    def test_a_folder_without_a_catalogue_is_read_as_it_is(self):
        # a library built with the package, a test folder: what the published catalogue lists says nothing of it
        self.assertEqual(query.letters(self.root, include_ai_placed=True).num_rows, 1)

    def test_the_published_catalogue_lists_the_letters_files_of_ai_placed_boxes(self):
        from herculabel import catalogue as C
        cat = C.load()
        fact = cat.get("ai_placed_letters")
        self.assertTrue(fact and fact["files"], "the published catalogue names no letters file of AI-placed boxes")
        self.assertEqual(fact["files"], sorted(set(fact["files"])))
        self.assertTrue(all(f.startswith("letters/") and f.endswith(".letters.parquet") for f in fact["files"]))
        self.assertGreaterEqual(fact["rows"], len(fact["files"]))

    def test_every_text_that_leaves_the_model_maps_out_says_how_to_fetch_these_letters(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("README.md", "AGENTS.md", "hf/dataset_card.md", "llms.txt"):
            text = (root / name).read_text()
            if "team_2um_map_*" in text:
                self.assertIn('letters/*', text, f"{name} leaves the model maps out and does not say how to fetch "
                                                 f"the AI-placed letters filed in their zones")
        for name in ("README.md", "AGENTS.md", "hf/dataset_card.md"):
            self.assertIn('--include "letters/*"', (root / name).read_text(), name)


class Path_(unittest.TestCase):
    def test_letters_sit_beside_the_rows(self):
        self.assertEqual(L.path_of("3d/8.64um/PHerc0306B/z/c.parquet"), "letters/3d/8.64um/PHerc0306B/z/c.letters.parquet")


class Query(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        root = Path(self.d.name)
        rows = [sign(source_sign_id="1"),
                sign(source_sign_id="2", letter="Ο", candidates=["Ο", "Ε"], raw_reading="ο", certainty="uncertain",
                     box_yx=[100, 20, 130, 60]),
                sign(source_sign_id="3", letter="Ε", candidates=["Ε"], raw_reading="ε̣", box_yx=[200, 20, 230, 60],
                     box_origin="placed_from_published_figure", prize_3d=False),
                sign(source_sign_id="4", scroll="PHerc1667", zone="team_2um_map_pherc1667", canvas="seg1",
                     letter="Ζ", candidates=["Ζ"], raw_reading="Ζ", box_yx=[300, 20, 340, 60],
                     box_origin="placed_by_ai_from_edition", box_placed_by="nerln (AI agents)", prize_3d=True)]
        p = root / L.path_of("3d/8.64um/PHerc0306B/z/c.parquet")
        p.parent.mkdir(parents=True)
        pq.write_table(L.table(rows[:3]), p)
        p2 = root / L.path_of("3d/2.40um/PHerc1667/team_2um_map_pherc1667/seg1.parquet")
        p2.parent.mkdir(parents=True)
        pq.write_table(L.table(rows[3:]), p2)
        self.root = root

    def tearDown(self):
        self.d.cleanup()

    def test_all(self):
        self.assertEqual(query.letters(self.root).num_rows, 3)

    def test_ai_placed_excluded_by_default_and_loaded_when_asked(self):
        self.assertEqual(query.letters(self.root, letter="Ζ").num_rows, 0)
        got = query.letters(self.root, include_ai_placed=True)
        self.assertEqual(got.num_rows, 4)
        self.assertEqual(query.letters(self.root, letter="Ζ", include_ai_placed=True)["source_sign_id"].to_pylist(), ["4"])

    def test_select_itself_leaves_ai_placed_out_unless_asked(self):
        t = L.table([sign(source_sign_id="1"), sign(source_sign_id="4", box_origin="placed_by_ai_from_edition")])
        self.assertEqual(L.select(t)["source_sign_id"].to_pylist(), ["1"])
        self.assertEqual(L.select(t, include_ai_placed=True)["source_sign_id"].to_pylist(), ["1", "4"])

    def test_a_letter_accepted_by_eye_is_loaded_but_is_not_its_author_s_box(self):
        origin = "proposed_by_ai_accepted_by_eye"
        self.assertIn(origin, L.BOX_ORIGINS)
        self.assertNotIn(origin, L.AI_PLACED)
        t = pa.Table.from_pylist([{f.name: (origin if f.name == "box_origin" else None) for f in L.SCHEMA}], schema=L.SCHEMA)
        self.assertEqual(L.select(t).num_rows, 1)
        self.assertEqual(L.select(t, published_boxes_only=True).num_rows, 0)

    def test_published_boxes_only_never_includes_ai_placed(self):
        got = query.letters(self.root, published_boxes_only=True, include_ai_placed=True)
        self.assertEqual(got["source_sign_id"].to_pylist(), ["1", "2"])

    def test_only_ai_placed_root_returns_empty_with_full_schema_by_default(self):
        with tempfile.TemporaryDirectory() as e:
            p = Path(e) / L.path_of("3d/2.40um/PHerc1667/team_2um_map_pherc1667/seg1.parquet")
            p.parent.mkdir(parents=True)
            pq.write_table(L.table([sign(source_sign_id="4", box_origin="placed_by_ai_from_edition")]), p)
            t = query.letters(e)
            self.assertEqual(t.num_rows, 0)
            self.assertEqual(t.schema.names, L.SCHEMA.names + ["ink_beyond_map_share"])
            self.assertEqual(query.letters(e, include_ai_placed=True).num_rows, 1)

    def test_by_letter_primary_only_then_with_alternatives(self):
        self.assertEqual(query.letters(self.root, letter="Ε")["source_sign_id"].to_pylist(), ["3"])
        self.assertEqual(sorted(query.letters(self.root, letter="Ε", include_alternatives=True)["source_sign_id"]
                                .to_pylist()), ["2", "3"])

    def test_filters(self):
        self.assertEqual(query.letters(self.root, published_boxes_only=True).num_rows, 2)
        self.assertEqual(query.letters(self.root, prize_3d=True).num_rows, 2)
        self.assertEqual(query.letters(self.root, prize_3d=True, include_ai_placed=True).num_rows, 3)
        self.assertEqual(query.letters(self.root, certainty="sure").num_rows, 2)
        self.assertEqual(query.letters(self.root, certainty="sure", include_ai_placed=True).num_rows, 3)

    def test_published_boxes_only_keeps_boxes_drawn_by_their_author(self):
        rows = [sign(source_sign_id=str(i), box_origin=o, box_yx=[0, i * 10, 5, i * 10 + 5])
                for i, o in enumerate(L.BOX_ORIGINS)]
        t = L.table(rows)
        self.assertEqual(sorted(L.select(t, published_boxes_only=True)["box_origin"].to_pylist()),
                         ["published", "published_box_linked_to_announcement"])
        self.assertEqual(sorted(L.select(t, published_boxes_only=True, include_ai_placed=True)["box_origin"].to_pylist()),
                         ["published", "published_box_linked_to_announcement"])

    def test_lowercase_or_accented_letter_is_understood(self):
        self.assertEqual(query.letters(self.root, letter="χ").num_rows, 1)

    def test_no_letters_folder_gives_an_empty_table(self):
        with tempfile.TemporaryDirectory() as e:
            t = query.letters(e)
            self.assertEqual(t.num_rows, 0)
            self.assertEqual(t.schema.names, L.SCHEMA.names + ["ink_beyond_map_share"])


if __name__ == "__main__":
    unittest.main()
