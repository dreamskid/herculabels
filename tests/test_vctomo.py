"""Tests for loading and converting 3D annotations onto the 2026-12-23 vctomo-pag1000 scans."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from herculabel import catalogue as C
from herculabel import query as Q
from herculabel import records as R
from herculabel import versions as V
from herculabel import vctomo as VT


EXPECTED_SCROLLS = {
    "PHerc0009B", "PHerc0139", "PHerc0211", "PHerc0343",
    "PHerc0343P", "PHerc0358", "PHerc0814", "PHerc1447",
}


def _mini_root(tmp: Path, entries):
    """Build a minimal HercuLabels data root containing the given (scroll, zone, file_name, rows) tuples."""
    cat = C.load()
    keep_zones = {z for _, z, _, _ in entries}
    zmap = {z["id"]: z for z in cat["zones"]}
    mini_cat = {
        "title": cat["title"],
        "format": cat["format"],
        "schema": cat["schema"],
        "categories": cat["categories"],
        "volumes": cat["volumes"],
        "grand_prize_scrolls": cat["grand_prize_scrolls"],
        "prize_guard_margin_vx": cat["prize_guard_margin_vx"],
        "zones": [zmap[z] for z in sorted(keep_zones)],
        "files": [],
        "model_map_files": [],
    }
    vers = {"annotations": {}}
    for scroll, zone, fname, rows in entries:
        z = zmap[zone]
        vol = C.zone_scan(cat, z)["volume"]
        um = C.zone_scan(cat, z)["um"]
        shelf = "8.64um" if um < 9.0 else ("9.36um" if um < 9.5 else "2.40um")
        rel = f"3d/{shelf}/{scroll}/{zone}/{fname}.parquet"
        p = tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        full_rows = []
        for idx, r in enumerate(rows):
            full_rows.append({
                "scroll": scroll,
                "volume": r.get("volume", vol),
                "scribble_id": r.get("scribble_id", f"s{idx}"),
                "label": r.get("label", "ink"),
                "grown": False,
                "parent_id": "",
                "points_zyx": r["points_zyx"],
                "normals_zyx": r.get("normals_zyx", []),
                "canvas": fname,
                "category": r.get("category", z["categories"][0]),
                "zone": zone,
            })
        t = R.from_rows(cat, full_rows)
        pq.write_table(t, p)
        f_entry = {
            "path": rel,
            "zone": zone,
            "rows": t.num_rows,
            "prize_3d_rows": int(sum(t.column("prize_3d").to_pylist())),
            "has_normals": bool(rows[0].get("normals_zyx")),
            "version": 1,
        }
        if z.get("kind") in Q.MODEL_MAP_KINDS:
            mini_cat["model_map_files"].append(f_entry)
        else:
            mini_cat["files"].append(f_entry)
        aid = fname
        vers["annotations"][aid] = {
            "versions": [{
                "version": 1,
                "geometry_version": None,
                "files": {"rows": {"path": rel}},
            }]
        }
    (tmp / "catalogue.json").write_text(json.dumps(mini_cat))
    (tmp / "versions.json").write_text(json.dumps(vers))
    return tmp


class TestVctomoRegistry(unittest.TestCase):
    def test_exact_eight_scrolls_and_catalogue_start_scans(self):
        self.assertEqual(set(VT.scrolls()), EXPECTED_SCROLLS)
        cat = C.load()
        for sc in EXPECTED_SCROLLS:
            info = VT.info(sc)
            self.assertEqual(info["old_volume"], cat["volumes"][sc]["volume"])
            self.assertNotEqual(info["new_volume"], info["old_volume"])
            self.assertTrue(info["new_volume"].startswith("20261223"))
            self.assertIsInstance(info["new_z_size"], int)
            self.assertGreater(info["new_z_size"], 5000)

    def test_unmapped_scrolls_absent(self):
        for sc in ("PHerc0846A", "PHerc0846B", "PHerc0841", "PHerc0500P2",
                   "PHerc0306B", "PHerc0172", "PHerc1667", "PHercParis4", "PHerc0125"):
            self.assertNotIn(sc, VT.scrolls())
            with self.assertRaises(ValueError):
                VT.info(sc)

    def test_source_credit_recorded(self):
        src = VT.source()
        self.assertIn("AndreasHad04/vctomo-align", src["repository"])
        self.assertEqual(src["licence"], "MIT")
        self.assertTrue(len(src["commit"]) == 40)


class TestVctomoMath(unittest.TestCase):
    def test_roundtrip_all_eight_scrolls(self):
        rng = np.random.default_rng(7)
        for sc in sorted(EXPECTED_SCROLLS):
            info = VT.info(sc)
            cx, cy = info["fine"]["centre"][:2]
            z_hi = info["new_z_size"] - 200
            pts_zyx = np.column_stack([
                rng.uniform(500.0, z_hi, 200),
                rng.uniform(cy - 1500.0, cy + 1500.0, 200),
                rng.uniform(cx - 1500.0, cx + 1500.0, 200),
            ])
            new_zyx = VT.old_to_new(pts_zyx, sc)
            back_zyx = VT.new_to_old(new_zyx, sc)
            err = np.linalg.norm(back_zyx - pts_zyx, axis=1)
            self.assertLess(float(err.max()), 1e-6, f"{sc} max round-trip error {err.max()}")
            # Must actually move the points (not an identity no-op)
            moved = np.linalg.norm(new_zyx - pts_zyx, axis=1)
            self.assertGreater(float(np.median(moved)), 1.0, sc)

    def test_pherc0211_missing_slices_before_and_after(self):
        """Test points just before, inside, and just after every missing slice of PHerc0211."""
        info = VT.info("PHerc0211")
        ms = info["fine"]["missing_slices"]
        self.assertEqual(ms, [4994, 9988, 14982])
        cx, cy = info["fine"]["centre"][:2]
        offsets = [-5.0, -2.0, -1.0, -0.5, -0.1, 0.0, 0.1, 0.5, 1.0, 2.0, 5.0]
        pts = np.array([[m + dz, cy, cx] for m in ms for dz in offsets], dtype=np.float64)
        new_pts = VT.old_to_new(pts, "PHerc0211")
        back_pts = VT.new_to_old(new_pts, "PHerc0211")
        err = np.linalg.norm(back_pts - pts, axis=1)
        self.assertLess(float(err.max()), 1e-6, f"missing slice round-trip max err: {err.max()}")
        # Across each missing slice [m-1, m], new_z must jump by ~2 voxels (1 real step + 1 missing slice)
        for idx, m in enumerate(ms):
            z_before = VT.old_to_new(np.array([[m - 1.0, cy, cx]]), "PHerc0211")[0, 0]
            z_after = VT.old_to_new(np.array([[float(m), cy, cx]]), "PHerc0211")[0, 0]
            self.assertAlmostEqual(z_after - z_before, 2.0 / info["transformation_matrix"][2][2], delta=0.05)

    def test_roundtrip_all_round_the_turn(self):
        """On the 8.64 um scrolls the way back is exact all round a turn, across the step between two rounds."""
        for sc in ("PHerc0009B", "PHerc0343", "PHerc0343P", "PHerc1447"):
            info = VT.info(sc)
            cx, cy = info["fine"]["centre"][:2]
            angles = np.linspace(-np.pi, np.pi, 73)
            r = 1200.0
            pts = np.column_stack([
                np.linspace(1500.0, 3500.0, len(angles)),
                cy + r * np.sin(angles),
                cx + r * np.cos(angles),
            ])
            new_pts = VT.old_to_new(pts, sc)
            back_pts = VT.new_to_old(new_pts, sc)
            self.assertLess(float(np.linalg.norm(back_pts - pts, axis=1).max()), 1e-6, sc)

    def test_way_back_near_the_axis_and_across_parts(self):
        """The way back holds from 0.8 voxel off the axis on, near which the step of the 8.64 um scans turns fastest, and a long
        list moved in parts gives what each point gives alone, a point that is not finite staying nan in its place."""
        angles = np.linspace(0.0, 2.0 * np.pi, 500, endpoint=False)
        for sc in ("PHerc0009B", "PHerc0343", "PHerc0343P", "PHerc1447"):
            cx, cy = VT.info(sc)["fine"]["centre"]
            for r in (0.8, 1.0, 5.0):
                pts = np.column_stack([np.linspace(1500.0, 3500.0, 500), cy + r * np.sin(angles), cx + r * np.cos(angles)])
                back = VT.new_to_old(VT.old_to_new(pts, sc), sc)
                self.assertLess(float(np.linalg.norm(back - pts, axis=1).max()), 1e-3, f"{sc} radius {r}")
        rng = np.random.default_rng(3)
        pts = rng.uniform(1500.0, 3500.0, (300, 3))
        pts[123] = np.nan
        whole = VT.old_to_new(pts, "PHerc0814")
        kept = VT._PART
        try:
            VT._PART = 7
            np.testing.assert_array_equal(VT.old_to_new(pts, "PHerc0814"), whole)
        finally:
            VT._PART = kept
        self.assertTrue(np.isnan(whole[123]).all())
        self.assertTrue(np.isfinite(np.delete(whole, 123, 0)).all())

    def test_a_record_of_another_model_is_refused(self):
        rec = json.loads(json.dumps(VT.info("PHerc0814")))
        rec["fine"]["version"] = 1
        with mock.patch.object(VT, "info", return_value=rec), mock.patch.dict(VT._PREPARED, clear=True):
            with self.assertRaisesRegex(ValueError, "version"):
                VT.old_to_new([[3000.0, 2000.0, 2000.0]], "PHerc0814")

    def test_normals_unit_length_and_roundtrip(self):
        rng = np.random.default_rng(11)
        raw = rng.normal(size=(100, 3))
        unit = raw / np.linalg.norm(raw, axis=1, keepdims=True)
        for sc in sorted(EXPECTED_SCROLLS):
            n_new = VT.transform_normals(unit, sc, back=False)
            self.assertTrue(R.unit_normals(n_new), sc)
            n_back = VT.transform_normals(n_new, sc, back=True)
            self.assertLess(float(np.linalg.norm(n_back - unit, axis=1).max()), 1e-6, sc)

    def test_golden_reference_points_and_normals_without_upstream(self):
        """Hard-coded reference outputs computed with upstream AndreasHad04/vctomo-align (commit ab5b5635)
        at asymmetric off-centre points across all 8 scrolls, catching view, step, grid, x/y swap, missing-slice,
        and normal-direction regressions even in CI without a vctomo-align checkout."""
        n_diag = np.array([[1.0, 1.0, 1.0]], dtype=np.float64) / np.sqrt(3.0)
        golden = {
            "PHerc0009B": (
                [[2345.25, 2817.5, 5768.75], [5123.75, 5338.25, 3187.5]],
                [[2322.695252, 2817.960237, 5768.369478], [5110.405081, 5337.787774, 3187.728434]],
                [0.57598956, 0.57806058, 0.57799827],
            ),
            "PHerc0139": (
                [[2345.25, 2209.5, 5160.75], [5123.75, 4730.25, 2579.5]],
                [[2349.662094, 2211.821293, 5160.825642], [5135.119181, 4732.331437, 2580.608495]],
                [0.57635482, 0.57786175, 0.57783295],
            ),
            "PHerc0211": (
                [[2345.25, 2873.0, 5824.25], [5123.75, 5393.75, 3243.0]],
                [[2349.751765, 2873.522042, 5824.903436], [5136.745630, 5394.258008, 3243.541170]],
                [0.57626854, 0.57790507, 0.57787568],
            ),
            "PHerc0343": (
                [[2345.25, 3196.5, 6147.75], [5123.75, 5717.25, 3566.5]],
                [[2296.148704, 3196.931279, 6147.326453], [5083.952742, 5716.774180, 3566.651466]],
                [0.57601124, 0.57799573, 0.57804151],
            ),
            "PHerc0343P": (
                [[2345.25, 1427.5, 4378.75], [3210.75, 3948.25, 1797.5]],
                [[2338.530221, 1428.209002, 4377.673969], [3207.515667, 3950.255113, 1797.279572]],
                [0.57609668, 0.57797479, 0.57797730],
            ),
            "PHerc0358": (
                [[2345.25, 2790.5, 5741.75], [5123.75, 5311.25, 3160.5]],
                [[2315.214207, 2790.710862, 5741.470891], [5100.752668, 5311.411563, 3160.518630]],
                [0.57628442, 0.57784727, 0.57791764],
            ),
            "PHerc0814": (
                [[2345.25, 1791.0, 4742.25], [5123.75, 4311.75, 2161.0]],
                [[2300.791775, 1792.730323, 4744.349039], [5086.542969, 4314.696201, 2161.995884]],
                [0.57653502, 0.57773597, 0.57777895],
            ),
            "PHerc1447": (
                [[2345.25, 3070.5, 6021.75], [5123.75, 5591.25, 3440.5]],
                [[2273.918853, 3070.723145, 6021.695946], [5062.014753, 5591.040713, 3440.443834]],
                [0.57604929, 0.57798329, 0.57801603],
            ),
        }
        self.assertEqual(set(golden), EXPECTED_SCROLLS)
        for sc, (src_pts, exp_pts, exp_nrm) in golden.items():
            got_pts = VT.old_to_new(src_pts, sc)
            self.assertLess(float(np.linalg.norm(got_pts - np.array(exp_pts), axis=1).max()), 1e-5, sc)
            got_nrm = VT.transform_normals(n_diag, sc, back=False)[0]
            self.assertLess(float(np.linalg.norm(got_nrm - np.array(exp_nrm))), 1e-6, sc)
            back_nrm = VT.transform_normals(np.array([exp_nrm]), sc, back=True)[0]
            self.assertLess(float(np.linalg.norm(back_nrm - n_diag[0])), 1e-6, sc)

    def test_matches_upstream_align_py_forward_if_env_set(self):
        """When VCTOMO_ALIGN_DIR points to a checkout of AndreasHad04/vctomo-align, verify bit-accurate forward match."""
        env = os.environ.get("VCTOMO_ALIGN_DIR")
        if not env:
            self.skipTest("set VCTOMO_ALIGN_DIR to cross-check against upstream align.py")
        upstream = Path(env)
        sys.path.insert(0, str(upstream))
        try:
            import align
            for sc in sorted(EXPECTED_SCROLLS):
                tpath = next((upstream / "transforms" / sc).glob("*/transform.json"))
                tf = align.Transform(tpath)
                info = VT.info(sc)
                cx, cy = info["fine"]["centre"][:2]
                pts_zyx = np.array([[2000.5, cy - 300.0, cx + 400.0], [4993.5, cy + 200.0, cx - 500.0]])
                ours = VT.old_to_new(pts_zyx, sc)
                theirs = tf(pts_zyx[:, ::-1], back=False)[:, ::-1]
                self.assertLess(float(np.linalg.norm(ours - theirs, axis=1).max()), 1e-10, sc)
        finally:
            sys.path.remove(str(upstream))


class TestVctomoTableAndGuards(unittest.TestCase):
    def test_table_roundtrip_preserves_rows_and_updates_volume(self):
        cat = C.load()
        rows = [
            {
                "scroll": "PHerc0814", "volume": "20250804134230", "scribble_id": "a", "label": "ink",
                "grown": False, "parent_id": "", "canvas": "c1", "category": "fine_scan_transfer",
                "zone": "stos_pherc0814",
                "points_zyx": [[5000.0, 2800.0, 2900.0], [5002.0, 2801.0, 2903.0]],
                "normals_zyx": [[0.0, 0.0, 1.0], [0.0, 1.0, 0.0]],
            },
            {
                "scroll": "PHerc0009B", "volume": "20250521125136", "scribble_id": "b", "label": "no_ink",
                "grown": False, "parent_id": "", "canvas": "c2", "category": "fine_scan_transfer",
                "zone": "stos_pherc0009b",
                "points_zyx": [[3000.0, 3900.0, 4000.0]],
                "normals_zyx": [],
            },
        ]
        orig = R.from_rows(cat, rows)
        moved = VT.to_vctomo(orig, cat=cat)
        self.assertEqual(moved.num_rows, orig.num_rows)
        self.assertEqual(moved.column("volume").to_pylist(), ["20261223201937", "20261223152530"])
        self.assertEqual(moved.column("source_volume").to_pylist(), ["20250804134230", "20250521125136"])
        self.assertTrue(R.unit_normals(moved.column("normals_zyx").to_pylist()[0]))
        self.assertEqual(moved.column("normals_zyx").to_pylist()[1], [])

        back = VT.from_vctomo(moved, cat=cat)
        self.assertEqual(back.num_rows, orig.num_rows)
        self.assertEqual(back.column("volume").to_pylist(), ["20250804134230", "20250521125136"])
        self.assertNotIn("source_volume", back.column_names)
        for p0, p1 in zip(orig.column("points_zyx").to_pylist(), back.column("points_zyx").to_pylist()):
            self.assertLess(float(np.linalg.norm(np.array(p0) - np.array(p1), axis=1).max()), 1e-3)

    def test_refuses_wrong_scroll_and_wrong_source_volume(self):
        cat = C.load()
        # Unsupported scroll (PHerc0846A)
        t_bad_scroll = R.from_rows(cat, [{
            "scroll": "PHerc0846A", "volume": "20250728152254", "scribble_id": "x", "label": "ink",
            "grown": False, "parent_id": "", "canvas": "c", "category": "hand_strokes",
            "zone": "pherc0846a_chen_prize_sheet", "points_zyx": [[3000.0, 2000.0, 2000.0]], "normals_zyx": [],
        }])
        with self.assertRaises(ValueError) as ctx:
            VT.to_vctomo(t_bad_scroll, cat=cat)
        self.assertIn("PHerc0846A", str(ctx.exception))

        # Right scroll (PHerc0814), WRONG starting volume ID
        t_wrong_vol = R.from_rows(cat, [{
            "scroll": "PHerc0814", "volume": "19990101000000", "scribble_id": "x", "label": "ink",
            "grown": False, "parent_id": "", "canvas": "c", "category": "fine_scan_transfer",
            "zone": "stos_pherc0814", "points_zyx": [[3000.0, 2000.0, 2000.0]], "normals_zyx": [],
        }])
        with self.assertRaises(ValueError) as ctx:
            VT.to_vctomo(t_wrong_vol, cat=cat)
        self.assertIn("19990101000000", str(ctx.exception))
        self.assertIn("20250804134230", str(ctx.exception))

        # Cannot convert twice, and cannot convert after rescale
        t_ok = R.from_rows(cat, [{
            "scroll": "PHerc0814", "volume": "20250804134230", "scribble_id": "x", "label": "ink",
            "grown": False, "parent_id": "", "canvas": "c", "category": "fine_scan_transfer",
            "zone": "stos_pherc0814", "points_zyx": [[3000.0, 2000.0, 2000.0]], "normals_zyx": [],
        }])
        moved = VT.to_vctomo(t_ok, cat=cat)
        with self.assertRaises(ValueError):
            VT.to_vctomo(moved, cat=cat)
        with self.assertRaises(ValueError):
            VT.to_vctomo(Q.rescale(t_ok, level=2), cat=cat)

    def test_rows_moved_with_other_transforms_are_not_taken_back(self):
        """Rows moved by an earlier version sit elsewhere: going back with these transforms would misplace them."""
        cat = C.load()
        moved = VT.to_vctomo(R.from_rows(cat, [{
            "scroll": "PHerc0814", "volume": "20250804134230", "scribble_id": "x", "label": "ink",
            "grown": False, "parent_id": "", "canvas": "c", "category": "fine_scan_transfer",
            "zone": "stos_pherc0814", "points_zyx": [[3000.0, 2000.0, 2000.0]], "normals_zyx": [],
        }]), cat=cat)
        self.assertEqual(moved.schema.metadata[VT.VCTOMO_COMMIT_KEY], VT.source()["commit"].encode())
        old = moved.replace_schema_metadata({**moved.schema.metadata,
                                             VT.VCTOMO_COMMIT_KEY: b"e771829b7355ae2d95c23f268a18f14f9f710162"})
        with self.assertRaisesRegex(ValueError, "e771829b"):
            VT.from_vctomo(old, cat=cat)
        self.assertEqual(VT.from_vctomo(moved, cat=cat).num_rows, 1)
        with tempfile.TemporaryDirectory() as td:                       # written and read again: still told apart
            for name, t in (("new", moved), ("old", old)):
                pq.write_table(t, Path(td) / f"{name}.parquet")
            self.assertEqual(VT.from_vctomo(pq.read_table(Path(td) / "new.parquet"), cat=cat).num_rows, 1)
            with self.assertRaisesRegex(ValueError, "e771829b"):
                VT.from_vctomo(pq.read_table(Path(td) / "old.parquet"), cat=cat)
        # rows that do not say what moved them (drawn on the new scan, say) are taken
        bare = moved.replace_schema_metadata({k: v for k, v in moved.schema.metadata.items() if k != VT.VCTOMO_COMMIT_KEY})
        self.assertEqual(VT.from_vctomo(bare, cat=cat).num_rows, 1)

    def test_grand_prize_dual_guard_both_directions(self):
        """A GP row is prize_3d=True on vctomo ONLY if it passes BOTH the official old guard AND the new guard."""
        cat = C.load()
        # PHerc0358: old_guard = 9317, new_guard = 9496 (z shifts down ~12 vx).
        # Row A: z_old=9100 -> passes BOTH (prize_3d=True)
        # Row B: z_old=9350 -> FAILS old guard (>= 9317), passes new guard (~9338 < 9496) -> MUST stay False!
        t358 = R.from_rows(cat, [
            {
                "scroll": "PHerc0358", "volume": "20250821151737", "scribble_id": "safe", "label": "ink",
                "grown": False, "parent_id": "", "canvas": "c", "category": "read_letters",
                "zone": "pherc0358_siteB_X5c", "points_zyx": [[9100.0, 3800.0, 3800.0]], "normals_zyx": [],
            },
            {
                "scroll": "PHerc0358", "volume": "20250821151737", "scribble_id": "old_blocked", "label": "ink",
                "grown": False, "parent_id": "", "canvas": "c", "category": "read_letters",
                "zone": "pherc0358_siteB_X5c", "points_zyx": [[9350.0, 3800.0, 3800.0]], "normals_zyx": [],
            },
        ])
        self.assertEqual(t358.column("prize_3d").to_pylist(), [True, False])
        m358 = VT.to_vctomo(t358, cat=cat)
        self.assertEqual(m358.column("prize_3d").to_pylist(), [True, False])
        self.assertIn("9317", m358.column("prize_3d_reason").to_pylist()[1])

        # Reverse direction: construct a synthetic case where a row passes old_guard yet crosses new_guard!
        # Use a custom cat copy with new_z_size lowered or test via PHerc0211 with custom margin/z_old:
        # On PHerc1447, old_guard = 15686, new_guard = 15686, shift_z ~ -35 vx (always lower).
        # Test synthetic old_z_size > new_z_size via cat copy on PHerc0211 so old_guard > new_guard:
        cat_tight = json.loads(json.dumps(cat))
        cat_tight["volumes"]["PHerc0211"]["z_size"] = 22000  # synthetic old_guard = 14154 > new_guard = 12809
        t211 = R.from_rows(cat_tight, [{
            "scroll": "PHerc0211", "volume": "20250821151803", "scribble_id": "new_blocked", "label": "ink",
            "grown": False, "parent_id": "", "canvas": "c", "category": "raw_winner_map",
            "zone": "pherc0211_aranke", "points_zyx": [[13000.0, 4000.0, 4000.0]], "normals_zyx": [],
        }])
        self.assertEqual(t211.column("prize_3d").to_pylist(), [True])
        m211 = VT.to_vctomo(t211, cat=cat_tight)
        self.assertEqual(m211.column("prize_3d").to_pylist(), [False])
        self.assertIn("20261223201402", m211.column("prize_3d_reason").to_pylist()[0])
        self.assertIn("12809", m211.column("prize_3d_reason").to_pylist()[0])


class TestQueryLoadVctomo(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = _mini_root(Path(self._td.name), [
            ("PHerc0814", "stos_pherc0814", "stos_814", [
                {"points_zyx": [[5000.0, 2800.0, 2900.0]], "normals_zyx": [[0.0, 0.0, 1.0]]},
            ]),
            ("PHerc0358", "pherc0358_siteB_X5c", "x5c", [
                {"points_zyx": [[9100.0, 3800.0, 3800.0]], "normals_zyx": [[0.0, 1.0, 0.0]]},
                {"points_zyx": [[9350.0, 3800.0, 3800.0]], "normals_zyx": [[0.0, 1.0, 0.0]]},
            ]),
            ("PHerc0846A", "pherc0846a_chen_prize_sheet", "chen_846a", [
                {"points_zyx": [[4000.0, 3000.0, 3000.0]], "normals_zyx": [[1.0, 0.0, 0.0]]},
            ]),
            ("PHerc1667", "stos_2um_pherc1667", "stos_1667", [
                {"points_zyx": [[10000.0, 5000.0, 5000.0]], "normals_zyx": [[0.0, 0.0, 1.0]]},
            ]),
        ])

    def tearDown(self):
        self._td.cleanup()

    def test_load_single_scroll_vctomo(self):
        orig = Q.load(self.root, scroll="PHerc0814")
        moved = Q.load(self.root, scroll="PHerc0814", volume="vctomo")
        self.assertEqual(moved.num_rows, orig.num_rows)
        self.assertEqual(moved.column("volume").to_pylist(), ["20261223201937"])
        self.assertEqual(moved.column("source_volume").to_pylist(), ["20250804134230"])
        self.assertNotEqual(moved.column("points_zyx").to_pylist(), orig.column("points_zyx").to_pylist())
        # Default volume="original" untouched
        self.assertEqual(orig.column("volume").to_pylist(), ["20250804134230"])

    def test_load_without_scroll_warns_about_excluded_scrolls(self):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            t = Q.load(self.root, volume="vctomo")
        self.assertEqual(len(w), 1)
        msg = str(w[0].message)
        self.assertIn("PHerc0846A", msg)
        self.assertIn("vctomo-pag1000", msg)
        self.assertEqual(set(t.column("scroll").to_pylist()), {"PHerc0814", "PHerc0358"})
        self.assertEqual(t.num_rows, 3)

    def test_load_explicit_unsupported_scroll_zone_or_series_raises(self):
        with self.assertRaises(ValueError) as ctx:
            Q.load(self.root, scroll="PHerc0846A", volume="vctomo")
        self.assertIn("PHerc0846A", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            Q.load(self.root, zones=["stos_pherc0814", "pherc0846a_chen_prize_sheet"], volume="vctomo")
        self.assertIn("pherc0846a_chen_prize_sheet", str(ctx.exception))

        with self.assertRaises(ValueError):
            Q.load(self.root, series="fine_2.4um", volume="vctomo")

        with self.assertRaises(ValueError):
            Q.load(self.root, scroll="PHerc0814", volume="bogus")

    def test_load_prize_3d_filter_uses_dual_guard(self):
        t_all = Q.load(self.root, scroll="PHerc0358", volume="vctomo")
        self.assertEqual(t_all.num_rows, 2)
        t_prize = Q.load(self.root, scroll="PHerc0358", volume="vctomo", prize_3d=True)
        self.assertEqual(t_prize.num_rows, 1)
        self.assertEqual(t_prize.column("scribble_id").to_pylist(), ["s0"])

    def test_load_series_all_and_864um_warnings(self):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            t = Q.load(self.root, series="all", volume="vctomo")
        self.assertEqual(len(w), 1)
        msg = str(w[0].message)
        self.assertIn("PHerc0846A", msg)
        self.assertIn("PHerc1667", msg)
        self.assertEqual(set(t.column("scroll").to_pylist()), {"PHerc0814", "PHerc0358"})

    def test_empty_table_and_nan_points_and_pipeline(self):
        cat = C.load()
        # Empty result preserves schema & metadata cleanly
        empty = Q.load(self.root, scroll="PHerc0814", categories=["hand_strokes"], volume="vctomo")
        self.assertEqual(empty.num_rows, 0)
        self.assertIn("source_volume", empty.column_names)
        self.assertEqual(empty.schema.metadata.get(VT.VOLUME_FRAME_KEY), b"vctomo")
        back_empty = VT.from_vctomo(empty, cat=cat)
        self.assertNotIn("source_volume", back_empty.column_names)

        # NaN inner point is preserved as NaN and marked prize_3d=False on GP scrolls
        t_nan = R.from_rows(cat, [{
            "scroll": "PHerc0358", "volume": "20250821151737", "scribble_id": "nan", "label": "ink",
            "grown": False, "parent_id": "", "canvas": "c", "category": "read_letters",
            "zone": "pherc0358_siteB_X5c", "points_zyx": [[9100.0, 3800.0, 3800.0], [float("nan"), 0.0, 0.0]],
            "normals_zyx": [[0.0, 1.0, 0.0], [float("nan"), 0.0, 0.0]],
        }])
        m_nan = VT.to_vctomo(t_nan, cat=cat)
        self.assertEqual(m_nan.num_rows, 1)
        self.assertEqual(m_nan.column("prize_3d").to_pylist(), [False])
        pts_m = m_nan.column("points_zyx").to_pylist()[0]
        self.assertTrue(np.isfinite(pts_m[0]).all())
        self.assertTrue(np.isnan(pts_m[1]).all())

        # Pipeline compatibility: to_stos, rescale, one_per_place
        moved = Q.load(self.root, scroll="PHerc0814", volume="vctomo", one_per_place=True)
        rescaled = Q.rescale(moved, level=2)
        self.assertEqual(rescaled.num_rows, moved.num_rows)
        stos_path = Q.to_stos(moved, Path(self._td.name) / "out_stos.parquet")
        self.assertEqual(pq.read_table(stos_path).num_rows, moved.num_rows)

    def test_vectorised_prize_flags_match_records(self):
        cat = C.load()
        t = Q.load(self.root, scroll="PHerc0358")
        ok_ref, why_ref = R.prize_flags(cat, t)
        n_p, pts, p_null = VT._unpack_triples(t.column("points_zyx"))
        ok_vec, why_vec = VT._prize_flags_vec(
            cat, t.column("scroll").to_pylist(), t.column("zone").to_pylist(), n_p, pts, p_null
        )
        self.assertEqual(ok_vec.tolist(), ok_ref.tolist())
        self.assertEqual(why_vec, why_ref)

    def test_zone_reserved_model_not_cleared_stays_false(self):
        """A zone with reserved_model != 'no' (e.g. 'not recorded') must remain prize_3d=False on vctomo."""
        cat = C.load()
        t = R.from_rows(cat, [
            {
                "scroll": "PHerc0343", "volume": "20250521140437", "scribble_id": "n0", "label": "ink",
                "grown": False, "parent_id": "", "canvas": "c", "category": "hand_strokes",
                "zone": "pherc0343_nieuwlaar", "points_zyx": [[3000.0, 4000.0, 4000.0]], "normals_zyx": [[0.0, 0.0, 1.0]],
            },
            {
                "scroll": "PHerc0814", "volume": "20250804134230", "scribble_id": "c0", "label": "ink",
                "grown": False, "parent_id": "", "canvas": "c", "category": "hand_strokes",
                "zone": "chen_pherc0814_hand", "points_zyx": [[3000.0, 2800.0, 2800.0]], "normals_zyx": [[0.0, 0.0, 1.0]],
            },
        ])
        self.assertEqual(t.column("prize_3d").to_pylist(), [False, False])
        moved = VT.to_vctomo(t, cat=cat)
        self.assertEqual(moved.column("prize_3d").to_pylist(), [False, False])
        for reason in moved.column("prize_3d_reason").to_pylist():
            self.assertIn("not recorded", reason)
        back = VT.from_vctomo(moved, cat=cat)
        self.assertEqual(back.column("prize_3d").to_pylist(), [False, False])

    def test_chunked_transform_equals_single_chunk(self):
        cat = C.load()
        rows = [
            {
                "scroll": "PHerc0814", "volume": "20250804134230", "scribble_id": f"r{i}", "label": "ink",
                "grown": False, "parent_id": "", "canvas": "c", "category": "fine_scan_transfer",
                "zone": "stos_pherc0814",
                "points_zyx": [[3000.0 + i * 10.0, 2800.0 + i, 2900.0 - i]],
                "normals_zyx": [[0.0, 0.0, 1.0]],
            }
            for i in range(15)
        ]
        t = R.from_rows(cat, rows)
        ref = VT.to_vctomo(t, cat=cat)
        old_chunk = VT._CHUNK_ROWS
        try:
            VT._CHUNK_ROWS = 4
            chunked = VT.to_vctomo(t, cat=cat)
            back_chunked = VT.from_vctomo(chunked, cat=cat)
        finally:
            VT._CHUNK_ROWS = old_chunk
        self.assertEqual(chunked.column("points_zyx").to_pylist(), ref.column("points_zyx").to_pylist())
        self.assertEqual(chunked.column("normals_zyx").to_pylist(), ref.column("normals_zyx").to_pylist())
        self.assertEqual(chunked.column("volume").to_pylist(), ref.column("volume").to_pylist())
        self.assertEqual(chunked.column("prize_3d").to_pylist(), ref.column("prize_3d").to_pylist())
        self.assertEqual(chunked.schema.metadata, ref.schema.metadata)
        self.assertEqual(back_chunked.num_rows, t.num_rows)


class TestDocumented(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_the_accompanying_texts_name_the_option(self):
        for name in ("README.md", "AGENTS.md", "llms.txt", "hf/dataset_card.md"):
            self.assertIn('volume="vctomo"', (self.ROOT / name).read_text(), name)

    def test_the_source_of_the_transforms_is_credited_where_the_option_is_named(self):
        for name in ("README.md", "AGENTS.md", "llms.txt", "hf/dataset_card.md"):
            text = (self.ROOT / name).read_text()
            self.assertIn("AndreasHad04/vctomo-align", text, name)
        for name in ("README.md", "hf/dataset_card.md"):
            self.assertIn("Andreas Hadjinicolaou", " ".join((self.ROOT / name).read_text().split()), name)

    def test_the_readme_names_the_transforms_shipped(self):
        text = (self.ROOT / "README.md").read_text()
        self.assertIn(VT.source()["commit"], text)
        self.assertNotIn("e771829b7355ae2d95c23f268a18f14f9f710162", text)

    def test_the_eight_scrolls_named_in_the_texts_are_those_of_the_transforms(self):
        for name in ("AGENTS.md", "hf/dataset_card.md"):
            text = (self.ROOT / name).read_text()
            for sc in VT.scrolls():
                self.assertIn(sc.replace("PHerc", ""), text, f"{name}: {sc}")


if __name__ == "__main__":
    unittest.main()
