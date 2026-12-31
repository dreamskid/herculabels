# Contributing

## The easiest way (no code, 30 seconds)

Fill in one short form; the library does the rest (conversion, placement in 3D on the CT, a control picture, the
credit in the viewer):

- [Add read Greek letters](https://github.com/dreamskid/herculabels/issues/new?template=add-letters.yml)
- [Add ink labels](https://github.com/dreamskid/herculabels/issues/new?template=add-labels.yml)
- [Report a mistake](https://github.com/dreamskid/herculabels/issues/new?template=report-mistake.yml)

## Or open a pull request (code or AI agent)

Each accepted contribution is a new revision of the dataset; nothing is frozen, and earlier revisions stay readable
by their commit.

### Read Greek letters

A JSON list, one object per sign, on a canvas of the library (its name as the viewer shows it). `box_yx` is
`[y0, x0, y1, x1]` in pixels of the canvas's `ink.png` (end exclusive); an underdot on the letter marks doubt.

```json
[{"canvas": "demeij-w040-letters-sure", "letter": "α", "box_yx": [1200, 3400, 1290, 3480],
  "read_by": "Your name", "source_url": "https://...", "context": "καὶ", "licence": "CC BY-NC 4.0"}]
```

```bash
pip install -e ".[tools]"
python -m herculabel.contribute --letters boxes.json --out my-letters.parquet --root herculabels_data
```

Optional fields: `candidates` (other letters the sign allows), `certainty` (`sure` / `uncertain`), `line`,
`position_in_line`, `read_date`, `note`, and `zone` where a canvas name is in several zones. Scroll, zone, annotation and
the 3D-prize flag come from the catalogue; with `--root` (a local copy of the dataset) the box is checked against the
canvas's ink and its size and depth are filled in. Put `my-letters.parquet` in the pull request.

### Ink labels from a 2D canvas (the usual case)

Ink or blank, drawn by hand or placed by a program, on any 8.64 µm or 9.36 µm scan of the catalogue.

An ink mask and the blank you vouch for, drawn on the flattened image of a segment, with the segment's surface
(tifxyz: `x.tif`, `y.tif`, `z.tif`, `meta.json`, in level-0 voxels of the catalogued scan of the scroll). A canvas
with no vouched blank gives ink only (`has_vouched_blank` false in the catalogue): no "no ink" row is made from it.

```bash
pip install -e ".[tools]"
python -m herculabel.canvas ink.png vouched.png my_surface/ --scroll PHerc0139 --canvas my-canvas \
    --zone my_zone --category hand_strokes --catalogue herculabel/catalogue.json --out my-canvas.parquet
python -m herculabel.picture ink.png vouched.png my_surface/ --scroll PHerc0139 --canvas my-canvas \
    --zone my_zone --catalogue herculabel/catalogue.json --cache ct_cache --out pictures/my_zone/my-canvas
```

`herculabel.canvas` turns the canvas into rows with the converter that made every 2D canvas of the library: pen strokes
along the axis of each painted form, a point every 0.028 mm with its surface normal, and "no ink" lines across the
vouched blank at least 0.15 mm from ink. `herculabel.picture` draws the pages of the viewer (CT, depths, layers, cut,
overview); it reads the CT from the Vesuvius Challenge open data bucket.

**Drawing guidance (inferred / missing parts of a letter):** trace `ink` only where ink is actually evidenced (on the
ink maps or nearby CT planes). Where a stroke is inferred from the word but shows no signal, leave it unlabelled
(`ink = 0`, `vouched = 0`, or paint it in an optional `assumed.png`, which the library keeps out of both `ink` and
`no_ink`): tracing invisible strokes teaches a model to hallucinate, while marking them blank penalises a stronger
model that recovers faint ink. The `letters.parquet` box may still cover the full extent of the read letter.

**Optional author ink map for the viewer:** if you can share the grayscale ink probability map you traced over (aligned
to `ink.png`), include it as `reading.png` in your `2d/.../<canvas>/` folder (or your linked repo) so the viewer displays
your map directly; otherwise the library renders a Studio or Reader v4 preview for the viewer. With it the library
also measures each letter against the map you drew on (« What happens to a pull request », below).

### Ink labels as 3D rows

Write rows in the library format (see the README): `points_zyx` in level-0 voxels of the catalogued scan,
`normals_zyx` when the annotation lies on a surface, a `canvas`, a `category`, a `zone`.

### Then, for ink labels

1. If the source is new, add its zone to `herculabel/catalogue.json`: scroll, authors (`winners`), categories, links,
   `held_out_by` if you keep it out of your own training, and the facts a training pipeline filters on:
   - `licence` in your own words and `licence_spdx`, the same as one identifier (`MIT`, `CC-BY-NC-4.0`, `CC-BY-4.0`;
     `NOASSERTION` if you state none);
   - `models`: one entry per model behind the labels, `{"name": ..., "used_as": ..., "weights": ...}`. `used_as` is
     `map` (the labels are its ink map), `guide` (you drew while looking at its map) or `grow` (it extended your
     scribbles); `weights` is the file, hash or commit, or `not recorded`. An empty list if no model was involved.
     `models_complete` is true when these are all the models and each label's model is known. Labels made with a model
     (`model_assisted_strokes`, `ai_proposed_strokes`, `raw_winner_map`, `model_labels`) must name it;
   - `reserved_model` with its evidence: `no` when no model you used is known to have been trained on a reserved
     third, `yes` when one was, else `not recorded`. Write `[inferred]` in the evidence where a step is reasoned
     rather than documented;
   - `surface_snapped`: `no` if the surface is as you traced it, `yes` if you moved it onto the written face before
     drawing (`surface_snap_method` then names the tool, with its link), else `not recorded`. The library moves no
     surface, so this spares the next user from snapping one twice.
2. Check: `python -m herculabel.contribute --check-catalogue`, then
   `python -m herculabel.contribute my-canvas.parquet --catalogue herculabel/catalogue.json --out contributed.parquet`
   (the library's checks and the 3D prize rule).
3. Open a pull request on the dataset (the parquet, the pictures, the surface) and on this repository (the catalogue
   entry). The repository's checks run on every pull request. Once the contribution has entered (next section), the
   written side and the sheet geometry of the new rows are measured on the scan.

### What happens to a pull request

The library measures every contribution when it enters; its author has nothing to redo.

1. **Looked at whole.** Every canvas is viewed with its flat scan, the ink map the labels were drawn over and the
   label, to see that the files lie where they say.
2. **Measured against the ink map.** Where the contribution comes with the ink map its labels were drawn over
   (`reading.png`, above), each letter box is measured: the share of the letter's drawn ink that lies where the map
   shows none, at the author's own cutoff when one is given per box, else at Otsu's threshold of the map inside the
   box. `herculabel.letter_checks.measure(ink, ink_map, box_yx, cutoff)` gives the same figure before a pull request
   (`cutoff` left out: Otsu's threshold; every drawn pixel of the box counts, a neighbouring letter's too where two
   boxes overlap). It says where the drawing lies, not whether the reading is right (Drawing guidance, above); a
   contribution without its ink map is not measured. Labels drawn with a pen wider than the ink of the map are measured
   along the middle of their strokes (`measure_stroke_middle`). A stroke is drawn as far as ink is seen: a letter
   completed where the map shows none goes above the threshold.
3. **Every whole letter enters, with its figure.** The author's files are not changed, and the author's own word on
   each letter (`certainty`) is kept. The figure is published beside them (`checks/letter_checks.parquet`): the rows
   of a letter with at most 20 % of its drawn ink off the map load as any person's labels; above it they are
   `not_sure` and load only when asked for (`max_ink_beyond_map`). What is not a whole letter (a partial letter, the
   ink of a map with no letter box on it) does not enter; where a contribution holds both, its whole letters enter as
   a selection of the author's files, pixels unchanged and under the author's name, and the zone's note in the
   catalogue says so. The author receives the list of figures and can contest any line or send a corrected canvas
   (next section).
4. **Published as a revision.** The files enter through the library's build, which also writes
   `herculabel/catalogue.json`: a catalogue entry in a pull request is read as the author's statement of the facts. The
   pull request is closed with the revision that carries the contribution, and its authors are named in the thanks of
   the viewer.

### Changing labels already in the library

Open a pull request with the new files and say which canvas they change. A corrected or redrawn canvas, under the same
file name or another one, becomes the next version of the same annotation: a load reads it, and the earlier version
stays under `versions/<annotation>/v<n>/`, readable by anyone who pinned it (README, Versions). A canvas of another
place is a new annotation. Nothing already published is deleted.
