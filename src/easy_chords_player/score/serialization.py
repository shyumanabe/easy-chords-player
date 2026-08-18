"""JSON persistence for Score objects."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from easy_chords_player.constants import JSON_SCHEMA_VERSION
from easy_chords_player.music.chords import Chord
from easy_chords_player.music.pitch import pitch_class_from_name, pitch_class_name
from easy_chords_player.score.model import GridItem, Measure, Score, ScoreSettings, TimeSignature


class ScoreFileError(Exception):
    """Raised when a score file is missing, malformed, or has an unsupported schema version."""


def _chord_to_dict(chord: Chord | None) -> dict[str, Any] | None:
    if chord is None:
        return None
    return {
        "root": pitch_class_name(chord.root_pc),
        "quality": chord.quality_id,
        "tensions": list(chord.tensions),
        "bass": pitch_class_name(chord.bass_pc) if chord.bass_pc is not None else None,
    }


def _chord_from_dict(data: dict[str, Any] | None) -> Chord | None:
    if data is None:
        return None
    bass_name = data.get("bass")
    return Chord(
        root_pc=pitch_class_from_name(data["root"]),
        quality_id=data["quality"],
        tensions=tuple(data.get("tensions", ())),
        bass_pc=pitch_class_from_name(bass_name) if bass_name is not None else None,
    )


def score_to_dict(score: Score) -> dict[str, Any]:
    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "settings": {
            "num_measures": score.settings.num_measures,
            "time_signature": {
                "numerator": score.settings.time_signature.numerator,
                "denominator": score.settings.time_signature.denominator,
            },
            "bpm": score.settings.bpm,
        },
        "measures": [
            {
                "items": [
                    {
                        "start_tick": item.start_tick,
                        "duration_ticks": item.duration_ticks,
                        "chord": _chord_to_dict(item.chord),
                    }
                    for item in measure.items
                ]
            }
            for measure in score.measures
        ],
    }


def dict_to_score(data: dict[str, Any]) -> Score:
    try:
        if data["schema_version"] != JSON_SCHEMA_VERSION:
            raise ScoreFileError(
                f"unsupported schema_version {data['schema_version']!r} "
                f"(expected {JSON_SCHEMA_VERSION})"
            )
        settings_data = data["settings"]
        sig_data = settings_data["time_signature"]
        settings = ScoreSettings(
            num_measures=settings_data["num_measures"],
            time_signature=TimeSignature(
                numerator=sig_data["numerator"], denominator=sig_data["denominator"]
            ),
            bpm=settings_data["bpm"],
        )
        measures = [
            Measure(
                items=[
                    GridItem(
                        start_tick=item_data["start_tick"],
                        duration_ticks=item_data["duration_ticks"],
                        chord=_chord_from_dict(item_data["chord"]),
                    )
                    for item_data in measure_data["items"]
                ]
            )
            for measure_data in data["measures"]
        ]
    except ScoreFileError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise ScoreFileError(f"malformed score data: {exc}") from exc

    if len(measures) != settings.num_measures:
        raise ScoreFileError(
            f"measures count {len(measures)} does not match settings.num_measures "
            f"{settings.num_measures}"
        )

    return Score(settings=settings, measures=measures)


def save_score(score: Score, path: Path) -> None:
    path.write_text(json.dumps(score_to_dict(score), indent=2, ensure_ascii=False), encoding="utf-8")


def load_score(path: Path) -> Score:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScoreFileError(f"could not read score file {path}: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ScoreFileError(f"invalid JSON in score file {path}: {exc}") from exc

    return dict_to_score(data)
