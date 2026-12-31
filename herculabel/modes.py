"""How far a row can be trusted, in four modes, from facts the library already holds.

  sure_human   drawn, read or approved by a person, with no caution from its author (what the viewer calls
               « Sure · human »: hand strokes, fine-scan labels, letters a person read, a model's paint a person
               approved)
  sure_model   a row of a model map that a person's labels of the same segment confirm
  not_sure     a model's label nobody checked, a person's labels their author cautions against, or a contributed
               letter measured off the ink map it was drawn on
  junk         a model's label that a person's labels of the same segment contradict

A mode is never written into the rows files: it is derived when the rows are loaded (`query.with_mode`), from the
row's category, from its zone's `author_caution`, for a model map from the table of its rows that a person's labels
judged (`checks/hand_checks.parquet`, `query.checks`), and, for a contribution whose letters were measured against
the ink map, from the table of that measure (`checks/letter_checks.parquet`, `query.letter_checks`: a row of a letter
with more than the table's threshold of its drawn ink where the map shows none is `not_sure`). Each row also carries
the fact its mode rests on
(`mode_basis`). The rule speaks of ink and blank that a person or a model claimed: the band nobody labelled and the
sheet geometry measured in the CT have no mode. Two models agreeing is not a confirmation here: a model's score, or a
second reader's, is a fact to cut on (`query.with_scores`), not a mode."""
from __future__ import annotations

from typing import Optional, Tuple

from .letter_checks import THRESHOLD

MODES = {
    "sure_human": "drawn, read or approved by a person, with no caution from its author",
    "sure_model": "a model's label that a person's labels of the same segment confirm",
    "not_sure": "a model's label nobody checked, a person's labels their author cautions against, or a contributed "
                "letter measured off the ink map it was drawn on",
    "junk": "a model's label that a person's labels of the same segment contradict",
}

# verdict of a person's labels on a model-map row (checks/hand_checks.parquet) -> (mode, the fact it rests on)
CHECKED = {
    "confirmed": ("sure_model", "a person's labels of the same segment confirm it"),
    "contradicted": ("junk", "a person's labels of the same segment contradict it"),
}

# category -> (mode, the fact it rests on)
BY_CATEGORY = {
    "hand_strokes": ("sure_human", "drawn by a person"),
    "model_assisted_strokes": ("sure_human", "painted with a model's help and approved by a person"),
    "ai_proposed_strokes": ("sure_human", "proposed by AI models, each accepted by eye by a person"),
    "fine_scan_labels": ("sure_human", "drawn by a person on the fine scan"),
    "fine_scan_transfer": ("sure_human", "drawn by a person on the fine scan, carried here by the team's registration"),
    "read_letters": ("sure_human", "a reader's ink inside a letter a person read and marked"),
    "raw_winner_map": ("not_sure", "a model's ink map over a whole awarded surface, not checked stroke by stroke"),
    "model_labels": ("not_sure", "a model's ink map, no person drew or approved it"),
    "halo": (None, "the band around a stroke where nobody said ink or blank"),
    "depth_negatives": (None, "papyrus and air around the written face, measured in the CT"),
    "surface": (None, "the traced surface, no label"),
}
CAUTIONED = ("not_sure", "its author cautions against using it")
OFF_INK_MAP = ("not_sure", f"its letter is drawn off the ink map: more than {THRESHOLD:.0%} of the letter's drawn ink "
                           "lies where the map shows none (the library's measure of contributed letters)")


def of(category: str, cautioned: bool = False) -> Tuple[Optional[str], str]:
    """(mode, the fact it rests on) of a row of this category; the author's caution on its zone comes first."""
    mode, basis = BY_CATEGORY[category]
    if cautioned and mode is not None:
        return CAUTIONED
    return mode, basis
