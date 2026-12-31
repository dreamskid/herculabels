# HercuLabels

**Version 2027.01.01.1.** What changed, release by release: the [commit history](https://github.com/dreamskid/herculabels/commits/main); each annotation's own versions are in `versions.json` (see [Versions](#versions)).

The published Herculaneum ink annotations, in 3D and 2D, placed on the 8.64 µm and 9.36 µm prize scans; labels that exist only on a 2.40 µm or a 7.91 µm scan sit on shelves of their own. The sets not converted yet are listed below with their links.

The annotations come from the First Letters winners, the organisers' label sets, the Studio training data and
community releases. Each one is copied, not linked, and brought into the level-0 voxel frame of its native scan: on
the prize shelves, the scan the 3D Ink Detection Prize is judged on. All of them share one row format that the team's
3D trainer (`stos`) reads as it is. The team's own ink maps are there too, as rows a program placed: kept apart and
loaded only when asked ([Model maps](#model-maps-team_2um_map_-scores)). Each point records what kind of evidence it
is, which way its sheet faces, where the ink sits in depth, and whether it may be used for the 3D prize. The library
itself assigns no training or evaluation role. It states the facts that let each user choose.

- Data: [huggingface.co/datasets/Dreamskid/herculabels](https://huggingface.co/datasets/Dreamskid/herculabels)
- Viewer, one page per annotated canvas: [huggingface.co/spaces/Dreamskid/herculabels-viewer](https://huggingface.co/spaces/Dreamskid/herculabels-viewer)
  Signed in with a Hugging Face account, a reader marks a canvas or a letter as looking right or wrong and leaves a
  dated note. These reviews are public, kept as discussions of
  [Dreamskid/herculabels-reviews](https://huggingface.co/datasets/Dreamskid/herculabels-reviews) under the reader's
  account name; they are a reader's opinion on a picture and change no label.
- Catalogue (zones, files, checksums, provenance): [`herculabel/catalogue.json`](herculabel/catalogue.json)

## What is in it

<!-- ZONES -->
### PHerc. 0009B

Scan 20250521125136, 8.64 µm, 116 keV; 56 canvases, 26,142 rows, 20,657 allowed for the 3D prize. Model maps, loaded only when asked: 6 segments, 54,004 rows.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `chen_pherc0009b_hand` † | Jeff Chen, David Chen | hand_strokes | 4 | 5,485 | 0 | not recorded |  | MIT |
| `organisers_fine_pherc0009b_heldout` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_transfer | 2 | 1,094 | 1,094 | inferred | the segment excluded from reader-v2-labels | CC BY-NC 4.0 |
| `stos_pherc0009b` | Vesuvius Challenge team (stos labels) | fine_scan_transfer | 1 | 64 | 64 | documented | segment 20250919125754 excluded from reader-v2-labels | MIT |
| `studio_pherc0009b` | Priyank Aranke (Studio training data) | model_assisted_strokes | 49 | 19,499 | 19,499 | inferred |  | CC BY-NC 4.0 |
| `team_2um_map_pherc0009b` | Vesuvius Challenge team (ink detection) | model_labels | 6 | 54,004 | 54,004 | inferred |  | CC BY-NC 4.0 |

† The author advises against using this zone (see « Author's cautions »): it is not loaded unless asked.

### PHerc. 0125

Scan 20250821151825, 9.36 µm, 113 keV; 113 canvases, 18,712 rows, 18,712 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `tschudi_pherc0125_letters` | Yohann Tschudi | ai_proposed_strokes | 113 | 18,712 | 18,712 | inferred |  | CC BY-NC 4.0 |

### PHerc. 0139

Scan 20250728140407, 9.36 µm, 113 keV; 74 canvases, 19,821 rows, 19,821 allowed for the 3D prize. Model maps, loaded only when asked: 33 segments, 622,714 rows.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `chen_pherc0139_hand` † | Jeff Chen, David Chen | hand_strokes | 2 | 1,039 | 1,039 | inferred |  | MIT |
| `organisers_fine_pherc0139` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_transfer | 3 | 817 | 817 | inferred |  | CC BY-NC 4.0 |
| `organisers_fine_pherc0139_validation` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_transfer | 1 | 39 | 39 | inferred | organisers' validation part | CC BY-NC 4.0 |
| `organisers_pherc0139` | Vesuvius Challenge annotation team | hand_strokes | 5 | 2,042 | 2,042 | inferred |  | CC BY-NC 4.0 |
| `stos_pherc0139` | Vesuvius Challenge team (stos labels) | fine_scan_transfer | 1 | 1,936 | 1,936 | documented |  | MIT |
| `team_2um_map_pherc0139` | Vesuvius Challenge team (ink detection) | model_labels | 33 | 622,714 | 622,714 | documented |  | CC BY-NC 4.0 |
| `tschudi_pherc0139_letters` | Yohann Tschudi | ai_proposed_strokes | 62 | 13,948 | 13,948 | inferred |  | CC BY-NC 4.0 |

† The author advises against using this zone (see « Author's cautions »): it is not loaded unless asked.

### PHerc. 0172

Scan 20261206143101, 7.91 µm, 53 keV; 536 canvases, 64,495 rows, 59,466 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `chen_pherc0172_hand` † | Jeff Chen, David Chen | hand_strokes | 2 | 5,029 | 0 | not recorded |  | MIT |
| `tschudi_pherc0172_letters` | Yohann Tschudi | ai_proposed_strokes | 534 | 59,466 | 59,466 | inferred |  | CC BY-NC 4.0 |

† The author advises against using this zone (see « Author's cautions »): it is not loaded unless asked.

### PHerc. 0211

Scan 20250821151803, 9.36 µm, 113 keV; 1 canvas, 298 rows, 298 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `pherc0211_aranke` | Priyank Aranke | raw_winner_map | 1 | 298 | 298 | inferred |  | CC BY-NC 4.0 |

### PHerc. 0257

Scan 20250821151750, 9.36 µm, 113 keV; 9 canvases, 603 rows, 0 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `pherc0257_aranke` | Priyank Aranke | read_letters | 1 | 81 | 0 | inferred |  | CC BY-NC 4.0 |
| `pherc0257_demeij_hand` | David de Meij | hand_strokes | 8 | 522 | 0 | not recorded |  | CC BY-NC 4.0 |

### PHerc. 0306B

Scan 20250521133212, 8.64 µm, 116 keV; 8 canvases, 12,663 rows, 66 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `chen_pherc0306b_hand` † | Jeff Chen, David Chen | hand_strokes | 1 | 1,368 | 0 | not recorded |  | MIT |
| `pherc0306b_demeij_w040` | David de Meij, Nicolas Brown, Nataliia Bazaka | read_letters | 2 | 66 | 66 | documented |  | CC BY-NC 4.0 (labels, segments, predictions); MIT (code) |
| `pherc0306b_warner_bodill` | Liam Warner, Nicola Bodill | hand_strokes | 1 | 153 | 0 | not recorded |  | CC BY-NC 4.0 |
| `pherc0306b_warner_bodill_machine_labels` | Liam Warner, Nicola Bodill | model_labels | 4 | 11,076 | 0 | not recorded |  | CC BY-NC 4.0 |

† The author advises against using this zone (see « Author's cautions »): it is not loaded unless asked.

### PHerc. 0343

Scan 20250521140437, 8.64 µm, 116 keV; 187 canvases, 20,217 rows, 19,231 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `pherc0343_nieuwlaar` | Erwin Nieuwlaar (zone, letter boxes, surface); Jeff Chen, David Chen (strokes) | hand_strokes | 1 | 986 | 0 | not recorded |  | MIT |
| `tschudi_pherc0343_letters` | Yohann Tschudi | ai_proposed_strokes | 186 | 19,231 | 19,231 | inferred |  | CC BY-NC 4.0 |

### PHerc. 0343P

Scan 20250521134555, 8.64 µm, 116 keV; 0 canvases, 0 rows, 0 allowed for the 3D prize. Model maps, loaded only when asked: 1 segment, 1,611 rows.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `team_2um_map_pherc0343p` | Vesuvius Challenge team (ink detection) | model_labels | 1 | 1,611 | 1,611 | inferred |  | CC BY-NC 4.0 |

### PHerc. 0358

Scan 20250821151737, 9.36 µm, 113 keV; 3 canvases, 604 rows, 178 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `pherc0358_siteB_X5c` | Jules Deret, Thibault Wagret, Luc Pommeret | read_letters | 1 | 38 | 11 | documented |  | CC BY-NC 4.0 (data); MIT (code) |
| `tschudi_pherc0358_h87` | Yohann Tschudi | ai_proposed_strokes | 1 | 133 | 38 | inferred |  | CC BY-NC 4.0 |
| `tschudi_pherc0358_h91` | Yohann Tschudi | model_assisted_strokes | 1 | 433 | 129 | inferred |  | CC BY-NC 4.0 |

### PHerc. 0500P2

Scan 20250820143440, 9.36 µm, 113 keV; 5 canvases, 5,164 rows, 1,438 allowed for the 3D prize. Model maps, loaded only when asked: 7 segments, 30,276 rows.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `chen_pherc0500p2_hand` † | Jeff Chen, David Chen | hand_strokes | 3 | 3,726 | 0 | not recorded |  | MIT |
| `organisers_fine_pherc0500p2_validation` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_transfer | 1 | 1,413 | 1,413 | inferred | organisers' validation part | CC BY-NC 4.0 |
| `stos_pherc0500p2` | Vesuvius Challenge team (stos labels) | fine_scan_transfer | 1 | 25 | 25 | documented |  | MIT |
| `team_2um_map_pherc0500p2` | Vesuvius Challenge team (ink detection) | model_labels | 7 | 30,276 | 30,276 | inferred |  | CC BY-NC 4.0 |

† The author advises against using this zone (see « Author's cautions »): it is not loaded unless asked.

### PHerc. 0814

Scan 20250804134230, 9.36 µm, 113 keV; 113 canvases, 46,409 rows, 45,532 allowed for the 3D prize. Model maps, loaded only when asked: 6 segments, 116,816 rows.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `chen_pherc0814_hand` † | Jeff Chen, David Chen | hand_strokes | 1 | 877 | 0 | not recorded |  | MIT |
| `organisers_fine_pherc0814` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_transfer | 1 | 218 | 218 | inferred |  | CC BY-NC 4.0 |
| `organisers_fine_pherc0814_validation` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_transfer | 1 | 85 | 85 | inferred | organisers' validation part | CC BY-NC 4.0 |
| `stos_pherc0814` | Vesuvius Challenge team (stos labels) | fine_scan_transfer | 1 | 107 | 107 | documented |  | MIT |
| `studio_pherc0814` | Priyank Aranke (Studio training data) | model_assisted_strokes | 65 | 40,291 | 40,291 | inferred |  | CC BY-NC 4.0 |
| `team_2um_map_pherc0814` | Vesuvius Challenge team (ink detection) | model_labels | 6 | 116,816 | 116,816 | inferred |  | CC BY-NC 4.0 |
| `watsonbrown_inkr_pherc0814` | Otto Watson-Brown (inkr letter labels) | model_assisted_strokes | 44 | 4,831 | 4,831 | inferred |  | MIT |

† The author advises against using this zone (see « Author's cautions »): it is not loaded unless asked.

### PHerc. 0826

Scan 20250821151701, 9.36 µm, 113 keV; 39 canvases, 29,055 rows, 29,055 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `tschudi_pherc0826_letters` | Yohann Tschudi | ai_proposed_strokes | 39 | 29,055 | 29,055 | inferred |  | CC BY-NC 4.0 |

### PHerc. 0841

Scan 20250821151531, 9.37 µm, 113 keV; 227 canvases, 64,884 rows, 63,451 allowed for the 3D prize. Model maps, loaded only when asked: 3 segments, 16,853 rows.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `chen_pherc0841_hand` † | Jeff Chen, David Chen | hand_strokes | 2 | 1,433 | 0 | not recorded |  | MIT |
| `organisers_fine_pherc0841_validation` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_transfer | 3 | 1,498 | 1,498 | inferred | organisers' validation part | CC BY-NC 4.0 |
| `pherc0841_community_hand` | David de Meij, Tib - axio.nyx, Yohann, Stephane, Bálint Vuchetich, nataliia | hand_strokes | 95 | 1,071 | 1,071 | inferred |  | contributed to this library with the permission of its authors; no separate licence stated |
| `studio_pherc0841` | Priyank Aranke (Studio training data) | model_assisted_strokes | 70 | 48,559 | 48,559 | inferred |  | CC BY-NC 4.0 |
| `team_2um_map_pherc0841` | Vesuvius Challenge team (ink detection) | model_labels | 3 | 16,853 | 16,853 | inferred |  | CC BY-NC 4.0 |
| `watsonbrown_inkr_pherc0841` | Otto Watson-Brown (inkr letter labels) | model_assisted_strokes | 57 | 12,323 | 12,323 | inferred |  | MIT |

† The author advises against using this zone (see « Author's cautions »): it is not loaded unless asked.

### PHerc. 0842

Scan 20261228235830, 7.91 µm, 53 keV; 438 canvases, 33,759 rows, 33,759 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `tschudi_pherc0842_letters` | Yohann Tschudi | ai_proposed_strokes | 438 | 33,759 | 33,759 | inferred |  | CC BY-NC 4.0 |

### PHerc. 0846A

Scan 20250728152254, 9.36 µm, 113 keV; 18 canvases, 25,114 rows, 2,736 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `jonathan8520_pherc0846a_prize_sheet` | Jonathan8520 | model_labels | 1 | 936 | 0 | yes |  | CC BY-NC 4.0 (labels; tools MIT) |
| `jonathan8520_pherc0846a_prize_sheet_eval` | Jonathan8520 | model_labels | 1 | 284 | 0 | yes | Jonathan8520 | CC BY-NC 4.0 (labels; tools MIT) |
| `pherc0846a_chen` † | Jeff Chen, David Chen | hand_strokes | 15 | 21,158 | 0 | not recorded |  | MIT |
| `pherc0846a_chen_prize_sheet` | Jeff Chen, David Chen | hand_strokes | 1 | 2,736 | 2,736 | inferred | Jeff Chen, David Chen | MIT |

† The author advises against using this zone (see « Author's cautions »): it is not loaded unless asked.

### PHerc. 0846B

Scan 20250804142305, 9.36 µm, 113 keV; 6 canvases, 4,973 rows, 3,555 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `chen_pherc0846b_hand` | Jeff Chen, David Chen | hand_strokes | 2 | 746 | 746 | inferred |  | MIT |
| `pherc0846b_koenders` | Brian Koenders | raw_winner_map | 1 | 829 | 829 | documented |  | not stated; published under the First Letters open-source rule |
| `pherc0846b_vskinox` | VSkinox | hand_strokes | 1 | 1,418 | 0 | not recorded |  | CC BY-NC 4.0 |
| `pherc0846b_wsmv3_hand` | David de Meij | hand_strokes, ai_proposed_strokes | 2 | 1,980 | 1,980 | inferred |  | CC BY-NC 4.0 |

### PHerc. 1203

Scan 20250820131727, 9.36 µm, 113 keV; 35 canvases, 3,218 rows, 3,218 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `tschudi_pherc1203_letters` | Yohann Tschudi | ai_proposed_strokes | 35 | 3,218 | 3,218 | inferred |  | CC BY-NC 4.0 |

### PHerc. 1218

Scan 20250521120456, 8.64 µm, 116 keV; 1 canvas, 395 rows, 395 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `pherc1218_aranke` | Priyank Aranke | read_letters, ai_proposed_strokes | 1 | 395 | 395 | inferred |  | CC BY-NC 4.0 |

### PHerc. 1447

Scan 20250521151220, 8.64 µm, 116 keV; 6 canvases, 3,066 rows, 3,066 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `forrest_pherc1447_unwrap` | Forrest | read_letters, ai_proposed_strokes | 4 | 1,072 | 1,072 | inferred |  | CC BY-NC 4.0 |
| `nader_pherc1447_w058` | Youssef Nader | hand_strokes | 1 | 1,078 | 1,078 | documented |  | CC BY-NC 4.0 |
| `nader_pherc1447_w060` | Youssef Nader | hand_strokes | 1 | 916 | 916 | documented |  | CC BY-NC 4.0 |

### PHerc. 1545

Scan 20250821151648, 9.36 µm, 113 keV; 3 canvases, 726 rows, 128 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `pherc1545_garden_variety` | The Garden Variety (Otto Watson-Brown, Liam Warner, Nicola Bodill) | read_letters | 1 | 128 | 128 | inferred |  | MIT |
| `tschudi_pherc1545_h127` | Yohann Tschudi | model_assisted_strokes | 1 | 365 | 0 | yes |  | CC BY-NC 4.0 |
| `tschudi_pherc1545_h91` | Yohann Tschudi | model_assisted_strokes | 1 | 233 | 0 | yes |  | CC BY-NC 4.0 |

### PHerc. 1667

Scan 20251217075048, 2.40 µm, 78 keV; 12 canvases, 27,488 rows, 27,488 allowed for the 3D prize. Model maps, loaded only when asked: 14 segments, 484,004 rows.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `organisers_2um_pherc1667` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_labels | 6 | 10,882 | 10,882 | inferred |  | CC BY-NC 4.0 |
| `organisers_2um_pherc1667_validation` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_labels | 5 | 1,480 | 1,480 | inferred | organisers' validation part | CC BY-NC 4.0 |
| `stos_2um_pherc1667` | Vesuvius Challenge team (stos labels) | fine_scan_labels | 1 | 15,126 | 15,126 | documented |  | MIT |
| `team_2um_map_pherc1667` | Vesuvius Challenge team (ink detection) | model_labels | 14 | 484,004 | 484,004 | documented |  | CC BY-NC 4.0 |

### PHerc. Paris 4

Scan 20260411134726, 2.40 µm, 78 keV; 9 canvases, 35,402 rows, 35,402 allowed for the 3D prize.

| Zone | Source | Categories | Canvases | Rows | Allowed for the 3D prize | Clean model chain | Held out by | Licence |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | :--- |
| `organisers_2um_phercparis4` | Vesuvius Challenge annotation team (label set 20260918) | fine_scan_labels | 8 | 33,566 | 33,566 | inferred |  | CC BY-NC 4.0 |
| `stos_2um_phercparis4` | Vesuvius Challenge team (stos labels) | fine_scan_labels | 1 | 1,836 | 1,836 | documented |  | MIT |

**8.64 um prize scans: 258 canvases, 62,483 rows, 43,415 allowed for the 3D prize. 9.36 um prize scans: 646 canvases, 219,581 rows, 188,122 allowed for the 3D prize. 2.40 um scans (separate shelf): 21 canvases, 62,890 rows. 7.91 um scans (separate shelf): 974 canvases, 98,254 rows. Model maps (loaded only when asked): 70 segments, 1,326,278 rows.**
<!-- /ZONES -->

Published annotations not converted yet, with links:

<!-- NOT_BUILT -->
**PHerc. 0306B**

- PHerc0306B claim map of Warner and Bodill (TRACE v3B x their A-hn models) on the claim surface: https://huggingface.co/datasets/Prodigle/pherc0306b-first-letters (results/), https://github.com/SirProdigle/pherc0306b-first-letters (CC BY-NC 4.0 / MIT); a fusion of model maps, not an annotation; their machine labels on four other surfaces are in the library

**PHerc. 0846B**

- A third hand-labelled PHerc0846B sheet by J. and D. Chen (20261118030003, PRIZESHEET_B_3): https://github.com/jeff-j-chen/HercUeNet (MIT (repository)); its mesh is not in the authors' public archive

**PHerc. Paris 4**

- `team_2um_map_phercparis4`: ink and blank placed by a program from the team's released ink map of each segment (canonical 2 um model 20260417190342-new_canon_autoresearch_recipe, 8-bit, read on the segment's canvas on the 2.4 um scan); no person drew or checked them. Ink where the map is >= 128, blank where it is <= 50 and 0.15 mm or more from ink; 51-127 is never labelled (holes of a stroke narrower than 0.10 mm are filled before its centre line is taken, so a few ink points score under 128); the 0-255 score of every point is in scores/ (same source_file, source_row, point). Lifted on the segment's plain mesh on the 2.4 um scan 20260411134726 and kept there, in its level-0 voxels (no registration). Not loaded by default: query.load(..., include_model_maps=True), or name the zone, or categories=['model_labels']. Over damaged papyrus the map spreads into square-edged patches (its 256-pixel tiles); no filter is added; https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHercParis4/segments/

**Several scrolls or other scans**

- HerculeX letter-mark sheets on PHerc0846A / 0846B (about 380 sheets, two exports of 11-18 and 11-21): https://github.com/jeff-j-chen/HercUeNet (dilated_inklabels/20261118010001-..., 20261121010001-...) (MIT (repository)); who traced the marks is not stated; meshes in the authors' archive
- J. and D. Chen's other donor labels (PHerc1667 fine scan) and two PHerc0257 prize sheets of 13 and 16 Dec named in their code: https://github.com/jeff-j-chen/HercUeNet (dilated_inklabels/, train_masks/, assemble_training_segments.py) (MIT (repository)); the 1667 donor labels are not converted yet (their two PHerc0172 sheets are, on 3d/7.91um/); the 0257 labels are not in the published tree (commit a6825784); their 13 donor patches on 0009B, 0841, 0500P2, 0814, 0139 and 0306B are in the rows
- Youssef Nader's v8-in training patches (PHerc0139 w033 / w035 / w041 / w044, 0814, 0500P2, 0009B, at about 8 um): https://huggingface.co/datasets/YoussefMoNader/ink-8um-v8-patchpack (CC BY-NC 4.0); 64 x 64 patches placed in the canvases of Nader's own segment versions (0139 w033v5 / w035v8 / w041v8 / w044v8, 0814_46527n9, 0500P2_front, 0009B_ag132115); the meshes of those versions are not published with the pack, so the labels cannot be placed in 3D yet
- Studio thin-stroke training data (thin15, w96) and approved expansions of 0814 / 0841 / 0009B: https://huggingface.co/datasets/paranke/vesuvius-814-841-9b-studio-thin15-w96-training-data (other (see card)); 99 GB; overlap with the Studio set not measured yet
- Legibility judgements of about 1 cm windows of ink maps (PHerc0139, 0814, 1667, 0172, Paris 4): https://huggingface.co/datasets/LimeGS/herculaneum-legibility-proxy-labels-v5 (CC BY-NC 4.0); judgements of windows, not strokes
- Reader v2 teacher maps (model output, no depth): https://huggingface.co/datasets/domenicor046/reader-v2-labels (MIT); model maps, not annotations
- Grand Prize 2023 label images (Scroll 1, 7.91 um): https://github.com/ScrollPrize/villa (deprecated/ink-detection/all_labels) (MIT); outside the 8.64 um and 9.36 um scans
- Parts of the organisers' label set 20260918 that hold no published labels: `organisers_fine_pherc0009b`, `organisers_fine_pherc0009b_validation`, `organisers_fine_pherc0139_heldout`, `organisers_fine_pherc0500p2`, `organisers_fine_pherc0500p2_heldout`, `organisers_fine_pherc0814_heldout`, `organisers_fine_pherc0841`, `organisers_fine_pherc0841_heldout`
<!-- /NOT_BUILT -->

## Row format (`3d/`)

`3d/<shelf>/<scroll>/<zone>/<canvas>.parquet` holds one row per polyline. The shelf is the scan's voxel size:
`8.64um` (116 keV) or `9.36um` (113 keV) on the prize scans, `2.40um` (78 keV) or `7.91um` (53 keV) on the separate
shelves (see Other scan series). Every sidecar of a rows file keeps that path under its own folder
(`geometry/3d/...`, `written_side/3d/...`, `scores/3d/...`, `letters/3d/...`). The schema is the stos label schema
plus the library's columns:

| Column | Meaning |
| :--- | :--- |
| `scroll`, `scribble_id`, `label`, `grown`, `parent_id`, `points_zyx` | as in stos; `points_zyx` in level-0 voxels |
| `volume` | the native scan the points are in (bucket volume id) |
| `normals_zyx` | the unit normal of the annotated surface at each point, from the surface the annotation was drawn on or, for scribbles drawn in a volume (`stos_*`, `stos_2um_*` included) and labels published as points (`jonathan8520_*`), measured on the CT; empty on the few rows of those eight files where no normal could be measured. A row holds either no normal or exactly one per point: the build refuses any other row. The catalogue gives `has_normals` (some rows have normals) and `rows_with_normals` per file |
| `canvas` | the surface the annotator drew on (for 3D scribbles: the volume they were drawn in) |
| `category` | the kind of evidence (table below) |
| `zone` | one source on one scroll (catalogue entry) |
| `prize_3d`, `prize_3d_reason` | allowed for the 3D Ink Detection Prize, and why not |
| `ink_depth_vx` | where the ink shows on the CT along `normals_zyx`, in voxels; null where no plane stands out |

`scribble_id` is not a row key: one stroke can span several rows.

Strokes read from a skeleton of a 2D mask leave, where two junction pixels touch, a row of exactly two points 1 to
1.5 voxels apart whose points already lie on the branches. Such a row is removed when both its points lie within 1.5
voxels of another ink row of the same file, so no ink is lost; the catalogue counts them per file
(`junction_stubs_removed`), and the earlier rows stay in `versions/`.

## The two settings of the prize scans (`8.64um/`, `9.36um/`)

The prize scans come at two settings, each on its own shelf: 8.64 um at 116 keV and 9.36 um at 113 keV. A scroll lies
in one of them. The labels each holds in this release (the model maps are counted apart):

<!-- SCANS -->
| Shelf | `query.load(series=...)` | Scan | Scrolls | Files | Rows | Ink rows | Blank rows | Allowed for the 3D prize | Letters |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `3d/8.64um/` | `prize_8.64um` | 8.64 um, 116 keV | PHerc. 0009B, 0306B, 0343, 1218, 1447 | 258 | 62,483 | 4,609 | 57,874 | 43,415 | 459 |
| `3d/9.36um/` | `prize_9.36um` | 9.36 um, 113 keV | PHerc. 0125, 0139, 0211, 0257, 0358, 0500P2, 0814, 0826, 0841, 0846A, 0846B, 1203, 1545 | 646 | 219,581 | 17,280 | 202,301 | 188,122 | 1,136 |
<!-- /SCANS -->

- `query.load` reads both by default (`series="prize_9um"`). `series="prize_8.64um"` or `series="prize_9.36um"` reads
  one alone; a scroll or zone of the other setting asked with it is an error that names its setting.
- Points and lengths are in level-0 voxels of each scroll's own scan: the same count of voxels is 8 % longer in
  micrometres on the 9.36 um scans than on the 8.64 um ones.

## Other scan series (`2.40um/`, `7.91um/`)

Some papyri carry labels on scans that are not the prize scans (8.64 um and 9.36 um). They sit on shelves of their own and
are never mixed with the prize scans:

| Shelf | Series (`query.load(series=...)`) | Scans | What is there |
| :--- | :--- | :--- | :--- |
| `3d/2.40um/` | `fine_2.4um` | PHerc. Paris 4 `20260411134726`, PHerc. 1667 `20251217075048` (2.40 um, 78 keV) | the organisers' label set 20260918 (ink and the blank it vouches for, read on their segments), its validation part on PHerc. 1667, and the stos scribbles of both scans (`fine_scan_labels`); the team's model maps of PHerc. 1667 (`model_labels`, loaded only when asked) |
| `3d/7.91um/` | `low_kev_7.91um` | PHerc. 0172 `20261206143101` (7.91 um, 53 keV) | J. and D. Chen's two hand-labelled donor sheets, drawn on the older reconstruction and placed on the organisers' meshes of the same segments on this one (same grid of nodes, moved 2 to 3 voxels) (`chen_pherc0172_hand`); 1,038 letters, 33 strokes with no letter named and 7 areas with no ink, on Forrest's unwrap (`tschudi_pherc0172_letters`) |
| `3d/7.91um/` | `low_kev_7.91um` | PHerc. 0842 `20261228235830` (7.91 um, 53 keV) | 422 letters, 117 strokes with no letter named and 28 areas with no ink, on Forrest's unwrap (`tschudi_pherc0842_letters`) |

- `query.load` reads the prize scans unless a series is named; a scroll or zone of another series asked without it is
  an error that names the series. Zones of two series asked together are refused: ask them apart, or `series="all"`.
- Points and every length (`ink_depth_vx`, the geometry's faces, gaps and thicknesses) are in level-0 voxels of their
  own scan. On the 2.40 um scans the CT is read at pyramid level 2 (9.6 um, the prize scans' scale) and the lengths
  are written back in level-0 voxels; `query.rescale(table, 2)` gives points and lengths in level-2 voxels, once.
  The tolerances the measures state in voxels (3 voxels, 10 voxels, 64 voxels) are counted at the level read: on
  these scans 3 voxels are 12 voxels of the scan, about the same length as on the prize scans.
- The sheet geometry of these scans is measured with their own CT thresholds (catalogue `volumes`, `ct_thresholds`:
  air, papyrus, minimum edge), set from the grey levels of each scan along the normals of its labels.
- `prize_3d` follows the same rule as on the prize scans (a model chain cleared of the reserved thirds, outside the
  reserved top third of a Grand Prize scroll); none of these scrolls is on the Grand Prize list. The Chens'
  PHerc. 0172 sheets are `false` (their model chain is not recorded).

## Model maps (`team_2um_map_*`, `scores/`)

For each segment of some scrolls, the Vesuvius Challenge team released the 8-bit ink map of its canonical 2 um ink
model (`20260417190342-new_canon_autoresearch_recipe`), read on the segment's fine scan (2.2 to 2.4 um). The zones
`team_2um_map_<scroll>` hold these maps as rows of category `model_labels`: a program placed them from the map; no
person drew or checked them.

<!-- MODELMAPS -->
| Zone | Scroll | Shelf | Segments | Rows | Ink rows | Blank rows | Rows + scores | Per-point geometry | Ink points under 128 |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `team_2um_map_pherc0009b` | PHerc. 0009B | `3d/8.64um/` | 6 | 54,004 | 8,338 | 45,666 | 62.8 MB | 157.9 MB | 42 of 128,562 (0.03 %) |
| `team_2um_map_pherc0139` | PHerc. 0139 | `3d/9.36um/` | 33 | 622,714 | 71,839 | 550,875 | 781.8 MB | 1.83 GB | 504 of 968,484 (0.05 %) |
| `team_2um_map_pherc0343p` | PHerc. 0343P | `3d/8.64um/` | 1 | 1,611 | 173 | 1,438 | 3.3 MB | 4.9 MB | 1 of 1,976 (0.05 %) |
| `team_2um_map_pherc0500p2` | PHerc. 0500P2 | `3d/9.36um/` | 7 | 30,276 | 3,189 | 27,087 | 47.0 MB | 110.1 MB | 6 of 45,865 (0.01 %) |
| `team_2um_map_pherc0814` | PHerc. 0814 | `3d/9.36um/` | 6 | 116,816 | 23,114 | 93,702 | 106.2 MB | 265.1 MB | 146 of 293,134 (0.05 %) |
| `team_2um_map_pherc0841` | PHerc. 0841 | `3d/9.36um/` | 3 | 16,853 | 2,219 | 14,634 | 22.5 MB | 58.5 MB | 11 of 32,500 (0.03 %) |
| `team_2um_map_pherc1667` | PHerc. 1667 | `3d/2.40um/` | 14 | 484,004 | 69,905 | 414,099 | 565.9 MB | 1.26 GB | 246 of 851,084 (0.03 %) |
<!-- /MODELMAPS -->

- **What is labelled.** Ink where the map is at least 128, blank where it is at most 50 and at least 0.15 mm from
  ink; the band 51 to 127 is never labelled. The rows are made as for any 2D canvas of the library (stroke centre
  lines and blank lines, lifted on the segment's mesh). Holes of a stroke narrower than 0.10 mm are filled before
  its centre line is taken, as for hand labels, so a few ink points lie where the map is under 128 (last column of
  the table); no blank point is above 50.
- **Canvas pixel.** The rules above are lengths on the papyrus, so they need the size of a canvas pixel there. It is
  measured on the segment's mesh: a segment is not always drawn one voxel of its fine scan to the pixel. The segments
  drawn coarser are named in their zone's `note` (`catalogue.json`, `zones`) with the measured pixel and what their
  map holds; their files were built again with it, and the note of their current version (`versions.json`) states
  the pixel and the rows of both versions.
- **Stroke width.** A form wider than 2.2 stroke widths is not one stroke of the pen, and no row teaches it (as for
  the hand labels). The width is measured once per segment, on the tile of its map that holds the most paint. A
  segment whose measure is under half or over twice the median of its scroll's other segments was measured on a tile
  without writing: it is converted again with that median, its zone's `note` names it, and the note of its current
  version (`versions.json`) states both widths and the rows of both versions. A scroll with fewer than four converted
  segments, or where half the segments or more lie that far from the others, gives no such median: its segments keep
  their own measure.
- **Scores.** The map's own value (0 to 255) at every point is in `scores/<rows path>.scores.parquet` (`source_file`,
  `source_row`, `score`: one list per row, aligned with `points_zyx`); `query.with_scores(root, rows)` appends it to
  loaded rows. A stricter cut can be drawn from it; a looser one cannot (no point exists in the unlabelled band).
- **Loading.** Never loaded by default: `query.load(root, include_model_maps=True, ...)`, naming the zone, or
  `categories=["model_labels"]`. They are large (table above, their per-point geometry about twice as much again):
  the documented downloads leave them out (`ignore_patterns=["*team_2um_map_*"]` of `snapshot_download`, `--exclude`
  of `huggingface-cli download`), and `--include "*team_2um_map_pherc1667*" --include "checks/*"` fetches one
  scroll's, with the rows a person's labels judged. The same patterns leave out the letter boxes that AI agents
  placed on these maps, whose small files are filed in the maps' zones (`letters/.../team_2um_map_*/`):
  `--include "letters/*"` fetches them (see Letters). `one_per_place` compares every point with the other sources of
  the scroll: load one scroll at a time.
- **In the catalogue.** `catalogue.json` lists the model maps' files apart, under `model_map_files` (counted in
  `model_map_totals`): `files` and `totals` keep describing what people annotated, and a reader written before the
  model maps never meets them. `herculabel.catalogue.load` returns both lists as one; reading the model maps takes
  the package of 2026.12.22.1 or later.
- **Where the map is wrong.** Over damaged papyrus the map spreads into square-edged patches (the model reads
  256-pixel tiles); nothing is filtered out. On the six PHerc. 1667 segments that also carry the organisers' labels,
  the map's ink against theirs inside the labelled area: precision 0.79, recall 0.73 (pixels of the 2.399 um canvas).
- **Judged by a person's labels.** On the segments that also carry the organisers' fine-scan labels, every row of
  the map is put against those labels in the scan's voxels (rule under « Trust modes »): a confirmed row reads as
  `sure_model`, a contradicted one as `junk`. <!-- JUDGED -->PHerc. 0009B, 1 segment (`20250919125754`): of 54,004 rows, 1,055 are confirmed (95 ink, 960 blank) and 43 contradicted (37 ink, 6 blank). PHerc. 0139, 3 segments (`20250108000005`, `20260112000000`, `20260126000000`): of 622,714 rows, 661 are confirmed (124 ink, 537 blank) and 66 contradicted (60 ink, 6 blank). PHerc. 0500P2, 1 segment (`20250825181859`): of 30,276 rows, 1,061 are confirmed (133 ink, 928 blank) and 20 contradicted (12 ink, 8 blank). PHerc. 0814, 1 segment (`20260226000000`): of 116,816 rows, 241 are confirmed (40 ink, 201 blank) and 4 contradicted (4 ink, 0 blank). PHerc. 0841, 3 segments (`20260220213127`, `20260220214732`, `20260221022814`): of 16,853 rows, 1,470 are confirmed (179 ink, 1,291 blank) and 98 contradicted (95 ink, 3 blank). PHerc. 1667, 6 segments (`20240304141531`, `20240304144031`, `20240304161941`, `20251208130119`, `20251212185248`, `20251223230000`): of 484,004 rows, 15,200 are confirmed (1,283 ink, 13,917 blank) and 988 contradicted (862 ink, 126 blank).<!-- /JUDGED -->
  The other rows lie where the person labelled nothing, or in the band around a stroke, and stay `not_sure`. The
  map's score separates the two only in part.
  <!-- CUTS -->Of the judged ink strokes of PHerc. 0009B, 90 % of the length is confirmed at the map's cut of 128, 95 % at 224 (98 % of the confirmed length kept) and 98 % at 240 (55 % kept). Of those of PHerc. 0139, 80 % of the length is confirmed at the map's cut of 128, 93 % at 224 (88 % of the confirmed length kept) and 100 % at 240 (6 % kept). Of those of PHerc. 0500P2, 96 % of the length is confirmed at the map's cut of 128, 100 % at 224 (97 % of the confirmed length kept) and 100 % at 240 (33 % kept). Of those of PHerc. 0814, 89 % of the length is confirmed at the map's cut of 128, 91 % at 224 (95 % of the confirmed length kept) and 100 % at 240 (62 % kept). Of those of PHerc. 0841, 78 % of the length is confirmed at the map's cut of 128, 82 % at 224 (91 % of the confirmed length kept) and 89 % at 240 (30 % kept). Of those of PHerc. 1667, 74 % of the length is confirmed at the map's cut of 128, 82 % at 224 (92 % of the confirmed length kept) and 91 % at 240 (39 % kept).<!-- /CUTS -->
- **Placement.** Each map is lifted on its segment's own mesh on the fine scan it was read on. PHerc. 1667 stays
  there, in that scan's level-0 voxels (shelf `3d/2.40um/`, `series="fine_2.4um"`). The other scrolls are carried to
  their prize scan by the team's registration, the one that carries the scroll's fine-scan labels:

  | Scroll | Fine scan of the map | Carried to | Team's registration |
  | :--- | :--- | :--- | :--- |
  | PHerc. 0009B | `20250820154339`, 2.401 um | 8.64 um, `3d/8.64um/` | `20250521125136-to-20250820154339-r2`, run backward |
  | PHerc. 0139 | `20260102150214`, 2.399 um | 9.362 um, `3d/9.36um/` | `20260102150214-to-20250728140407-r2` |
  | PHerc. 0343P | `20260304131111`, 2.215 um | 8.64 um, `3d/8.64um/` | `20250521134555-to-20260304131111-r2`, run backward |
  | PHerc. 0500P2 | `20250526151718`, 2.215 um | 9.362 um, `3d/9.36um/` | `20250526151718-to-20250820143440-r2` |
  | PHerc. 0814 | `20260309142202`, 2.399 um | 9.362 um, `3d/9.36um/` | `20260309142202-to-20250804134230-r2` |
  | PHerc. 0841 | `20260319124803`, 2.403 um | 9.366 um, `3d/9.36um/` | `20260319124803-to-20250821151531-r2` |

  The written face is `face_offset`, measured per point as for every zone. File by file, the points of a map lie
  this far from it (the voxel is the one of the shelf's scan). The last column counts the files whose median is above
  3 voxels of the pyramid level the CT was read at, the length `share_over_3vx` counts in `catalogue.json`: 3 voxels
  of an 8.64 or 9.36 µm scan, 12 voxels of a 2.40 µm scan (read at level 2):

<!-- MAPFACE -->
| Zone | Scroll | Files | Median distance from a file's points to the written face, smallest to largest file | Files above 3 voxels of the level the CT was read at (26 to 29 µm) |
| :--- | :--- | ---: | :--- | ---: |
| `team_2um_map_pherc0009b` | PHerc. 0009B | 6 | 2.7 to 3.1 voxels (23 to 27 µm) | 1 |
| `team_2um_map_pherc0139` | PHerc. 0139 | 33 | 1.0 to 2.2 voxels (10 to 21 µm) | 0 |
| `team_2um_map_pherc0343p` | PHerc. 0343P | 1 | 4.3 voxels (37 µm) | 1 |
| `team_2um_map_pherc0500p2` | PHerc. 0500P2 | 7 | 1.8 to 3.0 voxels (17 to 28 µm) | 0 |
| `team_2um_map_pherc0814` | PHerc. 0814 | 6 | 1.2 to 2.0 voxels (11 to 19 µm) | 0 |
| `team_2um_map_pherc0841` | PHerc. 0841 | 3 | 2.3 to 2.4 voxels (21 to 22 µm) | 0 |
| `team_2um_map_pherc1667` | PHerc. 1667 | 14 | 2.9 to 7.9 voxels (7 to 19 µm) | 0 |
<!-- /MAPFACE -->

- **3D prize.** `reserved_model` is `no` for every model map. For PHerc. 0139 and PHerc. 1667 it rests on the word of
  the organisers (Paul Henderson, rules thread, 2026-12-21, asked about these two scrolls: « the released ink maps for
  those use the canonical 2um ink model which is fine for prize. and since they aren't reserved scrolls you can use
  their full height »): `reserved_model_basis` is `documented`. For PHerc. 0009B, 0343P, 0500P2, 0814 and 0841 it is
  `inferred`: their maps come from the same model and none of them is on the Grand Prize list, but the organisers
  were not asked about them; `documented_only=True` leaves them out.
- **Not converted yet.** The maps the team released that are not rows yet are named above under
  « Published annotations not converted yet ».

- **On one sheet twice.** A file is one segment, and a segment is meant to be one turn of the sheet. Where two of the
  team's meshes run on one sheet (the same turn traced twice, or the end of one mesh on its neighbour's sheet), the
  map's ink of that place is in the zone twice. The catalogue says it per file: `same_sheet` lists the other files of
  the zone this file lies on, with the share of its own points that do (so a small file wholly on a large one has a
  share of 1 there, and the large one a small share back). A point lies on another file's sheet when that file has a
  point within 28 µm of it along the normal and within 56 µm in its plane; one point in ten is measured, and shares
  under 2 % are not listed. A share of a few percent is not by itself a second trace: on PHerc. 1667 neighbouring
  segments lie a median 113 to 130 µm apart, and about a tenth of the footprint two of them have in common is closer
  than 28 µm. Nothing is removed from the files. To keep one label per place, `query.load(..., one_per_place=True)`,
  or `query.one_per_sheet(rows)` alone, takes the files the catalogue states on one sheet for a fifth or more of
  either file's points: the file that comes first by name (the earlier trace) is kept whole, and a row of a later
  file is dropped when more than half of its points lie on the earlier file's sheet. A row with half or less of its
  points there stays whole, so a part of the doubling remains at the edges of the shared area; files that only touch
  a neighbour in places are not compared. A person's labels judge a file, not its twin: on PHerc. 0139,
  `20260126000000` (the team's trace w045) is judged and `20260325000000` (w046), on the same sheet for seven tenths
  of its points, is not, so the same ink can be `sure_model` in the first and `not_sure` in the second; the other
  pair there is `20260108000000` (w041) and `20260206000000` (w042). Where a zone has more than four such pairs (the
  many small segments of a fragment overlap), the table counts them and names the largest; every pair is in the
  catalogue.

<!-- SAME_SHEET -->
| Zone | Files | On one sheet for a fifth or more (share of each file) | Other files within 28 µm of a neighbour in places (largest share) |
| :--- | ---: | :--- | :--- |
| `team_2um_map_pherc0009b` | 6 | `20250919131352` and `20250919132115` (40 % and 32 %); `20250919064353` and `20250919125754` (23 % and 14 %); `20250919064353` and `20250919131352` (21 % and 13 %) | 1 file, 10 % |
| `team_2um_map_pherc0139` | 33 | `20260126000000` and `20260325000000` (71 % and 70 %); `20260108000000` and `20260206000000` (34 % and 36 %) | 23 files, 2 to 10 % |
| `team_2um_map_pherc0343p` | 1 | none | none |
| `team_2um_map_pherc0500p2` | 7 | `20250611171745` and `20250628074500` (50 % and 18 %); `20250611171745` and `20250716055229` (49 % and 48 %); `20250628074500` and `20250716055229` (18 % and 48 %) | none |
| `team_2um_map_pherc0814` | 6 | `20250925222237` and `20251001060526` (30 % and 17 %); `20250926051122` and `20250928235953` (20 % and 17 %) | 1 file, 11 % |
| `team_2um_map_pherc0841` | 3 | none | 2 files, 6 % |
| `team_2um_map_pherc1667` | 14 | none | 14 files, 2 to 12 % |
<!-- /SAME_SHEET -->

## Provenance categories

Categories that hold rows in this release, with their labels (generated from the rows):

<!-- CATEGORIES -->
| Category | Evidence | Rows | Labels in the rows |
| :--- | :--- | ---: | :--- |
| `hand_strokes` | strokes drawn by a person on the surface, and the blank that person vouched for | 52,389 | no_ink 47,356, ink 5,033 |
| `model_assisted_strokes` | strokes painted with a model's help and approved by a person (e.g. the Studio training labels) | 126,534 | no_ink 115,751, ink 10,783 |
| `ai_proposed_strokes` | strokes, or areas with no ink, proposed by AI models on a reader's ink map, each accepted by eye by a person | 180,008 | no_ink 173,034, ink 6,974 |
| `read_letters` | a reader's ink map kept only inside letters a person read and marked (traces or letter boxes) | 668 | ink 668 |
| `raw_winner_map` | the winners' ink map over their whole surface, no reading applied | 1,127 | ink 1,127 |
| `model_labels` | ink and blank placed in 3D by a program from a model's ink map, with no person drawing or approving them | 1,338,574 | no_ink 1,159,201, ink 179,373 |
| `fine_scan_transfer` | labels drawn on a 2.2-2.4 um scan, carried to the prize scan of the same papyrus (8.64 um or 9.36 um) through the team's reviewed registration | 7,296 | no_ink 5,914, ink 1,382 |
| `fine_scan_labels` | labels drawn on a 2.4 um scan, kept in that scan's level-0 voxels (no registration to another scan); on the separate 2.40um shelf, never mixed with the prize scans (8.64 um, 9.36 um) | 62,890 | no_ink 48,565, ink 7,660, verso 4,945, verso_fibre 1,534, air 186 |
<!-- /CATEGORIES -->

The catalogue defines further categories (`categories` in `catalogue.json`) that hold no rows in this release.

## How the pen-stroke letters are made

This is about the letters of the category `ai_proposed_strokes` (zones `tschudi_pherc<scroll>_letters`).

- **Who does what.** Two general AI models (not the ink readers) propose the letters and their strokes on the published
  ink maps of the scroll. Yohann Tschudi looks at each letter by eye and accepts or rejects it. No papyrologist checked
  them.
- **Strokes.** Each letter is drawn as pen strokes 0.45 mm wide. The 3D ink points (`3d/`) follow the centre line of each
  stroke. In 2D both are given: `ink.png` is the stroke at its full width, `taught_ink_points.png` the centre-line points.
  The width is that of the pen, not a measure of the ink: a pixel near the edge of a stroke may hold none.
- **Gaps.** A stroke follows the ink the map shows and can cross a short break in it. Of the 2,366 forms, 157
  cross a break longer than 0.1 mm and 4 one longer than 0.5 mm (a break: map under 25 % along the centre line,
  places not read included, with ink on both sides).
- **One sheet.** The flat CT is looked at under every letter: papyrus fibres, horizontal and vertical, that go on without
  a cut say that the surface stays on one sheet. Where they are judged not to, the letter is left out. This is a judgement
  by eye, not a proof: the note of each zone in `catalogue.json` says where doubt remains (12 letters of PHerc. 0842).
- **No ink.** Papyrus is marked as no ink only where the map shows no mark. A piece without such marks says nothing about
  the papyrus around its letters: it is unlabelled, not blank.
- **Certainty.** Given letter by letter in `letters/` (`certainty`, and `candidates` for the other possible readings).

`query.load(root, categories=[...])` takes this category or leaves it out. The category also holds the ten strokes of
PHerc. 0358, zone H87 (`tschudi_pherc0358_h87`), redrawn the same way with no letter named, and the no-ink areas that
HercuLabels added in the same way to three zones of other authors (`pherc0846b_wsmv3_hand`, `forrest_pherc1447_unwrap`,
`pherc1218_aranke`). Until version 2026.12.30.1 all these rows were in `model_assisted_strokes`: ask for both names to get
the same selection as before. The trust mode `sure_human` says that a person accepted the row, not that the reading is
certain: see `certainty`.

## 3D Ink Detection Prize

A row is allowed (`prize_3d = true`) when both of these hold:

- no point reaches `floor(2Z/3) − 512` on one of the 13 Grand Prize volumes (Z read from the bucket);
- the zone's `reserved_model` is `no`: no model behind the labels (the annotator's guide, or the model that placed
  them) is known to have been trained on a reserved third. The evidence is quoted per zone in
  `reserved_model_evidence`. `reserved_model_basis` says how the `no` stands. `documented` means every model is named
  and its training data are published, or the organisers name it as allowed. `inferred` means one step is reasoned,
  marked `[inferred]` in the evidence. For example, the Studio zones name four teachers, and the training data of one
  of them (PS48, an organisers' prediction) are not published. `query.load(..., documented_only=True)` keeps only the
  documented zones.

The two other values of `reserved_model` never allow a row. `not recorded`: which model the labels rest on, or what
that model was trained on, is not established by what the source publishes. `yes`: a model behind the labels was
trained on a reserved third, on its author's word or on its own record; in this release, the labels lifted from an
ensemble map one of whose models was pretrained on surfaces of reserved regions. Where an author answered since a
zone was first described, the evidence gives the dated answer and what the zone stood as before; the annotations of
that zone get a new version (`provenance`, see [Versions](#versions)), and the rows written before stay under
`versions/`.

A row that is not allowed stays in the library, with the reason, and is public; `load(..., prize_3d=True)` never
returns it. On PHerc. 0358, for example, the parts of three annotations that reach the reserved third stay readable
but out of every 3D-prize selection, and no row of PHerc. 0257 is allowed. A row is one stroke: a stroke that crosses the guard is left out whole.

On the 2D shelf, each canvas of a Grand Prize scroll carries `prize_3d.png`: white where the surface under the pixel
lies below the guard at every surrounding grid point and the zone's model is cleared. A 2D selection for the 3D prize
takes the paint inside that mask only. In the viewer, the « 3D Prize » filter keeps the canvases allowed whole, and
the « Info » of each canvas says « Allowed », « Partly » or « Not allowed », with the reason (rows in the reserved
third, or a provenance that is not verified).

The prize rules are on
[scrollprize.org/prizes](https://scrollprize.org/prizes). Read them yourself: the flag records the evidence found,
not a ruling.

## Facts for choosing training and evaluation data

- `held_out_by`: who keeps a zone out of their own training, with the source.
- `team_split`: the organisers' own training / validation part.
- `overlaps`, per file in the catalogue: the other zones lying on the same papyrus, with the share of points within
  4 voxels and the label conflicts within 1 voxel. For example, some Studio training canvases lie on segments that the
  public readers hold out. On the 2.40 µm scans these are voxels of pyramid level 2 (9.6 µm, the distances of the
  prize scans), as the file's `overlaps_voxels` says. A model map's file states `not measured`: the maps are compared
  among themselves (`same_sheet`) and with the people's labels of their segment (`checks/`).
- `version`, per file: the source commit when a newer version replaced an earlier one.
- `author_caution`, per zone: what the zone's own author says against using it (next section).
- `mode`, per row at load: who stands behind the row, a person, a model a person's labels confirm, a model nobody
  checked, or a model a person's labels contradict (section « Trust modes »).
- `licence_spdx`, per zone: the licence of the labels as one SPDX identifier (`MIT`, `CC-BY-NC-4.0`, or `NOASSERTION`
  where the source states none). `licence` keeps the source's wording, and `licence_notes` repeats it where it says
  more than the identifier (code under another licence, no licence stated).
- `models`, per zone: the models recorded behind the labels, one entry each, with `name`, `used_as` and `weights`
  (the file, hash or commit the source gives, or `not recorded`). `used_as` is `map` (the labels are the model's ink
  map: whole, inside the letters a person read, or accepted cell by cell), `guide` (a person drew or painted while
  looking at its map), `possible guide` (the authors say they draw on its maps; whether these labels were is not
  recorded) or `grow` (it extended a person's scribbles); `model_uses` in the catalogue says the same.
  `models_complete` is true when these are all the models behind the labels and each label's model is known; an
  empty list with `models_complete` false means that no model is recorded for these labels, as for the team's labels
  drawn on the 2.2 to 2.4 µm scans. The list restates `reserved_model_evidence` model by model and decides nothing:
  `reserved_model` does.
- `has_vouched_blank` and `vouched_blank_px`, per file that has a 2D canvas: whether, and over how many canvas
  pixels, the annotator vouched for blank outside the paint (`vouched.png` and not `ink.png`). A canvas of ink alone
  gives no negative. <!-- NO_BLANK -->Of the 1879 canvases of this release, 344 in 15 zones hold ink alone (`has_vouched_blank` false): `forrest_pherc1447_unwrap`, `pherc0211_aranke`, `pherc0257_aranke`, `pherc0257_demeij_hand`, `pherc0306b_demeij_w040`, `pherc0306b_warner_bodill`, `pherc0358_siteB_X5c`, `pherc0841_community_hand`, `pherc0846b_koenders`, `pherc1545_garden_variety`, `tschudi_pherc0139_letters`, `tschudi_pherc0172_letters`, `tschudi_pherc0343_letters`, `tschudi_pherc0842_letters`, `tschudi_pherc1203_letters`.<!-- /NO_BLANK -->
- `surface_snapped`, per zone: `yes` when the source says its surface was moved onto the written face (snapped)
  before the labels were drawn, with the tool in `surface_snap_method`; `no` when it says the surface is as traced;
  else `not recorded`. <!-- SNAPPED -->Of the 78 zones of this release, 3 say `no` (`pherc0846b_wsmv3_hand`, `watsonbrown_inkr_pherc0814`, `watsonbrown_inkr_pherc0841`); the others are `not recorded`.<!-- /SNAPPED --> The library moves no surface; where
  the written face lies from each surface is measured (`written_side`, `face_offset`, section « Sheet geometry »).

## Author's cautions

A zone can carry `author_caution`: what its own author says against using it, dated and sourced. The rows stay in the
library as they were published, but `query.load` and `query.files` leave such a zone out unless
`include_cautioned=True` is passed or the zone is named in `zones`; `query.cautions(root)` lists the cautions.

<!-- CAUTIONS -->
> Jeff Chen (2026-12-21) advises against 3D use: early experimentation and unfixed sheet switches.

| Zone | Scroll | Canvases | Rows |
| :--- | :--- | ---: | ---: |
| `chen_pherc0009b_hand` | PHerc. 0009B | 4 | 5,485 |
| `chen_pherc0139_hand` | PHerc. 0139 | 2 | 1,039 |
| `chen_pherc0172_hand` | PHerc. 0172 | 2 | 5,029 |
| `chen_pherc0306b_hand` | PHerc. 0306B | 1 | 1,368 |
| `chen_pherc0500p2_hand` | PHerc. 0500P2 | 3 | 3,726 |
| `chen_pherc0814_hand` | PHerc. 0814 | 1 | 877 |
| `chen_pherc0841_hand` | PHerc. 0841 | 2 | 1,433 |
| `pherc0846a_chen` | PHerc. 0846A | 15 | 21,158 |
<!-- /CAUTIONS -->

## Trust modes

Every row that says ink or blank falls in one of four modes, by who stands behind it. A mode is not stored in the
rows files: `query.with_mode(root, rows)` derives it at load from the row's provenance category, from its zone's
author caution and, for a model map, from the table of its rows that a person's labels judged; `mode_basis` names
the fact behind each row's mode.

<!-- MODES -->
| Mode | What it holds | Rows | of which in the model maps |
| :--- | :--- | ---: | ---: |
| `sure_human` | drawn, read or approved by a person, with no caution from its author | 386,737 | 0 |
| `sure_model` | a model's label that a person's labels of the same segment confirm | 19,688 | 19,688 |
| `not_sure` | a model's label nobody checked, a person's labels their author cautions against, or a contributed letter measured off the ink map it was drawn on | 1,361,842 | 1,305,371 |
| `junk` | a model's label that a person's labels of the same segment contradict | 1,219 | 1,219 |
<!-- /MODES -->

- **A person's rows** are `sure_human`: what a person drew, read or approved (the viewer's « Sure · human » line: hand
  strokes, fine-scan labels, a reader's ink inside a letter a person read and marked, a model's paint a person
  approved), unless their own author cautions against them (`not_sure`, previous section).
- **A model's rows** are `not_sure` (the viewer's « Not sure » line) until a person's labels confirm or contradict
  them, row by row. A model map is judged where a person labelled the
  same segment (the organisers' fine-scan labels): in the scan's voxels, a map ink row is confirmed on a drawn
  stroke (its centre line within 0.25 mm) and contradicted in the blank the person vouched for (a blank line within
  0.18 mm). A map blank row is confirmed in the vouched blank and contradicted on a drawn stroke, there within
  0.10 mm of its centre line only: the map's blank starts 0.15 mm from the edge of its own ink, so further out it may
  be the flank of a stroke the map did draw, and is left unjudged. A row has a verdict when at least half of its
  points are judged and most of the judged ones fall on one side; every other row stays `not_sure`. The judged rows
  are listed in `checks/hand_checks.parquet` (small, in every download; `query.checks(root)`: `annotation`,
  `annotation_version`, `source_row`, `verdict`, `by`, and the counts of points behind the verdict; the rule and the
  files checked are in its metadata); a verdict applies to that version of the row only.
- **A contributed letter drawn off the ink map** is `not_sure`. A contribution that comes with the ink map its
  author drew on (`reading.png` beside `ink.png` in the canvas's folder) is measured letter box by letter box when
  it enters ([CONTRIBUTING.md](CONTRIBUTING.md), « What happens to a pull request »): the share of the letter's
  drawn ink that lies where the ink map shows none, the map counting as ink from a cutoff on (its author's where he
  gave one per box, else Otsu's threshold of the map inside the box); every drawn pixel of the box counts, a
  neighbouring letter's too where two boxes overlap. It is a measure, not a verdict: it says where
  the drawing lies, not whether the form is a letter, and a label drawn from the map itself lies on it by
  construction; `herculabel.letter_checks.measure` makes it again from the published files. Where the pen is wider than
  the ink of the map, the edges of every stroke lie off it whatever was drawn: such a zone is measured along the middle
  of its author's strokes instead (`measured_on` = `stroke_middle`; `letter_checks.measure_stroke_middle`, with the
  lines of the canvas's `record.json`), and the figure is the share of their length with no ink of the map within
  8 canvas pixels. PHerc. 0257 `pherc0257_demeij_hand` is measured this way, against `comparison.png`, the map
  published with it, which is not always the map its author drew on.
  <!-- LETTER_CHECKS -->
513 letter boxes of 4 zones are measured; 420 have at most 20 % of their drawn ink (or of their strokes' length, `measured_on`) off the map (PHerc. 0257 `pherc0257_demeij_hand` 91 of 105; PHerc. 0846B `pherc0846b_wsmv3_hand` 101 of 140; PHerc. 0814 `watsonbrown_inkr_pherc0814` 89 of 105; PHerc. 0841 `watsonbrown_inkr_pherc0841` 139 of 163). A plain load gives 16,723 of the 19,656 rows of their files (`pherc0257_demeij_hand` 437 of 522; `pherc0846b_wsmv3_hand` 1,810 of 1,980; `watsonbrown_inkr_pherc0814` 4,094 of 4,831; `watsonbrown_inkr_pherc0841` 10,382 of 12,323): all but the rows of the letters above that share, which `max_ink_beyond_map=None` loads.
<!-- /LETTER_CHECKS -->
  The measured boxes are listed in `checks/letter_checks.parquet` (small, in every download;
  `query.letter_checks(root)`: `annotation`, `annotation_version`, `canvas`, `box_yx`, `ink_map`, `measured_on`, `cutoff`,
  `cutoff_origin`, `label_ink_px`, `ink_beyond_map_share` and `source_rows`, the rows of the annotation that lie in
  the box; `query.letter_check_rule(root)` gives the measure and the threshold). The rows of a letter with more than
  20 % of its drawn ink off the map are `not_sure` and are left out of a load; `max_ink_beyond_map=0.5` moves the
  threshold, `max_ink_beyond_map=None` loads every letter (`query.letter_check_counts(root)` counts them per zone).
  A copy of the data without the table is refused for a zone the catalogue says was measured: a download that
  names its files names `checks/*` too.
  A measure applies to that version of the rows only: a load of another version of the annotation takes no account
  of it. The author's rows and pixels are not changed (where a contribution enters as a selection of its whole
  letters, its zone's `note` says so), and the author's own word
  on each letter (`certainty`) stays beside the library's figure (`ink_beyond_map_share`, under « Letters »).
- **A score is not a mode.** A high score of the map, or two models agreeing, is not taken as a confirmation: it
  is a fact to cut on (`query.with_scores`), measured against a person's labels under « Model maps ».
- **Loading.** `query.load(root, modes=["sure_human", "sure_model"])` keeps the rows of these modes among what the
  other arguments loaded, with their `mode` and `mode_basis` columns; `query.mode_counts(root, rows)` counts them.
  A mode opens nothing by itself: a cautioned zone still needs `include_cautioned=True`, a model map
  `include_model_maps=True`, a letter drawn off the ink map `max_ink_beyond_map=None`, and `modes=["junk"]` with
  nothing else returns no row. Without `modes` a load gives what it gave before, but for the letters measured off the
  ink map.

## Direction and depth

`normals_zyx` is `normalize(∂P/∂row × ∂P/∂col)` on the surface grid, with P = (z, y, x) in level-0 voxels. This is the
normal of Volume Cartographer's renderer (`vc_render_tifxyz`, without `--flip-normals`).

**Importing a surface.** A row's points lie on the surface its annotation was drawn on, as the source gives it: 2D
labels are lifted on the canvas's mesh, scribbles and labels published as points stay where they were drawn, and
labels drawn on a fine scan are carried to the prize scan by the team's registration (`transform` per zone). No
surface is moved toward a face of the sheet and no surface's normal is turned; the files that have no surface
(scribbles drawn in a volume, labels published as points) carry normals measured on the CT and turned into the roll
(`normals_source` per file). Whether the source itself snapped its surface is `surface_snapped` per zone, where the
source says so. What a snap would compute is published instead:
`written_side` is the sign that turns `normals_zyx` toward the written face (multiply by it; null where undecided),
and the distance from the surface to the written face is measured on the CT, per point in `geometry/` and per line of
cells in `geometry/face_offset.tif` on the 2D shelf (section « Sheet geometry »).

**Where the mesh is damaged.** A lifted point takes the mix of the normals of its mesh cell's four corners. A corner
that rests on a missing vertex, or on a place where the mesh folds onto itself (its two tangents within about 6° of
parallel), has a normal with no relation to the sheet, and turns the mix in proportion to its weight. A point is flagged
when such corners weigh more than 2 % in its mix and its normal lies more than 10° from the mix of its cell's sound
corners, or when its normal is not a unit vector. The place of a flagged point is right; only its direction is not the
surface's. In a person's file every row and every point is kept: a flagged point takes the mix of its cell's sound
corners, or else the normal of the nearest sound point of its row, and the written side and the per-point measures of
the file are made again with it. In a model map the row that holds a flagged point is left out whole, with its scores
and its measures (the written face of a row is read once on all its points), and so is a row that holds a point where
the map makes no prediction (score 0). On a canvas's lattice (`geometry/` on the 2D shelf) a cell beside such a corner
takes the mix of its sound corners. The note of each version in `versions.json` gives the counts for its file.

**Written side**, per file in the catalogue (`written_side`): +1 when the written face lies along `normals_zyx`, −1
when it lies against it, null when undecided. A Herculaneum roll was rolled with its writing inside, so the written
face of every winding faces the scroll's axis. The sources that name the written face say so: Volume Cartographer's
renderer and the PHerc. 0306B pipeline. The library measures the side per canvas, on the coarsest level of the masked
scan (32 voxels a side), in two ways:
- exit distance (main measure): from each point, march along +normal and −normal until the outside of the roll (the
  scan's zeros, with the air between windings and in the core counted as inside). The outer face of a winding is the
  short way out, so the normal points into the roll when the outside is reached sooner against it. This holds on
  flattened and crumpled rolls. A point votes if its normal is mostly horizontal and the two distances differ by more
  than two coarse voxels;
- centroid axis: the centre of the papyrus mass at each height; a point votes if its normal lies clearly along the
  direction of the axis (|cos| ≥ 0.3). On a flattened scroll the axis can lie in the plane of the sheet, and this
  measure then abstains;
- each measure gives +1 when at least 75 % of the voting points have their normal pointing into the roll, −1 at most
  25 %, else no decision; it abstains when fewer than half of the points whose normal can be used vote (a mostly
  horizontal normal for the exit distance, a normal with a horizontal part for the axis). Where both decide, they agree on every
  canvas of this release. Per file, `written_side_detail.toward_axis_voters` gives the share of points that can vote
  on the axis, and `axis_basis` says why the axis measure abstains where it does.

Where a source states its side (Studio's `normal_sign`, the HercUeNet list of reversed meshes, the PHerc. 0306B
renders, de Meij et al.'s outer face), the measure and the statement are compared. <!-- SIDECHECK -->Of the 1583 canvases with both, 1566 agree.<!-- /SIDECHECK -->
Where they conflict, the side is taken from where the text appears: Studio chose each canvas's side by running an ink
model both ways and keeping, at labelling, the way the text shows, so its side is kept; on de Meij et al.'s surface
the CT itself shows the letters on the measured side, against the depth where their reader's prediction is
brightest; on the two PHerc. 0358 canvases of zones `tschudi_pherc0358_h87` and `_h91`, their author settled the side
on CT cuts, and it is kept.
Both values stay in `written_side_detail`. Where the measure does not decide, the source's statement is
used and the basis says so. The side is never set per source:
the meshes of a single source can face either way.

**Per point** (`written_side/<path>.side.parquet`, one row per row of the file, in the same order, with its
`scribble_id`; empty lists on a row without normals): `exit_vote` gives the exit-distance vote of each point (+1, −1, or 0 when it does not vote), and
`local_written_side` pools the votes of the same row within 64 voxels (about 0.6 mm): ±1 when at least 75 % of at
least 5 voters agree, else 0. Two rows are never pooled. A sheet that folds inside a canvas keeps a side on each limb.
The file's `written_side` is the summary, and `written_side_detail.per_point` gives the shares. On the six canvases where Studio's side and the measure
conflict, the local side disagrees with Studio over the whole canvas (0 to 9 % of the decided points agree): these
are not folds. Where the ink depth decides (three of the six), it lies on Studio's side.

At 8.64 µm a sheet is 5 to 6 voxels thick and the ink's excess grey spreads across it: pooled over many canvases it
lies about 1.5 voxels further toward the written side, but it does not decide one canvas.

**Ink depth.** `ink_depth_vx` is measured on the CT as follows:
- for each plane from −6 to +6 voxels along the normal, take the grey under the annotated ink minus the grey of the
  blank around it;
- keep a plane only if it stands out by 3 grey levels, is not at the window's edge, and is at least 1.5 times the
  largest opposite difference;
- otherwise the value is null.

It is a measurement to look at, not a correction. On each canvas of the viewer, the row of depths marks the plane where
the ink stands out most. Per file,
`ink_depth_on_written_side` says whether the measured depth lies on the written side, or within a voxel of the
surface. <!-- DEPTHCHECK -->In this release, 156 files agree and 69 disagree (1744 have no depth or no side).<!-- /DEPTHCHECK --> Where they disagree, the grey of the blank depends on where it sits
on the sheet more than the ink does: trust the written side, not the depth.

## Sheet geometry (`geometry/`)

At every point of every row that has normals, the CT is read along the row's normal from −20 to +20 voxels (rows
without normals have no geometry points). From that profile the
library gives, in level-0 voxels (`plus` = along `normals_zyx`, `minus` = against it):
- the two faces of the annotated sheet and its thickness;
- the near face of the neighbouring sheet on each side, and the air gap between them;
- whether that side is packed (no air), with the contrast of the boundary;
- the pitch to the next sheet.

The faces are not a written-side cue: a traced surface often runs inside the sheet, and on ink points the nearer face
is `plus` about as often as `minus`. Use `written_side`.

These fields come from `geometry/<same path>.geometry.parquet`, keyed by `row` and `point` (with `scribble_id` and
`label`). A summary per file (points per class, share of the written face measured on the CT, what lies against the
ink and behind the sheet) sits in the catalogue under `sheet_geometry`; the summary of an earlier sampled measure, made
before junction stubs were removed, is kept beside it under `sheet_geometry.sampled`. A field the profile does not show
is NaN, never guessed.

**The written face, one per stroke.** The points of one row lie on one sheet, about 3 voxels apart with parallel
normals, so the written face of that sheet cannot jump from one point to the next. Read on one CT line, the edge of a
sheet jitters with the grain, or catches a neighbouring sheet that crosses the cut. The written face is therefore read on
the whole row at once: the edge strength (bright papyrus to dark, toward the written side) is averaged over 5 points
along the row, and one continuous path is drawn through it, moving at most 1 voxel in depth per 3 voxels along the row,
within −4 to +6 voxels of the trace toward the written side (about one sheet's thickness: farther, the path would climb
onto the next sheet) and never across an air gap into another sheet. A row is cut wherever two consecutive points lie
more than 6 voxels apart, and nothing is averaged or followed across the cut; a row of several pieces then takes, at
each point, the median face of its measured points within 7.5 voxels. The face is kept where its edge, averaged over
15 points of the path, reaches 25 grey levels per voxel (packed papyrus with no air gives about 18, a papyrus-to-air edge
38 to 42) and is at least twice the edge the same search finds once each profile is shifted along its normal by a random
amount (8 fixed draws, averaged; each profile keeps its grain, the sheet no longer lies at one depth along the row).
Elsewhere, in packed papyrus where no edge shows, the face is the trace itself: the annotator's trace is then the best
knowledge of where the sheet is. The back face is sought 2 to 10 voxels behind the written one and kept where its edge
reaches half the written edge; where the sheet is pressed against the next one behind, no edge shows and the back face
and the thickness are NaN.

| Field | Meaning |
| :--- | :--- |
| `face_offset` | the written face, in voxels along `normals_zyx`; 0 (the trace) where `face_basis` is 0; never NaN |
| `face_basis` | 1 the face is measured on the stroke, 0 it is the trace |
| `face_back_offset`, `face_thickness` | the back face and the sheet's thickness; NaN where `face_basis` is 0 |
| `face_contrast` | the edge strength over the shifted-profile reference; the face is kept from 2 |

Use `face_offset` for the depth of the ink. The per-point fields below are the raw measure behind it.

**In the written frame.** Each point takes the written side of its row where the local vote decides, else the
file's; where the catalogue keeps the source's side against the measure, every point takes the file's side. The same
file then gives:

| Field | Meaning |
| :--- | :--- |
| `written_face`, `back_face` | the two faces of the annotated sheet, the written one first |
| `thickness` | \|`written_face` − `back_face`\| |
| `sheet_distance` | voxels from the traced surface to the sheet's papyrus (0: the surface lies inside it) |
| `annotated_sheet` | 1 when that distance is at most 3 voxels |
| `ambiguous_sheet` | 1 when the surface runs outside the sheet and another sheet's face lies within 4 voxels of it: which of the two was annotated is not settled |
| `steady` | 1 when the written face agrees with the 9 points around it on the row: within 1.5 voxels of their median, a median absolute deviation of at most 1 voxel, and at least 2/3 of the points within that tolerance |
| `written_gap` | samples below the air level (grey 70) between the written face and the next sheet |
| `written_contrast` | the contrast of that boundary, 1 − minimum / lower peak |
| `written_air_seen` | 1 when air shows within 3 voxels past the written face, before any neighbouring sheet |
| `packed_behind` | 1 when no air separates the sheet from the next one behind the writing |
| `nearest_neighbour_face` | voxels from the traced surface to the nearest face of another sheet |
| `merged_suspect` | 1 when the sheet is thicker than 1.6 × the file's median: possibly two sheets measured as one |
| `packing` | what lies against the written face: 0 undecided, 1 air, 2 packed |

Read `written_face` only where `annotated_sheet == 1` and `ambiguous_sheet == 0`; for the ink's depth, prefer
`face_offset`.

**Air, packed or undecided.** What lies against the written face decides how the ink sits: on a face open to air, or
pressed against the next sheet. A point is
- packed when no sample below the air level separates the written face from the next sheet and no air shows against
  the face;
- air when air shows against the face, the point's face lies within 1.5 voxels of its stroke's measured face, and
  either at least 3 samples of air (about 28 µm) separate it from the next sheet or no other sheet lies within the
  profile;
- undecided otherwise: a gap of 1 or 2 samples, or a measure that does not hold (side unknown, face not seen,
  `annotated_sheet` 0, `ambiguous_sheet` 1).

The sheet's thickness is not a condition: it is read on the back of the sheet, which says nothing of what lies against
the written face (`merged_suspect` reports a thick sheet). A point then keeps its class only where, among the decided
points of the 9 around it on its row (3 × 3 cells in 2D), at least 3 are decided and 2/3 hold it; undecided points do
not vote. A packed contact is a patch, not a point. Per row, `geometry/<same path>.packing.parquet` gives one class when
it holds at least 75 % of the row's points, at least 5 of them are decided and the row spans 10 voxels or more, else
undecided, with the share of each class: a long stroke can cross both air and a pack.

By scroll, on the ink points (face measured: read on the stroke, else the trace; against the ink: what lies against
the written face; behind the sheet: air or a neighbouring sheet behind it):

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

The cut points are fixed and stated here; `written_gap` and `written_contrast` are published so that another cut can
be drawn. Limits:
- the gap count rises smoothly from 0 with the depth of the dip between two sheets, with no break: "packed" means the
  smoothed CT stays above the air level between them;
- the rules that set aside ambiguous points remove packed contacts more often than air, so the packed share is a
  lower bound;
- the air and papyrus levels are set per scan from its grey levels along the labels' normals (catalogue `volumes`,
  `ct_thresholds`): grey 70 and 90 on the 8.64 um and 9.36 um prize scans and on PHerc. 0172 and 0842, 60 and 80 on the two
  2.40 um scans;
- a 2D canvas whose file has no written side has no written-frame raster.

## 2D shelf (`2d/`)

`2d/<shelf>/<scroll>/<zone>/<canvas>/` holds:
- `ink.png` (the paint as the source gives it, at its full width: 0.45 mm for the letters drawn as pen strokes) and `vouched.png`;
- `untaught_wide.png` (paint wider than 2.2 brush widths, which no row teaches);
- `taught_ink_points.png` and `taught_blank_points.png` (where the 3D rows lie on the canvas; for
  drawn strokes the ink points are the centre line of each stroke);
- `assumed.png` where the source paints uncertain ink;
- `surface/`, the tifxyz mesh;
- `prize_3d.png` on a Grand Prize scroll: the pixels a 3D-prize selection may take (see the 3D Ink Detection Prize);
- `record.json`: the measured pixel size, the check that every 3D point lies on its surface and on its label, and the
  sha256 of every file the 2D build wrote (`geometry/` has its own `lattice.json`);
- `geometry/`, the sheet geometry on the canvas lattice, cell (i, j) = canvas pixel (4 i + 2, 4 j + 2): `packing.png`
  (0 undecided, 1 air, 2 packed, 255 not measured), `steady.png` and `annotated_sheet.png` (1 yes, 0 no, 255 not
  measured), float32 rasters `written_face.tif`, `back_face.tif`, `thickness.tif`, `sheet_distance.tif`,
  `packed_behind.tif`, `written_gap.tif`, `written_contrast.tif` (NaN where not measured), the written face per line of
  cells (each lattice row read as one stroke) `face_offset.tif`, `face_back_offset.tif`, `face_thickness.tif` and
  `face_basis.png` (1 measured, 0 the trace, 255 not measured), and `lattice.json` with the written side used and the
  ink and blank area of each class in mm².

## Letters (`letters/`)

Every letter a published reading names, or a person accepted by eye, on a canvas of the library, one row per sign, in
`letters/3d/<shelf>/<scroll>/<zone>/<canvas>.letters.parquet`: <!-- LETTERS -->3055 letters placed or accepted by a person on 18 scrolls (PHerc. 0125 171, 0139 91, 0172 1038, 0211 13, 0257 114, 0306B 21, 0343 403, 0358 11, 0814 78, 0826 47, 0841 390, 0842 422, 0846A 20, 0846B 160, 1203 30, 1218 14, 1447 21, 1545 11; 2212 of them proposed by AI models and accepted by eye, PHerc. 0125, PHerc. 0139, PHerc. 0172, PHerc. 0343, PHerc. 0826, PHerc. 0842, PHerc. 1203, PHerc. 1447), all 24 Greek letters, 2901 allowed for the 3D Ink Prize; plus 519 AI-placed letters on one scroll (PHerc. 1667 519; 494 different letters, a letter that two segments show has one row on each; all 24 Greek letters together, loaded only with `include_ai_placed=True`).<!-- /LETTERS -->

- `letter`: the reading kept first, as a Greek capital (accents removed, lunate and final sigma as Σ); one row is one
  letter: a source box that covers two letters is left out, and the zone's notes say so (box 8 of PHerc. 0358 X5c
  covers Α then Ι). `candidates`: every letter the reader allows for that sign. `raw_reading`: the
  sign as published, underdot kept; `certainty` (`sure`, `uncertain`) and `certainty_raw` (the source's own word).
- `box_yx`: the box on the canvas, `[y0, x0, y1, x1]` in canvas pixels (end excluded), the frame of `2d/` (or, on a
  model-map zone with no `2d/` folder, full-resolution pixels of the ink map stated in `note`);
  `pixel_um` and `size_mm`; `prize_3d`, `z_min`, `z_max` from the surface under the box.
- `line`, `position_in_line`, `source_sign_id`, `context` (the line or word as published), `read_by`, `read_date`,
  `source_url`, `licence`, `note`.
- `ink_beyond_map_share` is added by `query.letters` (it is not in the letters files): where the contribution was
  measured against its ink map, the share of the letter's drawn ink where the map shows none (empty where nothing was
  measured; « Trust modes »). `certainty` is the author's word on the reading, the share says where his drawing lies;
  `query.letters(root, max_ink_beyond_map=0.2)` leaves out the letters measured above it.
- `box_origin` says who drew the box: `published` (the reader's own box), `published_box_linked_to_announcement`
  (the author's numbered box, named by the organisers' announcement), `published_column` (the library's tight box
  around the author's tracing, inside the published letter column), `placed_from_published_figure` (the library's box,
  placed after a published figure: a word frame cut at the ink gaps, the union of two published boxes, a letter
  drawn on the canvas, or the ink of the map under a letter of a reading typed below the image),
  `proposed_by_ai_accepted_by_eye` (box and letter proposed by AI models on an ink map, then accepted one by one by eye
  by the person `read_by` names, who is not a papyrologist: PHerc. 1447, on Forrest's unwrap and ink maps, and the seven `tschudi_*_letters` zones of
  PHerc. 0125, 0139, 0172, 0343, 0826, 0842 and 1203), and
  `placed_by_ai_from_edition` (boxes placed by AI agents on an ink map from a published edition, without papyrologist
  review of the boxes: left out by `query.letters` unless `include_ai_placed=True` is passed, and shown behind the
  viewer's `AI-placed` filter); `box_placed_by` names who placed it.

```python
from herculabel import query
query.letters(root, letter="ε")                                   # by the reading kept first (AI-placed boxes left out)
query.letters(root, letter="ε", include_alternatives=True)        # or any letter the reader allows
query.letters(root, published_boxes_only=True)                    # boxes drawn by their author only
query.letters(root, include_ai_placed=True)                       # also AI-placed boxes (e.g. PHerc. 1667, nerln)
```

The AI-placed boxes come from [nerln/pherc1667-letters](https://github.com/nerln/pherc1667-letters) (version 1.4), on the
segments of PHerc. 1667: the letters of the published reading (Angelotti et al. 2026,
[arXiv 2606.29085](https://arxiv.org/abs/2606.29085)), boxed on the team's ink maps by AI agents that knew the text. No
papyrologist checked a box. The library holds the rows their author gives as certain in the edition, clear on the map
and not contradicted by a second segment; the whole set is in that repository. A letter that two segments show has one
row on each, under one `source_sign_id`: both belong on the same side of a train / validation split. The box is in
pixels of the map that `note` names, which is not a canvas of `2d/`; `note` also gives the box centre in the scan
(x, y, z, not the z, y, x of `points_zyx`), and `z_min`, `z_max` the height of the surface under the box. `certainty`
is the edition's word on the reading (every row held is `sure` there), not a check of the box. Boxes and positions:
MIT (nerln); the reading and the maps: CC BY-NC 4.0.

Their letters files are filed in the zone of the maps (`letters/3d/2.40um/PHerc1667/team_2um_map_pherc1667/`), which
the documented download leaves out with the model maps; `catalogue.json` names them under `ai_placed_letters`. One
line fetches them, and
`query.letters(root, include_ai_placed=True)` refuses a copy of the data without them, with that line:

```bash
huggingface-cli download Dreamskid/herculabels --repo-type dataset --local-dir herculabels_data --include "letters/*"
```

A box shows where the letter is read; it is not a stroke label. The ink under it is the canvas's own (`2d/`, `3d/`):
on Erwin Nieuwlaar's PHerc. 0343 canvas the hand strokes do not draw γ and ι, and the note of each such row says so.

The viewer shows each letter three ways: the CT at the written face, the library's ink over it, and the
ink map of the author of the label or of its surface, shown as a picture: the map the letter was read on where the source publishes it
(PHerc. 0211, 0257, 0846B, 0358, 1218, 1447, The Garden Variety's PHerc. 1545, David de Meij's PHerc. 0306B canvases, the
seven `tschudi_*_letters` zones and `pherc0841_community_hand`); on
David de Meij's PHerc. 0257 canvases a comparison map he chose, not always the map he drew on; on Warner-Bodill's PHerc. 0306B their « TRACE v3B x A » product map; on Erwin Nieuwlaar's PHerc. 0343 canvas the
four-model ensemble of his figure, recovered from its overlay; on PHerc. 0846A the Chens' product
composite of four models, published on their sheet PRIZESHEET_11_16 and carried through 3D onto the labelled sheet
PRIZESHEET_11_19. For the AI-placed boxes of PHerc. 1667 the map is the team's ink map they were placed on, and the ink
drawn over the CT is that map at 128 or more.

<!-- INKMAPS -->Every canvas in the viewer carries an ink map (1879 of 1879), shown as a picture (a zone whose ink was taken from a map, or tightened onto one, says so in its note): 1650 published by the author of the label or of its surface (197 on the 8.64 um scans and 462 on the 9.36 um scans, 972 on the 7.91 um scans of PHerc. 0172 and PHerc. 0842, plus 19 official 2.40 um canonical maps of PHerc. 1667 and PHerc. Paris 4 from the Vesuvius Challenge open-data bucket), 2 Vesuvius Challenge team ink maps on PHerc. 0172 (`timesformer_scroll5_november19`, CC BY-NC 4.0, published on the same segments), and 227 preview readings rendered for the viewer and named as such above the picture and in its details: a Vesuvius Studio reading (`studio_softloss`, Priyank Aranke; weights and maps CC BY-NC 4.0) on 36 canvases, and a Reader V4 reading (`domenicor046/reader-v4`, MIT) on 191 canvases (7 hand-labelled canvases plus all 184 `studio_*` patches).<!-- /INKMAPS --> A reader takes the CT planes in one order or
the other; the order shown is the one where the annotated strokes stand out most from the blank beside them
(`reading_source`, `reading_order` and `reading_contrast` in the canvas's `canvas.json` under `pictures/`).

## Versions

Every annotation (one source canvas or file) keeps a fixed id, its canvas name (the stem of its `3d/` file; the zone id
where several files share a stem, as the team's `labels.parquet`), and a version number. The version goes up by one
whenever anything about the annotation changes: the author's drawing is corrected (`drawing`), its sheet geometry is
measured again (`geometry`), or what is stated about where it comes from is corrected (`provenance`: category,
authors, the 3D-prize evidence). Nothing is deleted when an annotation changes: a file replaced by a new version moves to
`versions/<id>/v<n>/`, and `versions.json` lists, per annotation and per version, the date, who made the change, the
repository commit of the code, what changed and the files that version reads (with sha256; for a 2D canvas folder,
the sha256 of its `ink.png` and `vouched.png`; `canvas_geometry` names the folder of the canvas's measured rasters,
an earlier version's under `versions/<id>/v<n>/`). The
library as first published is version 1 of every annotation; `geometry_versions` in `versions.json` says which measure
each `geometry_version` is.

An author who redraws an annotation on another canvas gives its files another name: it is still the next version of
the same annotation, the catalogue's entry of the new file names it (`"annotation": <id>`), and the files of the
version before move under `versions/` like any replaced file.

An annotation withdrawn from the library leaves whole: its files, its earlier versions and its entry in
`versions.json`. The note of its zone names it and says why. Withdrawn so far: model maps, named segment
by segment in the notes of the `team_2um_map_*` zones: the maps of segments drawn far coarser than the scale the
model was trained at (clouds, no stroke), and the maps on which no row of letters can be followed. Every model map was
looked at whole for that, 20 pixels to the millimetre; a map of scattered dots or of clouds is not an annotation.
One hand-label zone of PHerc. 1545 by Yohann Tschudi, H78, was withdrawn whole on 2026-12-29: compared with a surface
retraced after Forrest's unwrap of the scroll (`max-unroll-20261228`), 12 of its 18 ink rows lie 8 voxels or more away.
Zone H127, withdrawn the same day, is back without the labels beside the fold of its page, where the surface cuts
through layers; the note of the zone says where the surface is not on one sheet.

The documented downloads leave `versions/` out (`--exclude "versions/*"` of `huggingface-cli download`,
`ignore_patterns=["versions/*"]` of `snapshot_download`): a copy of the data holds the latest version of every
annotation, and nothing twice. `--include "versions/<id>/*"` fetches the earlier versions of one annotation; a load
pinned on a version that is not there says so, with that command.

Loaded rows carry `annotation`, `annotation_version` and `geometry_version`. A load reads the latest version of each
annotation unless a version is pinned:

```python
rows = query.load(root, versions={"chen-20250628074500": 2})   # that annotation at v2, the latest elsewhere
query.versions_read(rows)                                        # {annotation: version}: what a training records
```

`python -m herculabel.versions check ROOT` reports any file changed without a new version. The library states facts
about each annotation; it holds no verdict on its strokes (a curated set built on it keeps its own).

## Use

```bash
pip install huggingface_hub pyarrow numpy
python examples/prize_rows_for_stos.py PHerc0814 labels_0814.parquet
```

```python
from herculabel import query
rows = query.load(root, scroll="PHerc0814", prize_3d=True, exclude_held_out=True)
query.to_stos(rows, "labels_0814.parquet")      # stos schema; every label stos reads
```

The same papyrus is often annotated by several sources (each file lists its `overlaps` in the catalogue). To keep one
annotation per place, `query.load(..., one_per_place=True)` takes the sources in order: the zones named in `prefer`
first, then ink drawn on a fine scan, drawn by hand, read letters, painted with a model's help, proposed by AI models and accepted by eye, winners' maps, labels
placed by a program. A row is dropped when more than half of its points lie near a point of a source already kept on
the same scroll, "near" measured on the sheet: within 2.5 voxels along the normal (the next sheet, 5 to 6 voxels away,
is another place) and 14 voxels along the sheet (`across_vx`, `near_vx` of `query.one_per_place`). Rows of one source
never remove each other, with one exception taken first: two files of a model-map zone that trace the same sheet
(`query.one_per_sheet`, under « On one sheet twice » above).

```python
rows = query.load(root, scroll="PHerc0009B", one_per_place=True, prefer=["studio_pherc0009b"])
```

**Sheet geometry with the rows.** Every loaded row carries `source_file` and `source_row`, the keys of the per-point
sidecars.
`query.with_geometry` joins `geometry/<path>.geometry.parquet` to them, one list per point:

```python
rows = query.with_geometry(root, query.load(root, scroll="PHerc0814", prize_3d=True),
                           columns=["face_offset", "face_basis", "packing"])
# the written face: points_zyx + face_offset * normals_zyx (face_offset is 0, the trace, where face_basis is 0)
```

**Model maps.** Asked for explicitly, one scroll at a time, with the map's own score of every point when wanted:

```python
maps = query.load(root, series="fine_2.4um", zones=["team_2um_map_pherc1667"])    # the zone named: its maps only
maps = query.with_scores(root, maps)            # adds `score`: the map's 0-255 value at every point
maps = query.load(root, zones=["team_2um_map_pherc0814"])      # a scroll of the prize scans: no series to name
maps = query.load(root, zones=["team_2um_map_pherc0139"], one_per_place=True)   # a sheet traced twice: one label per place
```

**Trust modes.** Who stands behind each row, and a load by mode:

```python
rows = query.with_mode(root, query.load(root, scroll="PHerc0814"))        # adds `mode` and `mode_basis`
query.mode_counts(root, rows)                   # {"sure_human": ..., "sure_model": ..., "not_sure": ..., "junk": ...}
maps = query.load(root, series="fine_2.4um", zones=["team_2um_map_pherc1667"], modes=["sure_model"])
# the rows of the PHerc. 1667 model maps that a person's labels of the same segment confirm
```

**Roll depth.** Where a row sits between the roll's axis and its outer outline, to sort or cut the labels of a scroll
from the core outwards:

```python
rows = query.with_roll_depth(root, query.load(root, scroll="PHerc0841"))   # adds `roll_depth`: 0 at the axis, 1 on the outline
inner = rows.filter(pc.less(rows["roll_depth"], 0.3))                      # pyarrow.compute as pc
```

`roll_depth` is the distance of a point to the roll's axis over the distance from the axis to the roll's outer outline
in the same direction, as the median over the points of the row. It is read on the coarse scan of the atlas
(`atlas/<scroll>.meta.json`: the axis, and the outline at some heights), with no model. A roll crushed evenly keeps
the value; a roll crushed unevenly spreads one winding over a range of values. It is a coarse stand-in for the winding
number and counts no winding. The viewer reads the same measure on the coarse points of the atlas, capped at 100 %:
in its Explore tab a bar from the core to the edge peels the roll and the « Info » of the selected file gives its
place; on a scroll's page of the Collection, « Sort core → edge » orders the canvases in four quarters, from the core
to the edge.

- Against the winding numbers written in file names (the median over each file's rows of `roll_depth`, Spearman rank
  correlation, every letter loaded: `max_ink_beyond_map=None`): on PHerc. 0841, 0.98 over the 57 files of `watsonbrown_inkr_pherc0841` and 0.91 over 56 windings of
  `studio_pherc0841`; on PHerc. 0814, 0.97 over the 44 files of `watsonbrown_inkr_pherc0814` and 0.90 over 57 windings
  of `studio_pherc0814`. Where each file spans a large part of the radius the order of files means little: 0.30 over
  the 5 numbered sheets of `organisers_pherc0139`.
- Null for a row without points, for a scroll the atlas does not describe, for rows lying in another scan of the
  scroll than the one its atlas was cut from, and at a height where the outline does not hold the roll's axis (one
  height of PHerc. 1447, where no row lies today). A `UserWarning` names those scrolls and counts those rows.
- A row outside the nearest outline reads above 1: the outline is a 36-sided simplification, the outermost sheets lie
  on it, and it shrinks at the ends of a scan. Hand labels stay within 1.14 on the four scrolls measured (PHerc. 0139,
  0814, 0841, 1667: 9 rows of 63,451 above 1 on PHerc. 0841, 27 of 45,532 on PHerc. 0814, every letter loaded with
  `max_ink_beyond_map=None`). With the model maps, 0.4 % of the 641,496 rows of PHerc. 0139
  and 5 % of the 511,492 rows of PHerc. 1667 read above 1, up to 3.2 at the top of the PHerc. 1667 scan.
- Cost: about two million points a second on a laptop (17 s for the 32.7 million points of PHerc. 1667 with its model
  maps), about 0.3 GB above the loaded table.
- The measure is made in level-0 voxels of the original scans: `with_roll_depth` comes before `query.rescale`, and
  before the rows are moved onto the `vctomo-pag1000` scans (`vctomo.to_vctomo` keeps the column); a table already
  rescaled or moved raises `ValueError`.

**Reconstructed scans (`vctomo-pag1000`, 2026-12-23).** On 2026-12-23 the Vesuvius Challenge published new
`vctomo-pag1000` reconstructions (Zarr v3, `0/zarr.json`) for 19 scans. HercuLabels moves the annotations of eight
scrolls onto them (`PHerc0009B`, `PHerc0139`, `PHerc0211`, `PHerc0343`, `PHerc0343P`, `PHerc0358`, `PHerc0814`,
`PHerc1447`); PHerc. 0125, 0257, 1203 and 1218 have such a scan too, and their annotations are not moved in this release; the other
scrolls in the library have none. Original files on disk remain unchanged on their native prize
scans. Passing `volume="vctomo"` to `query.load` (or calling `herculabel.vctomo.to_vctomo` / `from_vctomo`) moves
`points_zyx` and `normals_zyx` on the fly using the whole model of HARMOS,
[AndreasHad04/vctomo-align](https://github.com/AndreasHad04/vctomo-align) (MIT licence, commit `ab5b5635`, the files of
2026-12-25), not its matrix alone:

```python
from herculabel import query, vctomo

rows = query.load(root, scroll="PHerc0814", prize_3d=True, volume="vctomo")
# `volume` carries the vctomo scan id (20261223201937); `source_volume` records the original scan (20250804134230)
back = vctomo.from_vctomo(rows)                 # round-trip back to the original scan (within 0.001 vx per axis)
```

- Requesting an explicit `scroll`, `zones` or `series` without a `vctomo-pag1000` scan, or a table whose row `volume`
  does not match the transform's exact starting scan, raises `ValueError`; no row is silently dropped. Calling
  `query.load(root, volume="vctomo")` without `scroll` or `zones` loads the 8 supported scrolls and emits a
  `UserWarning` listing the omitted scrolls.
- On Grand Prize scrolls (`PHerc0211`, `PHerc0358`, `PHerc1447`), `prize_3d` enforces **both** the official reserved
  top-third guard on the original prize scan and the reserved top-third guard on the new `vctomo-pag1000` volume
  (with the 512-voxel margin on each); a row is `prize_3d=True` only if it passes both.
- Rows moved with an earlier release (the files of 2026-12-24) lie 0.13 to 0.29 voxel away in the median, by scroll,
  up to 1.5 voxels: load them again from the original files. `from_vctomo` refuses a table that says it was moved with
  other transforms. The commit used is in the table's metadata (`herculabel_vctomo_commit`).
- Normals are transported by the inverse-transpose of the linear part of the source's matrix and re-normalised to unit
  length. Against the full local slope of the move (one annotated point in 50) this leaves out 0.02 to 0.06 deg in the
  median, by scroll, 0.74 deg at most at the 99th percentile, and up to 2.8 deg near the scroll axis on PHerc. 0343P.
  Sheet geometry (`with_geometry`) and `ink_depth_vx` remain the original-scan measurements.
- Check on the CT: at 30 annotated places per scroll a block of 64 voxels of the original scan is searched in the
  `vctomo-pag1000` scan, with the search of the source's own test (`program/match.py`), and compared with where the
  transform puts it (237 of the 240 places could be measured):

| Scroll | Old scan -> `vctomo-pag1000` scan | Unmoved median | Residual median | p90 | Worst | Across-sheet median (worst) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| PHerc. 0009B | `20250521125136` -> `20261223152530` | 15.3 vx | 0.07 vx | 0.28 vx | 1.11 vx | 0.02 vx (0.84 vx) |
| PHerc. 0139 | `20250728140407` -> `20261223220525` | 11.4 vx | 0.08 vx | 0.49 vx | 0.63 vx | 0.03 vx (0.53 vx) |
| PHerc. 0211 | `20250821151803` -> `20261223201402` | 22.3 vx | 0.06 vx | 0.10 vx | 0.12 vx | 0.04 vx (0.09 vx) |
| PHerc. 0343 | `20250521140437` -> `20261223155043` | 21.4 vx | 0.18 vx | 0.25 vx | 0.58 vx | 0.04 vx (0.15 vx) |
| PHerc. 0343P | `20250521134555` -> `20261223151716` | 6.9 vx | 0.12 vx | 0.27 vx | 0.48 vx | 0.06 vx (0.18 vx) |
| PHerc. 0358 | `20250821151737` -> `20261223203033` | 11.0 vx | 0.20 vx | 0.48 vx | 0.72 vx | 0.11 vx (0.27 vx) |
| PHerc. 0814 | `20250804134230` -> `20261223201937` | 39.6 vx | 0.07 vx | 0.11 vx | 0.18 vx | 0.03 vx (0.13 vx) |
| PHerc. 1447 | `20250521151220` -> `20261223155235` | 33.3 vx | 0.13 vx | 0.21 vx | 0.26 vx | 0.06 vx (0.19 vx) |

*(Voxels of 8.64 or 9.36 µm. Over the 237 places the median residual is 0.11 voxel, where the files of 2026-12-24 leave
0.23 by the same search. A second look without any search: the two scans laid over each other as each set of files says,
blocks of 40 voxels; the files of 2026-12-25 match better at 211 of the 240 places. On `PHerc0211`, the current
annotation lies in z = 7595–9285 and straddles none of the three missing slices at 4994, 9988 and 14982.)*

**Density.** Sources are drawn at different densities, and a loss summed per point weights them by it: the 3D scribbles
seeded on a 2.4 µm scan keep about five points per voxel of path, the grown scribbles fill the width of the stroke, and
the converted 2D canvases keep one point about every 3 voxels along each stroke's centre line, with blank lines every
0.25 mm. <!-- DENSITY -->In this release, on the prize scans, one file (`stos_pherc0139`) holds 29 % of the ink points allowed for the 3D prize and the three Studio zones 33 %; on the 2.40 um shelf, `stos_2um_pherc1667` holds 2.44 million ink points, 91 % of that shelf's (model maps apart).<!-- /DENSITY --> `ink_point_spacing_vx` in `catalogue.json` (per file: the median distance between
consecutive ink points of a row, steps over 6 voxels left out) gives the factor to weight by.

## Contributing

Without code, one short form is enough: [add read Greek letters](https://github.com/dreamskid/herculabels/issues/new?template=add-letters.yml),
[add ink labels](https://github.com/dreamskid/herculabels/issues/new?template=add-labels.yml) or
[report a mistake](https://github.com/dreamskid/herculabels/issues/new?template=report-mistake.yml); the library converts,
places and credits. With code, letters read on a canvas become rows with `python -m herculabel.contribute --letters`.

New annotations, ink or blank, are welcome; each accepted one is a new revision of the dataset. A 2D canvas drawn on a
segment becomes rows with `python -m herculabel.canvas` and viewer pages with `python -m herculabel.picture`, the very
converter and pictures of the library; `python -m herculabel.contribute` applies the library's checks and the 3D prize
rule before a pull request. A pull request that comes with its ink map is measured letter by letter when it enters:
a whole letter drawn off the map enters marked `not_sure` and loads only when asked for; see « What happens to a pull
request » in [CONTRIBUTING.md](CONTRIBUTING.md).

## Sources and credits

Each zone names its authors, licence and links in the catalogue. Where a newer version of a source was published,
the library holds the newer version and records the commit.

The `vctomo-pag1000` coordinate transforms (`herculabel/vctomo.py`, `herculabel/vctomo_transforms.json`) are adapted
from [AndreasHad04/vctomo-align](https://github.com/AndreasHad04/vctomo-align) by Andreas Hadjinicolaou (MIT licence,
HARMOS, commit `ab5b5635fa570e5dbc02ca770ab1e6426f717f1e`).

## How this work was done

The code was written with the assistance of a language model (Claude, Anthropic) under the author's direction. Every
step was developed test-first and checked by independent review passes. The author reviewed the pictures, takes
responsibility for the content and approved the release.

## Licence

Code: MIT ([LICENSE](LICENSE)). Data: CC BY-NC 4.0 ([LICENSE-DATA.md](LICENSE-DATA.md)), as the scans and most sources
are. Each zone's own licence is in the catalogue.
