"""Tests for loading and converting 3D annotations onto the 2026-12-23 vctomo-pag1000 scans."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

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
            self.assertAlmostEqual(z_after - z_before, 2.0 * info["fine"]["old_to_new"][2][2], delta=0.05)

    def test_spiral_wrap_continuity_and_roundtrip(self):
        """On 8.64 um spiral scrolls, round-trip stays accurate right across the spiral phase wrap."""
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
        """Hard-coded reference outputs computed with upstream AndreasHad04/vctomo-align (commit e771829b)
        at asymmetric off-centre points across all 8 scrolls, catching spiral, cubic, x/y swap, missing-slice,
        and normal-direction regressions even in CI without a vctomo-align checkout."""
        n_diag = np.array([[1.0, 1.0, 1.0]], dtype=np.float64) / np.sqrt(3.0)
        golden = {
            "PHerc0009B": (
                [[2345.25, 2817.5, 5768.75], [5123.75, 5338.25, 3187.5]],
                [[2321.139064, 2817.309379, 5767.903082], [5111.514037, 5338.152123, 3187.971211]],
                [0.57586810, 0.57818383, 0.57799601],
            ),
            "PHerc0139": (
                [[2345.25, 2209.5, 5160.75], [5123.75, 4730.25, 2579.5]],
                [[2349.554004, 2211.577260, 5160.959047], [5135.463551, 4732.327351, 2580.240858]],
                [0.57636361, 0.57789855, 0.57778738],
            ),
            "PHerc0211": (
                [[2345.25, 2873.0, 5824.25], [5123.75, 5393.75, 3243.0]],
                [[2349.874374, 2873.595396, 5824.136785], [5136.826538, 5394.004007, 3243.505041]],
                [0.57631526, 0.57785406, 0.57788010],
            ),
            "PHerc0343": (
                [[2345.25, 3196.5, 6147.75], [5123.75, 5717.25, 3566.5]],
                [[2296.087624, 3196.853334, 6147.204080], [5084.292571, 5716.976959, 3566.642403]],
                [0.57594588, 0.57810710, 0.57799527],
            ),
            "PHerc0343P": (
                [[2345.25, 1427.5, 4378.75], [3210.75, 3948.25, 1797.5]],
                [[2337.991972, 1427.397301, 4378.809079], [3206.991083, 3948.316312, 1797.395680]],
                [0.57602176, 0.57813054, 0.57789620],
            ),
            "PHerc0358": (
                [[2345.25, 2790.5, 5741.75], [5123.75, 5311.25, 3160.5]],
                [[2315.537929, 2790.451976, 5741.447985], [5100.697591, 5311.341527, 3160.530820]],
                [0.57635392, 0.57783151, 0.57786409],
            ),
            "PHerc0814": (
                [[2345.25, 1791.0, 4742.25], [5123.75, 4311.75, 2161.0]],
                [[2300.757016, 1792.621718, 4744.377187], [5086.534745, 4314.447439, 2162.085121]],
                [0.57653325, 0.57772609, 0.57779060],
            ),
            "PHerc1447": (
                [[2345.25, 3070.5, 6021.75], [5123.75, 5591.25, 3440.5]],
                [[2273.882027, 3070.501377, 6021.660342], [5062.349164, 5591.269850, 3440.510564]],
                [0.57604302, 0.57798098, 0.57802459],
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
            self.assertIn("Andreas Hadjinicolaou", (self.ROOT / name).read_text(), name)

    def test_the_readme_gives_the_spiral_s_effect_on_normals_as_measured_on_every_point(self):
        text = (self.ROOT / "README.md").read_text()
        self.assertIn("up to 2.6 deg near the scroll axis on PHerc. 0343P", text)
        self.assertNotIn("finite-difference", text)

    def test_the_eight_scrolls_named_in_the_texts_are_those_of_the_transforms(self):
        for name in ("AGENTS.md", "hf/dataset_card.md"):
            text = (self.ROOT / name).read_text()
            for sc in VT.scrolls():
                self.assertIn(sc.replace("PHerc", ""), text, f"{name}: {sc}")


if __name__ == "__main__":
    unittest.main()
