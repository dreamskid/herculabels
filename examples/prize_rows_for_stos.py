"""Example: the rows of one scroll allowed for the 3D Ink Detection Prize, as a stos label file.

    pip install huggingface_hub pyarrow numpy
    python examples/prize_rows_for_stos.py PHerc0814 labels_0814.parquet

Then train the team's 3D baseline on them (any other trainer reads the same rows):
    python -m vesuvius.ink_detection.stos.train ... --labels labels_0814.parquet
"""
import sys
from collections import Counter
from pathlib import Path

from huggingface_hub import snapshot_download

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from herculabel import catalogue, query  # noqa: E402

scroll, out = sys.argv[1], sys.argv[2]
cat = catalogue.load()                                       # the copy shipped with the package
folder = "8.64um" if cat["volumes"][scroll]["um"] < 9 else "9.36um"
root = snapshot_download("Dreamskid/herculabels", repo_type="dataset",
                         allow_patterns=["catalogue.json", "versions.json", "checks/*", f"3d/{folder}/{scroll}/**",
                                         f"geometry/3d/{folder}/{scroll}/**"],
                         ignore_patterns=["*team_2um_map_*"])   # the model maps: large, loaded only when asked

# Your choices, not the library's: here every row allowed for the prize, without the zones someone holds out of their
# training or the organisers' validation parts, and without files lying on those held-out zones' papyrus.
held_out = [z["id"] for z in cat["zones"] if z["scroll"] == scroll and (z.get("held_out_by") or z.get("team_split") == "validation")]
rows = query.load(root, scroll=scroll, prize_3d=True, exclude_held_out=True, exclude_overlapping=held_out)
print(rows.num_rows, "rows by category:", dict(Counter(rows.column("category").to_pylist())))
query.to_stos(rows, out)
print("written", out)

# Each row also carries normals_zyx (unit normal of the surface the annotation was drawn on, per point). The written
# face, where the ink lies, is read once per stroke on the CT: join it with query.with_geometry(root, rows) and place
# a point at points_zyx + face_offset * normals_zyx (face_offset is 0, the trace, where face_basis is 0). ink_depth_vx
# is a different measure (where the ink's grey differs most from the blank), not where to put the ink.
