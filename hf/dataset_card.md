---
license: cc-by-nc-4.0
pretty_name: HercuLabels
tags:
- vesuvius-challenge
- herculaneum
- ink-detection
- computed-tomography
- 3d
size_categories:
- 1M<n<10M
---

# HercuLabels

<!-- RELEASE -->**Version 2027.01.01.1** · latest change: [c547d25](https://github.com/dreamskid/herculabels/commit/c547d25) Version 2027.01.01.1: 1,071 forms of PHerc. 0172 accepted by eye, papyrus with no ink around letters already published, zone H87 of PHerc. 0358 redrawn<!-- /RELEASE -->

The published Herculaneum ink annotations, in 3D and 2D, placed on the 8.64 µm and 9.36 µm prize scans. Labels that exist
only on another scan (PHerc. Paris 4 and PHerc. 1667 at 2.40 µm, PHerc. 0172 and 0842 at 7.91 µm) sit on shelves of their own,
`3d/2.40um/` and `3d/7.91um/`, read only when their series is named (`query.load(root, series="fine_2.4um")`).
The prize scans come at two settings, 8.64 µm at 116 keV (`3d/8.64um/`) and 9.36 µm at 113 keV (`3d/9.36um/`): both are
read by default, and one alone with `series="prize_8.64um"` or `series="prize_9.36um"`.

- `3d/<shelf>/<scroll>/<zone>/<canvas>.parquet`: one row per polyline, in level-0 voxels of the native scan (the
  shelf is the scan's voxel size: `8.64um`, `9.36um`, `2.40um`, `7.91um`). The columns are those of the stos labels
  plus `volume`, `normals_zyx`, `canvas`, `category`, `zone`, `prize_3d`,
  `prize_3d_reason` and `ink_depth_vx`. A `manifest.json` per zone gives provenance and counts.
- `2d/<shelf>/<scroll>/<zone>/<canvas>/`: the canvas masks (`ink`, `vouched`, `untaught_wide`, taught points,
  `assumed` where relevant; on a Grand Prize scroll `prize_3d.png`, the pixels a 3D-prize selection may take), the
  tifxyz surface, and `record.json` with the measured pixel size and the 2D ↔ 3D check.
- `pictures/<zone>/<canvas>/`: the CT under every annotated zone (depth stack, ink and blank layers, scan cut, depth
  profile), read by the viewer.
- `atlas/`: low-resolution full-scroll CT volumes (`<scroll>.vol.gz`) and simplified 3D segment geometry
  (`<scroll>.meta.json`) for <!-- ATLAS -->all 22 scrolls<!-- /ATLAS -->, loaded on demand by the viewer's Explore tab; the
  descriptions also carry the roll's axis and outer outline, which `query.with_roll_depth(root, rows)` reads to place
  every row between the core (0) and the edge (1) of its roll.
- `geometry/3d/<shelf>/<scroll>/<zone>/<canvas>.geometry.parquet`: per point, keyed by `row` and `point`, the written
  face of the annotated sheet read once per stroke (`face_offset`, voxels along the normal; `face_basis` 1 measured,
  0 the trace itself where packed papyrus shows no edge), its back face and thickness, the neighbouring sheets along
  the normal (gap, packed or not, pitch), and what lies against the written face (`packing`: air, packed, or
  undecided where the measure does not hold); `<canvas>.packing.parquet` gives one class per row.
- `2d/.../<canvas>/geometry/`: the same on the canvas lattice (`face_offset.tif`, `face_basis.png`, `packing.png`,
  faces, gaps and contrast as rasters).
- `scores/3d/<shelf>/<scroll>/<zone>/<canvas>.scores.parquet`: for the model maps only (zones `team_2um_map_*`, a
  model's ink map turned into rows by a program, loaded only when asked: `query.load(root, include_model_maps=True)`),
  the map's own 0-255 value at every point (`source_file`, `source_row`, `score`).
- `checks/hand_checks.parquet`: the model-map rows that a person's labels of the same segment confirm or contradict
  (`annotation`, `annotation_version`, `source_row`, `verdict`, `by`). `query.with_mode(root, rows)` reads it and gives
  every row its trust mode: `sure_human`, `sure_model`, `not_sure` or `junk` (README, « Trust modes »).
  `checks/score_cuts.json`: per scroll, the share of the judged ink strokes' length that is confirmed at each cut of
  the map's score.
- `checks/letter_checks.parquet`: the contributed letters measured box by box against the ink map their author drew
  on (`ink_beyond_map_share`: the share of the letter's drawn ink where the map shows none, or of its strokes' length for
  labels drawn with a pen wider than the ink; a measure of where the drawing lies, not a verdict on the reading). The rows of a letter above 20 % are `not_sure` and are left out of a
  load unless asked for: `query.load(root, max_ink_beyond_map=None)` loads every letter.
  <!-- LETTER_CHECKS -->513 letter boxes of 4 zones are measured; 420 have at most 20 % of their drawn ink (or of their strokes' length, `measured_on`) off the map (PHerc. 0257 `pherc0257_demeij_hand` 91 of 105; PHerc. 0846B `pherc0846b_wsmv3_hand` 101 of 140; PHerc. 0814 `watsonbrown_inkr_pherc0814` 89 of 105; PHerc. 0841 `watsonbrown_inkr_pherc0841` 139 of 163). A plain load gives 16,723 of the 19,656 rows of their files (`pherc0257_demeij_hand` 437 of 522; `pherc0846b_wsmv3_hand` 1,810 of 1,980; `watsonbrown_inkr_pherc0814` 4,094 of 4,831; `watsonbrown_inkr_pherc0841` 10,382 of 12,323): all but the rows of the letters above that share, which `max_ink_beyond_map=None` loads.<!-- /LETTER_CHECKS -->
  Fetch `checks/*` with any zone's rows: a load of a measured zone refuses a copy of the data without the table.
- `written_side/3d/<shelf>/<scroll>/<zone>/<canvas>.side.parquet`: per point, the vote on which side of the surface
  the written face lies (`exit_vote`, `local_written_side`); the file's side is `written_side` in the catalogue.
- `letters/3d/<shelf>/<scroll>/<zone>/<canvas>.letters.parquet`: the letters read on a canvas, one row per sign.
- `versions.json` and `versions/<annotation>/v<n>/`: every version of every annotation, and the files of the earlier
  ones (left out of the documented downloads).
- Lengths are in level-0 voxels of each scan; on the 2.40 µm scans the CT is measured at pyramid level 2 (9.6 µm)
  and the lengths written back in level-0 voxels.
- `catalogue.json`: zones, scans, categories, files with sha256, row counts, overlaps between zones, 3D-prize evidence.
  Fields to filter on: per zone `licence_spdx`, `models` (the models recorded behind its labels, with
  `models_complete`) and `surface_snapped`, per file that has a 2D canvas `has_vouched_blank`, per model-map file
  `same_sheet` (README, « Facts for choosing training and evaluation data »). Per zone, `reserved_model` is `no`,
  `yes` or `not recorded`, with its evidence; only `no` allows a row for the 3D prize.

## Sheet geometry by scroll

On the ink points measured point by point. Face measured: the written face is read on the stroke (else the trace).
Against the ink: what lies against the written face. Behind the sheet: air or a neighbouring sheet behind it.

<!-- GEOMETRY -->
| Scroll | Ink points | Face measured | Air against the ink | Packed | Undecided | Air behind the sheet | Packed behind |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PHerc. 0009B | 98,834 | 31 % | 16 % | 32 % | 52 % | 39 % | 55 % |
| PHerc. 0009B, model maps | 128,562 | 22 % | 9 % | 33 % | 58 % | 39 % | 55 % |
| PHerc. 0125 | 27,114 | 17 % | 6 % | 59 % | 35 % | 23 % | 70 % |
| PHerc. 0139 | 351,723 | 95 % | 73 % | 3 % | 24 % | 44 % | 23 % |
| PHerc. 0139, model maps | 968,484 | 60 % | 41 % | 11 % | 48 % | 55 % | 26 % |
| PHerc. 0172 | 228,986 | 61 % | 32 % | 27 % | 41 % | 44 % | 41 % |
| PHerc. 0211 | 8,527 | 57 % | 33 % | 30 % | 36 % | 39 % | 54 % |
| PHerc. 0257 | 27,099 | 18 % | 8 % | 50 % | 42 % | 33 % | 61 % |
| PHerc. 0306B | 14,372 | 36 % | 22 % | 16 % | 63 % | 55 % | 35 % |
| PHerc. 0343 | 66,469 | 33 % | 20 % | 43 % | 37 % | 34 % | 55 % |
| PHerc. 0343P, model maps | 1,976 | 19 % | 6 % | 37 % | 57 % | 7 % | 8 % |
| PHerc. 0358 | 5,344 | 81 % | 62 % | 10 % | 28 % | 56 % | 37 % |
| PHerc. 0500P2 | 18,860 | 53 % | 19 % | 17 % | 63 % | 54 % | 11 % |
| PHerc. 0500P2, model maps | 45,865 | 37 % | 20 % | 12 % | 69 % | 54 % | 16 % |
| PHerc. 0814 | 177,704 | 47 % | 21 % | 28 % | 51 % | 53 % | 43 % |
| PHerc. 0814, model maps | 293,134 | 49 % | 23 % | 20 % | 57 % | 53 % | 39 % |
| PHerc. 0826 | 10,260 | 61 % | 35 % | 26 % | 39 % | 47 % | 45 % |
| PHerc. 0841 | 278,278 | 39 % | 17 % | 27 % | 55 % | 54 % | 40 % |
| PHerc. 0841, model maps | 32,500 | 37 % | 17 % | 20 % | 64 % | 58 % | 33 % |
| PHerc. 0842 | 78,747 | 17 % | 10 % | 38 % | 52 % | 37 % | 48 % |
| PHerc. 0846A | 65,993 | 4 % | 1 % | 78 % | 21 % | 8 % | 82 % |
| PHerc. 0846B | 47,253 | 13 % | 3 % | 66 % | 31 % | 19 % | 74 % |
| PHerc. 1203 | 4,980 | 41 % | 24 % | 39 % | 37 % | 37 % | 56 % |
| PHerc. 1218 | 2,324 | 7 % | 3 % | 69 % | 28 % | 7 % | 77 % |
| PHerc. 1447 | 12,997 | 29 % | 20 % | 26 % | 54 % | 54 % | 36 % |
| PHerc. 1545 | 5,793 | 31 % | 14 % | 40 % | 46 % | 40 % | 52 % |
| PHerc. 1667 | 2,470,396 | 100 % | 88 % | 1 % | 11 % | 37 % | 31 % |
| PHerc. 1667, model maps | 851,084 | 65 % | 42 % | 10 % | 48 % | 38 % | 26 % |
| PHerc. Paris 4 | 200,326 | 64 % | 37 % | 16 % | 48 % | 51 % | 36 % |
<!-- /GEOMETRY -->

## By scroll

<!-- SCROLLS -->
| Scroll | Scan | Sources | Canvases | Rows | Allowed for the 3D prize |
| :--- | :--- | :--- | ---: | ---: | ---: |
| PHerc. 0009B | 20250521125136, 8.64 µm | Jeff Chen, David Chen; Priyank Aranke (Studio training data); Vesuvius Challenge annotation team (label set 20260918); Vesuvius Challenge team (stos labels) | 56 | 26,142 | 20,657 |
| PHerc. 0009B, model maps | 20250521125136, 8.64 µm | Vesuvius Challenge team (ink detection) | 6 | 54,004 | 54,004 |
| PHerc. 0125 | 20250821151825, 9.36 µm | Yohann Tschudi | 113 | 18,712 | 18,712 |
| PHerc. 0139 | 20250728140407, 9.36 µm | Jeff Chen, David Chen; Vesuvius Challenge annotation team; Vesuvius Challenge annotation team (label set 20260918); Vesuvius Challenge team (stos labels); Yohann Tschudi | 74 | 19,821 | 19,821 |
| PHerc. 0139, model maps | 20250728140407, 9.36 µm | Vesuvius Challenge team (ink detection) | 33 | 622,714 | 622,714 |
| PHerc. 0172 | 20261206143101, 7.91 µm | Jeff Chen, David Chen; Yohann Tschudi | 536 | 64,495 | 59,466 |
| PHerc. 0211 | 20250821151803, 9.36 µm | Priyank Aranke | 1 | 298 | 298 |
| PHerc. 0257 | 20250821151750, 9.36 µm | David de Meij; Priyank Aranke | 9 | 603 | 0 |
| PHerc. 0306B | 20250521133212, 8.64 µm | David de Meij, Nicolas Brown, Nataliia Bazaka; Jeff Chen, David Chen; Liam Warner, Nicola Bodill | 8 | 12,663 | 66 |
| PHerc. 0343 | 20250521140437, 8.64 µm | Erwin Nieuwlaar (zone, letter boxes, surface); Jeff Chen, David Chen (strokes); Yohann Tschudi | 187 | 20,217 | 19,231 |
| PHerc. 0343P, model maps | 20250521134555, 8.64 µm | Vesuvius Challenge team (ink detection) | 1 | 1,611 | 1,611 |
| PHerc. 0358 | 20250821151737, 9.36 µm | Jules Deret, Thibault Wagret, Luc Pommeret; Yohann Tschudi | 3 | 604 | 178 |
| PHerc. 0500P2 | 20250820143440, 9.36 µm | Jeff Chen, David Chen; Vesuvius Challenge annotation team (label set 20260918); Vesuvius Challenge team (stos labels) | 5 | 5,164 | 1,438 |
| PHerc. 0500P2, model maps | 20250820143440, 9.36 µm | Vesuvius Challenge team (ink detection) | 7 | 30,276 | 30,276 |
| PHerc. 0814 | 20250804134230, 9.36 µm | Jeff Chen, David Chen; Otto Watson-Brown (inkr letter labels); Priyank Aranke (Studio training data); Vesuvius Challenge annotation team (label set 20260918); Vesuvius Challenge team (stos labels) | 113 | 46,409 | 45,532 |
| PHerc. 0814, model maps | 20250804134230, 9.36 µm | Vesuvius Challenge team (ink detection) | 6 | 116,816 | 116,816 |
| PHerc. 0826 | 20250821151701, 9.36 µm | Yohann Tschudi | 39 | 29,055 | 29,055 |
| PHerc. 0841 | 20250821151531, 9.37 µm | David de Meij, Tib - axio.nyx, Yohann, Stephane, Bálint Vuchetich, nataliia; Jeff Chen, David Chen; Otto Watson-Brown (inkr letter labels); Priyank Aranke (Studio training data); Vesuvius Challenge annotation team (label set 20260918) | 227 | 64,884 | 63,451 |
| PHerc. 0841, model maps | 20250821151531, 9.37 µm | Vesuvius Challenge team (ink detection) | 3 | 16,853 | 16,853 |
| PHerc. 0842 | 20261228235830, 7.91 µm | Yohann Tschudi | 438 | 33,759 | 33,759 |
| PHerc. 0846A | 20250728152254, 9.36 µm | Jeff Chen, David Chen; Jonathan8520 | 18 | 25,114 | 2,736 |
| PHerc. 0846B | 20250804142305, 9.36 µm | Brian Koenders; David de Meij; Jeff Chen, David Chen; VSkinox | 6 | 4,973 | 3,555 |
| PHerc. 1203 | 20250820131727, 9.36 µm | Yohann Tschudi | 35 | 3,218 | 3,218 |
| PHerc. 1218 | 20250521120456, 8.64 µm | Priyank Aranke | 1 | 395 | 395 |
| PHerc. 1447 | 20250521151220, 8.64 µm | Forrest; Youssef Nader | 6 | 3,066 | 3,066 |
| PHerc. 1545 | 20250821151648, 9.36 µm | The Garden Variety (Otto Watson-Brown, Liam Warner, Nicola Bodill); Yohann Tschudi | 3 | 726 | 128 |
| PHerc. 1667 | 20251217075048, 2.40 µm | Vesuvius Challenge annotation team (label set 20260918); Vesuvius Challenge team (stos labels) | 12 | 27,488 | 27,488 |
| PHerc. 1667, model maps | 20251217075048, 2.40 µm | Vesuvius Challenge team (ink detection) | 14 | 484,004 | 484,004 |
| PHerc. Paris 4 | 20260411134726, 2.40 µm | Vesuvius Challenge annotation team (label set 20260918); Vesuvius Challenge team (stos labels) | 9 | 35,402 | 35,402 |
<!-- /SCROLLS -->

The zones of each scroll, with their categories, licences and who holds them out: the README of the code repository.

Code, format, the rules behind `prize_3d`, and a usage example: https://github.com/dreamskid/herculabels

## Load

```python
from huggingface_hub import snapshot_download
root = snapshot_download("Dreamskid/herculabels", repo_type="dataset",
                         allow_patterns=["catalogue.json", "versions.json", "checks/*",
                                         "3d/9.36um/PHerc0814/**", "geometry/3d/9.36um/PHerc0814/**"],
                         ignore_patterns=["*team_2um_map_*",    # the model maps: large, fetched only when wanted
                                          "versions/*"])        # earlier versions of the annotations
from herculabel import query
rows = query.load(root, scroll="PHerc0814", prize_3d=True)
```

Each annotation has a version (`versions.json`; rows carry `annotation`, `annotation_version`, `geometry_version`);
old versions stay readable under `versions/`, and `query.load(root, versions={"<annotation>": n})` pins one. `query.with_geometry(root, rows)` joins the written face per point. Details in the repository's README.

The 3D rows of eight of the scrolls that were reconstructed again on 2026-12-23 (`vctomo-pag1000` scans of PHerc. 0009B,
0139, 0211, 0343, 0343P, 0358, 0814 and 1447) load in the new scan's voxels with
`query.load(root, scroll="PHerc0814", volume="vctomo")`; the files here stay on the original scans, and `prize_3d`
then holds only below the reserved top third of both scans. The move uses the transforms of
HARMOS (files of 2026-12-25), [AndreasHad04/vctomo-align](https://github.com/AndreasHad04/vctomo-align) by Andreas
Hadjinicolaou (MIT licence).
Details in the repository's README (« Use »).

The letters read on the canvases (<!-- LETTERS -->3055 placed or accepted by a person on 18 scrolls (2212 of them proposed by AI models and accepted by eye, PHerc. 0125, PHerc. 0139, PHerc. 0172, PHerc. 0343, PHerc. 0826, PHerc. 0842, PHerc. 1203, PHerc. 1447), plus 519 AI-placed on PHerc. 1667<!-- /LETTERS -->, one row per sign, box in canvas pixels) are under
`letters/`: `query.letters(root, letter="ε")`. Boxes that AI agents placed from a published edition (PHerc. 1667, from
[nerln/pherc1667-letters](https://github.com/nerln/pherc1667-letters); no papyrologist checked a box) are loaded only
with `include_ai_placed=True`. Their box is in pixels of the team's map that `note` names (their zone has no `2d/`
canvas), and their files are filed in the model maps' zone, which the pattern `*team_2um_map_*` above leaves out:
`huggingface-cli download Dreamskid/herculabels --repo-type dataset --local-dir <root> --include "letters/*"` fetches
them.

## Licence and credits

CC BY-NC 4.0. The data derive from the Vesuvius Challenge open data and from the sources named per zone in
`catalogue.json`, each under its own licence. Credit the authors of each zone you use.

<!-- INKMAPS -->Ink maps under `pictures/`: all 1879 viewer canvases carry an ink map (shown as a picture; a zone whose ink was taken from a map, or tightened onto one, says so in its note): 1650 published by the author of the label or of its surface (197 on the 8.64 µm scans and 462 on the 9.36 µm scans, 972 on the 7.91 µm scans of PHerc. 0172 and PHerc. 0842, plus 19 official 2.40 µm canonical maps of PHerc. 1667 and PHerc. Paris 4 from the Vesuvius Challenge open-data bucket), 2 Vesuvius Challenge team ink maps on PHerc. 0172 (`timesformer_scroll5_november19`, CC BY-NC 4.0, published on the same segments), and 227 preview readings named as such above the picture: 36 Vesuvius Studio readings (`studio_softloss`, Priyank Aranke, [vesuvius-studio-multiscroll-cpt](https://github.com/priyankaranke/vesuvius-studio-multiscroll-cpt); weights and probability maps CC BY-NC 4.0) and 191 Reader V4 readings ([domenicor046/reader-v4](https://huggingface.co/domenicor046/reader-v4), MIT; 7 hand-labelled canvases plus all 184 `studio_*` patches).<!-- /INKMAPS --> Credit these readers with the pictures.
