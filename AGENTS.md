# For coding agents

- Data root: a local copy of the Hugging Face dataset `Dreamskid/herculabels` (`snapshot_download(..., repo_type="dataset")`); take
  `versions.json` with the rows (without it every annotation reads as version 1), and `geometry/`, `written_side/` when
  you use them. Pass `ignore_patterns=["*team_2um_map_*", "versions/*"]`: the model maps are gigabytes, loaded only
  when asked, and `versions/` holds the earlier versions of the annotations (a load reads the latest; fetch
  `versions/<annotation>/*` only to pin an earlier one).
- Index: `catalogue.json` (zones, scans, categories, files with sha256, row counts, overlaps, written side, sheet
  geometry summary). Read it before loading rows.
- Sort: `herculabel.query.load(root, scroll=..., zones=..., categories=..., prize_3d=..., exclude_held_out=...,
  one_per_place=..., prefer=..., documented_only=...)`. Each row says why it is or is not allowed for the 3D Ink Prize
  (`prize_3d_reason`).
- Scan series: `query.load` reads the prize scans, 8.64 um and 9.36 um together (`series="prize_9um"`, the default); one of their
  two settings alone is `series="prize_8.64um"` (116 keV) or `series="prize_9.36um"` (113 keV). Labels on
  other scans sit on their own shelves: `series="fine_2.4um"` (`3d/2.40um/`: PHerc. Paris 4, PHerc. 1667) and
  `series="low_kev_7.91um"` (`3d/7.91um/`: PHerc. 0172, PHerc. 0842); `series="all"` takes everything. Never mix series in one
  training without rescaling: lengths are in level-0 voxels of each scan (`query.rescale(rows, 2)` gives the 2.40 um
  rows in level-2 voxels, 9.6 um). The catalogue's `volumes` gives `um`, `kev` and `ct_thresholds` per scan.
- 3D: `points_zyx` and `normals_zyx` in level-0 voxels of the scan named by `volume`; train with stos through
  `herculabel.query.to_stos(rows, path)`.
- 2D: `2d/<shelf>/<scroll>/<zone>/<canvas>/` holds `ink.png`, `vouched.png` (1-bit, as the source stores them) and
  `surface/` (tifxyz).
- Written face (where to put the ink in depth): `face_offset` per point in `geometry/<path>.geometry.parquet`, in
  voxels along `normals_zyx`, read once per stroke; `face_basis` 1 measured, 0 the trace (face_offset 0). Join it to
  loaded rows with `herculabel.query.with_geometry(root, rows)` (rows carry `source_file`, `source_row`); the face is `points_zyx + face_offset * normals_zyx`.
- Depth: `ink_depth_vx`, where the ink's grey differs most from the blank on the CT along `normals_zyx` (null where no
  plane stands out); a measure to look at, not where to put the ink: some files disagree with their written side (count in the README, Direction and depth).
- Written side: `written_side` per file in the catalogue (+1 along the normal, -1 against, null undecided); per point
  in `written_side/<path>.side.parquet` (`exit_vote`, `local_written_side`), one list per row.
- Sheet geometry per point: `geometry/<path>.geometry.parquet` (join on `row`, `point`): both faces, thickness,
  neighbouring sheets, gaps; summary in `catalogue.json` files[].sheet_geometry. The raw per-point `written_face` is
  the measure behind `face_offset`: prefer `face_offset`.
- Air or packed against the written face: `packing` per point (0 undecided, 1 air, 2 packed); per row in
  `geometry/<path>.packing.parquet` (class and share of each); per canvas in `2d/.../geometry/packing.png` (255 not
  measured) and `lattice.json` (mm² per class). Undecided is not a third physical state: it marks where the measure
  does not hold. `written_gap` and `written_contrast` let you draw another cut.
- Letters: `herculabel.query.letters(root, letter=..., include_alternatives=..., prize_3d=..., certainty=...,
  published_boxes_only=..., include_ai_placed=...)`, one row per sign read on a canvas (`letters/`), box `box_yx` in
  canvas pixels of `2d/` (for an AI-placed box: pixels of the team's map that `note` names, a zone with no `2d/`
  canvas); `box_origin` says whether the box is the author's, placed by the library, proposed by
  AI models and accepted by eye (`proposed_by_ai_accepted_by_eye`: PHerc. 1447 and PHerc. 0125, 0139, 0172, 0343, 0826, 0842 and 1203, no papyrologist), or placed by AI
  agents from a published edition (`placed_by_ai_from_edition`: PHerc. 1667, from nerln/pherc1667-letters, checked by
  no papyrologist, left out unless `include_ai_placed=True`; a letter that two segments show has one row on each, same
  `source_sign_id`; the box centre in the scan is in `note`, written x, y, z; their files sit in the model maps' zone,
  which `ignore_patterns=["*team_2um_map_*"]` leaves out: fetch them with
  `huggingface-cli download Dreamskid/herculabels --repo-type dataset --local-dir <root> --include "letters/*"`, a copy
  without them is refused when they are asked for; their `certainty` is the edition's word on the reading, not a check
  of the box). A box is where a letter is read, not a stroke label. `certainty` is the author's word on the reading; `ink_beyond_map_share` (empty where not measured) is
  the library's measure of where the drawing lies against the ink map its author drew on
  (`query.letters(root, max_ink_beyond_map=0.2)`).
