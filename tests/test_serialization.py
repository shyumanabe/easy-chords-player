"""Tests for Score JSON persistence."""

from __future__ import annotations

from pathlib import Path

import pytest

from easy_chords_player.music.chords import Chord
from easy_chords_player.score.model import GridItem, Measure, Score, ScoreSettings, TimeSignature
from easy_chords_player.score.serialization import (
    ScoreFileError,
    dict_to_score,
    load_score,
    save_score,
    score_to_dict,
)


def _sample_score() -> Score:
    settings = ScoreSettings(num_measures=2, time_signature=TimeSignature(4, 4), bpm=140)
    measures = [
        Measure(
            items=[
                GridItem(0, 2, Chord(root_pc=0, quality_id="7", tensions=("13",), bass_pc=4)),
                GridItem(2, 2, None),
            ]
        ),
        Measure(items=[]),
    ]
    return Score(settings=settings, measures=measures)


def test_score_to_dict_matches_expected_shape() -> None:
    data = score_to_dict(_sample_score())
    assert data == {
        "schema_version": 2,
        "settings": {
            "num_measures": 2,
            "time_signature": {"numerator": 4, "denominator": 4},
            "bpm": 140,
        },
        "measures": [
            {
                "items": [
                    {
                        "start_tick": 0,
                        "duration_ticks": 2,
                        "chord": {"root": "C", "quality": "7", "tensions": ["13"], "bass": "E"},
                    },
                    {"start_tick": 2, "duration_ticks": 2, "chord": None},
                ]
            },
            {"items": []},
        ],
    }


def test_dict_round_trip() -> None:
    score = _sample_score()
    restored = dict_to_score(score_to_dict(score))
    assert restored == score


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    score = _sample_score()
    path = tmp_path / "song.json"
    save_score(score, path)
    restored = load_score(path)
    assert restored == score


def test_load_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ScoreFileError):
        load_score(tmp_path / "does_not_exist.json")


def test_load_invalid_json_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("not json", encoding="utf-8")
    with pytest.raises(ScoreFileError):
        load_score(path)


def test_dict_to_score_rejects_wrong_schema_version() -> None:
    data = score_to_dict(_sample_score())
    data["schema_version"] = 999
    with pytest.raises(ScoreFileError):
        dict_to_score(data)


def test_dict_to_score_rejects_measures_count_mismatch() -> None:
    data = score_to_dict(_sample_score())
    data["settings"]["num_measures"] = 5
    with pytest.raises(ScoreFileError):
        dict_to_score(data)


def test_dict_to_score_rejects_malformed_data() -> None:
    with pytest.raises(ScoreFileError):
        dict_to_score({"schema_version": 1, "settings": {}})
