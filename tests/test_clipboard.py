"""Tests for grid-range copy/paste."""

from __future__ import annotations

from easy_chords_player.music.chords import Chord
from easy_chords_player.score.clipboard import clear_range, copy_range, paste_at
from easy_chords_player.score.model import Score, ScoreSettings, TimeSignature


def _new_score(num_measures: int = 4) -> Score:
    settings = ScoreSettings(
        num_measures=num_measures, time_signature=TimeSignature(4, 4), bpm=120
    )
    return Score.new(settings)


def test_copy_range_collects_fully_contained_items() -> None:
    score = _new_score()
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))  # global [0, 2)
    score.place_item(0, 2, 2, Chord(root_pc=2, quality_id="min"))  # global [2, 4)
    score.place_item(1, 0, 2, None)  # global [4, 6), a rest

    clipboard = copy_range(score, 0, 6)
    assert clipboard.length_ticks == 6
    assert [(e.relative_start, e.duration_ticks) for e in clipboard.entries] == [
        (0, 2),
        (2, 2),
        (4, 2),
    ]
    assert clipboard.entries[2].chord is None


def test_copy_range_excludes_boundary_crossing_items() -> None:
    score = _new_score()
    score.place_item(0, 0, 4, Chord(root_pc=0, quality_id="maj"))  # global [0, 4)

    # Selection [2, 6) only partially overlaps the item -> excluded.
    clipboard = copy_range(score, 2, 6)
    assert clipboard.entries == ()


def test_paste_at_places_items_relative_to_target() -> None:
    score = _new_score()
    chord = Chord(root_pc=0, quality_id="maj7")
    score.place_item(0, 0, 2, chord)
    clipboard = copy_range(score, 0, 2)

    skipped = paste_at(score, clipboard, target_start=4)  # start of measure 1
    assert skipped == 0
    assert score.measures[1].items[0].chord == chord
    assert score.measures[1].items[0].start_tick == 0


def test_paste_at_overwrites_destination_range() -> None:
    score = _new_score()
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))
    clipboard = copy_range(score, 0, 2)

    score.place_item(1, 0, 4, Chord(root_pc=2, quality_id="min"))  # occupies all of measure 1
    skipped = paste_at(score, clipboard, target_start=4)
    assert skipped == 0
    assert len(score.measures[1].items) == 1
    assert score.measures[1].items[0].chord == Chord(root_pc=0, quality_id="maj")


def test_paste_at_skips_items_crossing_measure_boundary() -> None:
    score = _new_score()
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))
    clipboard = copy_range(score, 0, 2)

    # Target start=3 within a 4-tick measure means [3, 5) would cross into the next measure.
    skipped = paste_at(score, clipboard, target_start=3)
    assert skipped == 1


def test_paste_at_skips_items_beyond_score_end() -> None:
    score = _new_score(num_measures=1)
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))
    clipboard = copy_range(score, 0, 2)

    skipped = paste_at(score, clipboard, target_start=100)
    assert skipped == 1


def test_clear_range_removes_overlapping_items() -> None:
    score = _new_score()
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))
    score.place_item(0, 2, 2, Chord(root_pc=2, quality_id="min"))

    clear_range(score, 1, 3)  # overlaps both items
    assert score.measures[0].items == []
