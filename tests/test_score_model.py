"""Tests for the Score/grid data model."""

from __future__ import annotations

import pytest

from easy_chords_player.music.chords import Chord
from easy_chords_player.score.model import (
    MeasureOverflowError,
    OverlapError,
    Score,
    ScoreSettings,
    TimeSignature,
)


@pytest.mark.parametrize(
    ("numerator", "denominator", "expected_ticks"),
    [
        (4, 4, 4),  # 4/4: 4 quarter-note beats
        (3, 4, 3),  # 3/4: 3 quarter-note beats
        (2, 2, 4),  # 2/2 (cut time): 2 half-note beats = 4 quarter-note ticks
        (4, 1, 16),  # 4/1: 4 whole-note beats = 16 quarter-note ticks
    ],
)
def test_measure_ticks(numerator: int, denominator: int, expected_ticks: int) -> None:
    assert TimeSignature(numerator, denominator).measure_ticks == expected_ticks


@pytest.mark.parametrize("denominator", [3, 8])
def test_time_signature_rejects_invalid_denominator(denominator: int) -> None:
    with pytest.raises(ValueError):
        TimeSignature(4, denominator)


def _new_score(num_measures: int = 4, numerator: int = 4, denominator: int = 4, bpm: int = 120) -> Score:
    settings = ScoreSettings(
        num_measures=num_measures, time_signature=TimeSignature(numerator, denominator), bpm=bpm
    )
    return Score.new(settings)


def test_new_score_has_empty_measures() -> None:
    score = _new_score(num_measures=4)
    assert len(score.measures) == 4
    assert all(measure.items == [] for measure in score.measures)


def test_place_item_success() -> None:
    score = _new_score()  # 4/4 => measure_ticks = 4
    chord = Chord(root_pc=0, quality_id="maj")
    score.place_item(0, 0, 2, chord)
    assert score.measures[0].items[0].chord == chord


def test_place_item_rejects_overlap() -> None:
    score = _new_score()
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))
    with pytest.raises(OverlapError):
        score.place_item(0, 1, 2, Chord(root_pc=2, quality_id="min"))


def test_place_item_allows_adjacent_non_overlapping() -> None:
    score = _new_score()
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))
    score.place_item(0, 2, 2, Chord(root_pc=2, quality_id="min"))
    assert len(score.measures[0].items) == 2


def test_place_item_rejects_overflow() -> None:
    score = _new_score()  # 4/4 => measure_ticks = 4
    with pytest.raises(MeasureOverflowError):
        score.place_item(0, 3, 2, Chord(root_pc=0, quality_id="maj"))


def test_place_rest() -> None:
    score = _new_score()
    score.place_item(0, 0, 1, None)
    assert score.measures[0].items[0].chord is None


def test_remove_item() -> None:
    score = _new_score()
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))
    score.remove_item(0, 0)
    assert score.measures[0].items == []


def test_remove_item_missing_raises() -> None:
    score = _new_score()
    with pytest.raises(ValueError):
        score.remove_item(0, 0)


def test_item_at_finds_covering_item() -> None:
    score = _new_score()
    chord = Chord(root_pc=0, quality_id="maj")
    score.place_item(0, 1, 2, chord)  # occupies ticks [1, 3)
    assert score.item_at(0, 1) == score.measures[0].items[0]
    assert score.item_at(0, 2) == score.measures[0].items[0]
    assert score.item_at(0, 3) is None


def test_preview_resize_measures_reports_lost_content() -> None:
    score = _new_score(num_measures=4)
    score.place_item(3, 0, 1, Chord(root_pc=0, quality_id="maj"))
    assert score.preview_resize_measures(3) == [3]
    assert score.preview_resize_measures(4) == []


def test_resize_measures_grow() -> None:
    score = _new_score(num_measures=2)
    score.resize_measures(5)
    assert len(score.measures) == 5
    assert score.settings.num_measures == 5


def test_resize_measures_shrink_drops_content() -> None:
    score = _new_score(num_measures=4)
    score.place_item(3, 0, 1, Chord(root_pc=0, quality_id="maj"))
    score.resize_measures(2)
    assert len(score.measures) == 2
    assert score.settings.num_measures == 2


def test_preview_change_time_signature_reports_dropped_items() -> None:
    score = _new_score(numerator=4, denominator=4)  # measure_ticks = 4
    score.place_item(0, 2, 2, Chord(root_pc=0, quality_id="maj"))  # occupies ticks [2, 4)
    preview = score.preview_change_time_signature(TimeSignature(3, 4))  # new measure_ticks = 3
    assert 0 in preview
    assert len(preview[0]) == 1


def test_change_time_signature_drops_overflowing_items() -> None:
    score = _new_score(numerator=4, denominator=4)
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj"))  # fits in both
    score.place_item(0, 2, 2, Chord(root_pc=2, quality_id="min"))  # only fits in 4/4
    score.change_time_signature(TimeSignature(3, 4))
    assert len(score.measures[0].items) == 1
    assert score.settings.time_signature == TimeSignature(3, 4)


def test_set_bpm() -> None:
    score = _new_score(bpm=120)
    score.set_bpm(200)
    assert score.settings.bpm == 200
