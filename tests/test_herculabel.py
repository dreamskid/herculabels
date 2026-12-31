"""Tests of the public package: catalogue rules, row checks, queries, contributions."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from herculabel import catalogue as C  # noqa: E402
from herculabel import contribute as N  # noqa: E402
from herculabel import query as Q  # noqa: E402
from herculabel import records as R  # noqa: E402

CAT = {
    "categories": {"hand_strokes": {"labels": ["ink", "no_ink"], "what": "drawn"},
                   "halo": {"labels": ["unlabelled"], "what": "band"}},
    "volumes": {"PHercA": {"volume": "111", "um": 8.64, "kev": 116, "z_size": 300, "gp": True},
                "PHercB": {"volume": "222", "um": 9.362, "kev": 113, "z_size": None, "gp": False}},
    "prize_guard_margin_vx": 10,
    "grand_prize_scrolls": ["PHercA", "PHercG"],
    "zones": [
        {"id": "za", "scroll": "PHercA", "categories": ["hand_strokes"], "reserved_model": "no", "held_out_by": None,
         "team_split": None, "reserved_model_basis": "documented"},
        {"id": "zb", "scroll": "PHercB", "categories": ["hand_strokes", "halo"], "reserved_model": "no",
         "held_out_by": "someone: their evaluation sheet", "team_split": "validation", "reserved_model_basis": "inferred"},
        {"id": "zc", "scroll": "PHercB", "categories": ["hand_strokes"], "reserved_model": "not recorded",
         "held_out_by": None, "team_split": None}],
    "files": [],
}


def row(scroll, zone, z, label="ink", category="hand_strokes", sid="s"):
    return {"scroll": scroll, "volume": CAT["volumes"][scroll]["volume"], "scribble_id": sid, "label": label,
            "grown": False, "parent_id": None, "points_zyx": [[z, 1.0, 1.0], [z, 2.0, 1.0]],
            "normals_zyx": [[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]], "canvas": "c", "category": category, "zone": zone,
            "ink_depth_vx": None}


class Rules(unittest.TestCase):
    def test_floor_and_guard(self):
        self.assertEqual(C.reserved_floor(CAT, "PHercA"), 200)
        self.assertEqual(C.prize_guard_z(CAT, "PHercA"), 190)
        self.assertIsNone(C.prize_guard_z(CAT, "PHercB"))

    def test_flags(self):
        t = R.from_rows(CAT, [row("PHercA", "za", 100.0), row("PHercA", "za", 195.0), row("PHercB", "zc", 5.0),
                              row("PHercB", "zb", 5.0)])
        self.assertEqual(t.column("prize_3d").to_pylist(), [True, False, False, True])
        why = t.column("prize_3d_reason").to_pylist()
        self.assertIn("reserved top third", why[1])
        self.assertIn("not recorded", why[2])

    def test_nan_point_never_allowed(self):
        r = row("PHercA", "za", 100.0)
        r["points_zyx"][1][0] = float("nan")
        t = R.from_rows(CAT, [r])
        self.assertFalse(t.column("prize_3d")[0].as_py())

    def test_check(self):
        good = R.from_rows(CAT, [row("PHercB", "zb", 5.0)])
        self.assertEqual(R.check(CAT, good), [])
        bad = R.from_rows(CAT, [row("PHercB", "zb", 5.0, label="air")])
        self.assertTrue(any("not allowed" in b for b in R.check(CAT, bad)))
        forged = good.set_column(good.schema.get_field_index("prize_3d"), "prize_3d", pa.array([False]))
        self.assertTrue(any("3D-prize flag" in b for b in R.check(CAT, forged)))


    def test_a_normal_is_finite_and_of_unit_length(self):
        for wrong in ([0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [float("nan"), 0.0, 1.0], [0.6, 0.6, 0.6]):
            r = row("PHercB", "zb", 5.0)
            r["normals_zyx"] = [[1.0, 0.0, 0.0], wrong]
            bad = R.check(CAT, R.from_rows(CAT, [r]))
            self.assertTrue(any("normal" in b and "unit length" in b for b in bad), (wrong, bad))
        r = row("PHercB", "zb", 5.0)
        r["normals_zyx"] = [[0.6, 0.8, 0.0], [0.0, 0.6, 0.8]]
        self.assertEqual(R.check(CAT, R.from_rows(CAT, [r])), [])
        r["normals_zyx"] = None                                     # an annotation that lies on no surface
        self.assertEqual(R.check(CAT, R.from_rows(CAT, [r])), [])

    def test_a_point_or_a_normal_that_is_missing_is_named(self):
        """A null in place of a point or of a normal (a table built by hand) is a problem of that row, not a crash."""
        r = row("PHercB", "zb", 5.0)
        good = R.from_rows(CAT, [r])
        pts = good.column("points_zyx").to_pylist()
        pts[0][1] = None
        t = good.set_column(good.schema.get_field_index("points_zyx"), "points_zyx",
                            pa.array(pts, good.schema.field("points_zyx").type))
        self.assertTrue(any("not three numbers" in b for b in R.check(CAT, t)), R.check(CAT, t))
        nrm = good.column("normals_zyx").to_pylist()
        nrm[0][1] = None
        t = good.set_column(good.schema.get_field_index("normals_zyx"), "normals_zyx",
                            pa.array(nrm, good.schema.field("normals_zyx").type))
        self.assertTrue(any("normal" in b for b in R.check(CAT, t)), R.check(CAT, t))


class Guards(unittest.TestCase):
    def test_grand_prize_scroll_marked_not_gp_is_a_problem(self):
        cat = json.loads(json.dumps(CAT))
        cat["volumes"]["PHercG"] = {"volume": "333", "um": 8.64, "kev": 116, "z_size": 300, "gp": False}
        cat["zones"].append({"id": "zg", "scroll": "PHercG", "categories": ["hand_strokes"], "reserved_model": "no",
                             "held_out_by": None, "team_split": None})
        r = row("PHercA", "za", 1.0)
        r.update(scroll="PHercG", volume="333", zone="zg")
        r["points_zyx"] = [[299.0, 1.0, 1.0]]
        r["normals_zyx"] = []
        t = R.from_rows(cat, [r])
        self.assertFalse(t.column("prize_3d")[0].as_py())
        self.assertTrue(any("Grand Prize" in b for b in R.check(cat, t)))

    def test_unknown_scroll_reported_not_raised(self):
        cat = json.loads(json.dumps(CAT))
        cat["zones"].append({"id": "zu", "scroll": "PHercU", "categories": ["hand_strokes"], "reserved_model": "no",
                             "held_out_by": None, "team_split": None})
        r = row("PHercA", "za", 1.0)
        r.update(scroll="PHercU", zone="zu")
        t, problems = N.prepare(cat, [r])
        self.assertFalse(t.column("prize_3d")[0].as_py())
        self.assertTrue(any("not in the catalogue's volumes" in b for b in problems))


class Query(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        root = Path(self.d.name)
        files = []
        for zone, scroll, rows in (("za", "PHercA", [row("PHercA", "za", 100.0), row("PHercA", "za", 195.0)]),
                                   ("zb", "PHercB", [row("PHercB", "zb", 5.0)]),
                                   ("zc", "PHercB", [row("PHercB", "zc", 5.0)])):
            p = root / "3d" / scroll / zone / "c.parquet"
            p.parent.mkdir(parents=True)
            pq.write_table(R.from_rows(CAT, rows), p)
            files.append({"path": str(p.relative_to(root)), "zone": zone, "overlaps": []})
        files[0]["overlaps"] = [{"zone": "zb", "share_of_points_within_4vx": 0.3, "opposite_label_points_within_1vx": 0}]
        cat = dict(CAT, files=files)
        (root / "catalogue.json").write_text(json.dumps(cat))
        self.root = root

    def tearDown(self):
        self.d.cleanup()

    def test_prize_rows(self):
        t = Q.load(self.root, prize_3d=True)
        self.assertEqual(sorted(t.column("zone").to_pylist()), ["za", "zb"])

    def test_scroll_and_held_out(self):
        t = Q.load(self.root, scroll="PHercB", exclude_held_out=True)
        self.assertEqual(t.column("zone").to_pylist(), ["zc"])

    def test_exclude_files_overlapping_zones(self):
        t = Q.load(self.root, exclude_overlapping=["zb"])
        self.assertNotIn("za", t.column("zone").to_pylist())

    def test_documented_only(self):
        t = Q.load(self.root, prize_3d=True, documented_only=True)
        self.assertEqual(t.column("zone").to_pylist(), ["za"])

    def test_stos_keeps_every_stos_label(self):
        out = Path(self.d.name) / "stos2.parquet"
        t = R.from_rows(CAT, [row("PHercB", "zb", 5.0), row("PHercB", "zb", 5.0, label="unlabelled", category="halo")])
        t = t.set_column(t.schema.get_field_index("label"), "label", pa.array(["air", "unlabelled"]))
        Q.to_stos(t, out)
        self.assertEqual(pq.read_table(out).column("label").to_pylist(), ["air"])

    def test_stos_columns(self):
        out = Path(self.d.name) / "stos.parquet"
        Q.to_stos(Q.load(self.root, prize_3d=True), out)
        self.assertEqual(pq.read_table(out).column_names,
                         ["scroll", "scribble_id", "label", "grown", "parent_id", "points_zyx"])


class OnePerPlace(unittest.TestCase):
    """The same papyrus annotated by several sources: keep one annotation per place, the preferred source first
    (the library's author, 2026-12-19)."""

    def table(self):
        return R.from_rows(CAT, [row("PHercB", "zb", 5.0, sid="b1"), row("PHercB", "zc", 6.0, sid="c1"),
                                 row("PHercB", "zc", 60.0, sid="c2"), row("PHercA", "za", 5.0, sid="a1")])

    def test_preferred_zone_wins_where_both_annotate(self):
        t = Q.one_per_place(self.table(), prefer=["zc", "zb"])
        self.assertEqual(sorted(t.column("scribble_id").to_pylist()), ["a1", "c1", "c2"])

    def test_default_order_keeps_one_and_the_rest(self):
        t = Q.one_per_place(self.table())
        ids = sorted(t.column("scribble_id").to_pylist())
        self.assertEqual(len(ids), 3)
        self.assertIn("c2", ids)                         # a place only one source annotated stays
        self.assertIn("a1", ids)                         # another scroll is never compared

    def test_far_rows_all_kept(self):
        t = Q.one_per_place(self.table(), across_vx=0.5)
        self.assertEqual(t.num_rows, 4)

    def test_the_next_sheet_is_another_place(self):
        """Sheets lie 5-6 voxels apart: a row 5.5 voxels along the normal is on the neighbouring sheet, kept."""
        t = R.from_rows(CAT, [row("PHercB", "zb", 5.0, sid="b1"), row("PHercB", "zc", 10.5, sid="c1")])
        self.assertEqual(Q.one_per_place(t, prefer=["zb"]).num_rows, 2)

    def test_a_sparse_kept_grid_still_covers_its_sheet(self):
        """A source whose blank lines lie 27 voxels apart still holds the papyrus between them."""
        kept = [dict(row("PHercB", "zb", 5.0, sid=f"b{y}"), points_zyx=[[5.0, float(y), float(x)] for x in range(1, 31, 3)],
                     normals_zyx=[[1.0, 0.0, 0.0]] * 10) for y in (0, 27)]   # a point every 3 voxels, as converted
        mid = dict(row("PHercB", "zc", 5.0, sid="c1"), points_zyx=[[5.0, 13.0, 5.0], [5.0, 13.0, 20.0]])
        t = Q.one_per_place(R.from_rows(CAT, kept + [mid]), prefer=["zb"])
        self.assertEqual(sorted(t.column("scribble_id").to_pylist()), ["b0", "b27"])

    def test_through_load(self):
        t = Q.load(self.root_with_two(), one_per_place=True, prefer=["zb"])
        self.assertEqual(t.column("zone").to_pylist(), ["zb"])

    def root_with_two(self):
        self.d = tempfile.TemporaryDirectory()
        root = Path(self.d.name)
        files = []
        for zone in ("zb", "zc"):
            p = root / "3d" / "PHercB" / zone / "c.parquet"
            p.parent.mkdir(parents=True)
            pq.write_table(R.from_rows(CAT, [row("PHercB", zone, 5.0)]), p)
            files.append({"path": str(p.relative_to(root)), "zone": zone, "overlaps": []})
        (root / "catalogue.json").write_text(json.dumps(dict(CAT, files=files)))
        return root


class Contribute(unittest.TestCase):
    def test_new_rows_checked_and_flagged(self):
        rows = [row("PHercB", "zb", 5.0, sid="new1"), row("PHercA", "za", 250.0, sid="new2")]
        t, problems = N.prepare(CAT, rows)
        self.assertEqual(problems, [])
        self.assertEqual(t.column("prize_3d").to_pylist(), [True, False])

    def test_unknown_zone_refused(self):
        t, problems = N.prepare(CAT, [row("PHercB", "nope", 5.0)])
        self.assertTrue(problems)


if __name__ == "__main__":
    unittest.main()


class CatalogueCheck(unittest.TestCase):
    """What a pull request on the catalogue must give for a new zone (run by the repository's checks)."""

    def zone(self, **kw):
        z = {"id": "new_zone", "scroll": "PHerc0139", "winners": "A. Author", "categories": ["hand_strokes"],
             "licence": "CC BY-NC 4.0", "licence_spdx": "CC-BY-NC-4.0", "urls": ["https://example.org/labels"],
             "reserved_model": "no", "reserved_model_evidence": "drawn by hand on the CT", "models": [],
             "models_complete": True, "surface_snapped": "no"}
        z.update(kw)
        return z

    def with_zone(self, **kw):
        cat = C.load()
        cat["zones"] = cat["zones"] + [self.zone(**kw)]
        return C.catalogue_problems(cat)

    def test_the_published_catalogue_passes(self):
        cat = C.load()
        self.assertEqual(C.catalogue_problems(cat), [])

    def test_a_complete_zone_passes(self):
        cat = C.load(); cat["zones"] = cat["zones"] + [self.zone()]
        self.assertEqual(C.catalogue_problems(cat), [])

    def test_missing_or_wrong_fields_are_named(self):
        cat = C.load()
        for bad, word in ((self.zone(licence=""), "licence"), (self.zone(urls=[]), "urls"),
                          (self.zone(categories=["pen"]), "categor"), (self.zone(scroll="PHerc9999"), "scroll"),
                          (self.zone(reserved_model="maybe"), "reserved_model"), (self.zone(winners=""), "authors"),
                          (self.zone(id=cat["zones"][0]["id"]), "twice")):
            c = dict(cat); c["zones"] = cat["zones"] + [bad]
            p = C.catalogue_problems(c)
            self.assertTrue(any(word in x for x in p), (word, p))

    # What a training pipeline filters on (a reader maker's feedback, 2026-12-22): asked of every new zone.
    def test_the_licence_identifier_is_asked(self):
        z = self.zone()
        del z["licence_spdx"]
        cat = C.load(); cat["zones"] = cat["zones"] + [z]
        self.assertTrue(any("licence_spdx" in x for x in C.catalogue_problems(cat)))

    def test_labels_made_with_a_model_name_it(self):
        guide = {"name": "some-reader", "used_as": "guide", "weights": "not recorded"}
        for category in ("model_assisted_strokes", "ai_proposed_strokes", "raw_winner_map", "model_labels"):
            p = self.with_zone(categories=[category], models=[], models_complete=False)
            self.assertTrue(any("names no model" in x for x in p), (category, p))
            self.assertEqual(self.with_zone(categories=[category], models=[guide], models_complete=True), [])
        self.assertEqual(self.with_zone(categories=["hand_strokes"], models=[], models_complete=True), [])

    def test_a_model_entry_says_its_name_its_use_and_its_weights(self):
        ok = {"name": "some-reader", "used_as": "map", "weights": "sha256 abc"}
        for bad in (dict(ok, used_as="teacher"), dict(ok, name=""), {k: v for k, v in ok.items() if k != "weights"},
                    "some-reader"):
            p = self.with_zone(models=[bad])
            self.assertTrue(any("models" in x for x in p), (bad, p))
        self.assertTrue(any("models" in x for x in self.with_zone(models=None)))
        self.assertTrue(any("models_complete" in x for x in self.with_zone(models=[ok], models_complete="yes")))
        self.assertEqual(self.with_zone(models=[dict(ok, weights="not recorded")]), [])

    def test_whether_the_surface_was_snapped_is_said(self):
        self.assertTrue(any("surface_snapped" in x for x in self.with_zone(surface_snapped="maybe")))
        z = self.zone(); del z["surface_snapped"]
        cat = C.load(); cat["zones"] = cat["zones"] + [z]
        self.assertTrue(any("surface_snapped" in x for x in C.catalogue_problems(cat)))
        self.assertTrue(any("surface_snap_method" in x for x in self.with_zone(surface_snapped="yes")))      # with what
        self.assertEqual(self.with_zone(surface_snapped="yes", surface_snap_method="a tool, its link"), [])
        self.assertEqual(self.with_zone(surface_snapped="not recorded"), [])
