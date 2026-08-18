"""Pitch class <-> name conversion (sharp spelling only)."""

from __future__ import annotations

PITCH_CLASS_NAMES: tuple[str, ...] = (
    "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B",
)

_NAME_TO_PITCH_CLASS: dict[str, int] = {name: pc for pc, name in enumerate(PITCH_CLASS_NAMES)}


def pitch_class_name(pc: int) -> str:
    """Return the sharp-spelled note name for a pitch class 0-11."""
    if not 0 <= pc <= 11:
        raise ValueError(f"pitch class must be 0-11, got {pc}")
    return PITCH_CLASS_NAMES[pc]


def pitch_class_from_name(name: str) -> int:
    """Return the pitch class 0-11 for a note name such as 'C' or 'F#'."""
    try:
        return _NAME_TO_PITCH_CLASS[name]
    except KeyError as exc:
        raise ValueError(f"unknown pitch class name: {name!r}") from exc