- Versions: `versions.json` (per annotation: every version, what changed, when, by whom, at which commit, its files).
  `query.load(root, versions={"<annotation>": n})` pins one; rows carry `annotation`, `annotation_version`,
  `geometry_version`; record `query.versions_read(rows)` with any training. Old versions are under `versions/`.
- Author's cautions: a zone with `author_caution` in the catalogue (its author advises against using it; today the
  older labels of J. Chen, who names sheet switches and experimental models) is NOT loaded by `query.load` /
  `query.files` unless `include_cautioned=True` or the zone is named in `zones`. `query.cautions(root)` lists them. Do
  not train on such a zone without saying so.
- Fields to filter on, in `catalogue.json`: per zone `licence_spdx` (`MIT`, `CC-BY-NC-4.0`, `NOASSERTION`; the
  source's wording stays in `licence`, more in `licence_notes`) and `models` (each `name`, `used_as`: `map`, `guide`,
  `possible guide` or `grow`, and `weights` or `not recorded`), with `models_complete`; per file that has a 2D canvas
  `has_vouched_blank` and `vouched_blank_px` (false and 0: ink alone, no negative on that canvas). `models` restates
  `reserved_model_evidence` (an empty list with `models_complete` false: no model recorded); the 3D-prize answer is
  `reserved_model`, not the list: `no` (cleared; `reserved_model_basis` says `documented` or `inferred`), `yes` (a
  model behind the labels was trained on a reserved third) or `not recorded`. Only `no` allows a row.
- Surfaces are the sources' own: the library snaps nothing to a face (`surface_snapped` per zone says whether the
  source did: `yes` with `surface_snap_method`, `no`, or `not recorded`) and no surface's normal is turned (files
  without a surface carry normals measured on the CT and turned into the roll: `normals_source`). `written_side` is
  the sign that turns `normals_zyx` toward the written face; the surface-to-face distance is `face_offset`
  (`geometry/`).
- Normals beside a damaged mesh cell (a missing vertex, a fold of the mesh onto itself): in a person's file they are
  recomputed from the cell's sound corners, every row and point kept; a model-map row that held one, or a point
  where the map makes no prediction (score 0), is not in the file. The note of each version in `versions.json` gives
  the counts (README, « Where the mesh is damaged »).
- Model maps: zones `team_2um_map_<scroll>` (kind `team_model_map`, category `model_labels`) are a model's ink map
  turned into rows by a program; no person drew or approved them (a person's labels judge the rows of the segments
  that person also labelled: trust modes, below). Never loaded by default: `include_model_maps=True`, the zone
  named, or `categories=["model_labels"]`; one scroll at a time. The map's 0-255 value per point:
  `scores/<rows path>.scores.parquet`, joined by `herculabel.query.with_scores(root, rows)`. Ink is >= 128, blank is
  <= 50 and 0.15 mm from ink, 51-127 is unlabelled. Do not mix them with hand labels without saying so.
  In `catalogue.json` their files are under `model_map_files`, not `files` (`herculabel.catalogue.load` joins both).
  A zone's shelf gives its series (`3d/2.40um/`: `series="fine_2.4um"`; the prize shelves need none).
  `reserved_model` is `no` for every model map; `reserved_model_basis` is `documented` only for the scrolls the
  organisers were asked about, `inferred` for the others (`documented_only=True` leaves those out).
  Two files of a zone can lie on one sheet (the same ink twice): per file, `same_sheet` in the catalogue lists the
  other files it lies on and the share of its points that do. `one_per_place=True` (or `query.one_per_sheet(rows)`)
  keeps one label per place there: the first file by name whole, and of a later file the rows with half or less of
  their points on its sheet (pairs on one sheet for a fifth or more only).
- Roll depth: `query.with_roll_depth(root, rows)` appends `roll_depth` (float32): 0 at the roll's axis, 1 on its outer
  outline, the median over the row's points of distance to the axis over distance from the axis to the outline in the
  same direction, read on `atlas/<scroll>.meta.json`. It orders the sheets of a roll from the core outwards and counts
  no winding. Null without points, without an atlas description, or in another scan of the scroll. Call it before
  `rescale` and before `vctomo.to_vctomo` (which keeps the column).
- Trust modes: `query.with_mode(root, rows)` appends `mode` (`sure_human`: drawn, read or approved by a person, the
  viewer's « Sure · human » line; `sure_model`: a model-map row a person's labels of the same segment confirm;
  `not_sure`: a model's label nobody checked, a zone under its author's caution, or a contributed letter measured off
  the ink map; `junk`: a model-map row a
  person's labels contradict) and `mode_basis`.
  `query.load(root, modes=[...])` keeps these modes among what the other arguments loaded; a mode opens nothing by
  itself (`include_model_maps`, `include_cautioned` still apply). The model-map rows a person's labels judged are in
  `checks/hand_checks.parquet` (`query.checks(root)`). A score, or two models agreeing, is not a mode. To train on
  what a person stands behind: `modes=["sure_human", "sure_model"]`.
- Letter checks: a contribution that comes with its ink map is measured letter box by letter box, the share of the
  drawn ink where the map shows none, or of the length of its strokes where the pen is wider than the ink
  (`measured_on` = `stroke_middle`) (`checks/letter_checks.parquet`, `query.letter_checks(root)`,
  `ink_beyond_map_share`; a measure of where the drawing lies, not a verdict on the reading). Rows of a letter above
  20 % are `not_sure` and NOT loaded unless `max_ink_beyond_map` is raised or set to None; leave the default to train
  on sure labels. `query.letter_check_counts(root)` says how many letters that leaves out.
  Download `checks/*` with any zone's rows: a load of a measured zone raises on a copy of the data without the table.
- Reconstructed scans: the 3D rows of eight scrolls that have a `vctomo-pag1000` scan of 2026-12-23 (PHerc. 0009B,
  0139, 0211, 0343, 0343P, 0358, 0814, 1447; not yet 0125, 0257, 1203 and 1218, which have one too) load in that scan's voxels with
  `query.load(root, scroll=..., volume="vctomo")`: `volume` then names the new scan and `source_volume` the original
  one; the files are not changed, and `vctomo.from_vctomo(rows)` goes back. Points and normals are moved with the
  transforms of HARMOS, AndreasHad04/vctomo-align (files of 2026-12-25; MIT licence; the commit is in `herculabel/vctomo_transforms.json`).
  `prize_3d` holds only below the reserved top third of both the original and the new scan. A scroll, a zone or a
  series without such a scan raises; a call that names none loads the eight scrolls and warns with the names of the
  others. Sheet geometry and `ink_depth_vx` stay the measurements made on the original scan.
- Density: sources differ in points per voxel of stroke (`ink_point_spacing_vx` per file in the catalogue); weight per
  point only after accounting for it.
- One per place: `one_per_place=True` (needs scipy) compares points on the sheet: 2.5 voxels across, 14 along,
  between sources; inside a model-map zone, between the files the catalogue states on one sheet (28 um, 56 um).
- Never treat `halo` (unlabelled) as a negative.
- `prize_3d` is computed from the catalogue; recompute with `herculabel.records.with_prize_flags` after editing zones.
- 3D prize in 2D: `prize_3d.png` on each canvas of a Grand Prize scroll; take paint only where it is white.
- Contribute letters: a JSON list of boxes (`canvas`, `letter`, `box_yx`, `read_by`, `source_url`; see CONTRIBUTING.md)
  -> `python -m herculabel.contribute --letters boxes.json --out my-letters.parquet [--root DATA]`, or
  `herculabel.contribute.prepare_letters(catalogue, entries, root)`, which must return no problems.
- People without code use the issue forms (CONTRIBUTING.md, top); an agent turning such an issue into a pull request
  uses the commands below and names the issue.
- Contributions: a 2D canvas -> rows with `herculabel.canvas.convert_canvas(ink, vouched, surface_folder, catalogue,
  scroll, canvas, zone, category)`, pictures with `python -m herculabel.picture`; `herculabel.contribute.prepare(
  catalogue, rows)` and `herculabel.catalogue.catalogue_problems(catalogue)` must return no problems. Leave inferred
  letter strokes with no visible signal unlabelled (neither `ink` nor `vouched` blank; optional `assumed.png`). Include
  `canvas_shape` in `record.json` and, optionally, the grayscale ink map aligned to `ink.png` as `reading.png` for the
  viewer.
- Review: every pull request is looked at whole and, where its labels were drawn over an ink map, compared with that
  map letter by letter before it enters; part of it may enter as a selection of the author's files, and the pull
  request is closed with the revision that carries it (CONTRIBUTING.md, What happens to a pull request).
