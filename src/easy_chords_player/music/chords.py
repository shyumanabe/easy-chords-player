"""Chord model: root + base quality + optional tensions -> MIDI notes.

A chord is built in three ordered decisions, matching how a musician thinks
about it: (1) root note, (2) basic quality/shape (major, minor, dominant 7th,
diminished, ...), (3) tensions layered on top. A tension either *alters* an
existing scale degree of the base quality (e.g. b5 flattens the 5th) or
*adds* a new upper degree (e.g. 9 adds a 9th) -- this composition covers
chords like half-diminished (m7 + b5) or a 13th chord (7 + 13) without
needing a separate table entry for every combination.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from easy_chords_player.constants import DEFAULT_BASS_OCTAVE, DEFAULT_CHORD_OCTAVE
from easy_chords_player.music.pitch import pitch_class_name


@dataclass(frozen=True)
class ChordQuality:
    """A basic chord shape: scale degree -> semitone offset from the root."""

    id: str
    label: str
    symbol: str
    degrees: dict[int, int]


BASE_QUALITIES: dict[str, ChordQuality] = {
    q.id: q
    for q in (
        ChordQuality("maj", "Major", "", {1: 0, 3: 4, 5: 7}),
        ChordQuality("min", "Minor", "m", {1: 0, 3: 3, 5: 7}),
        ChordQuality("7", "Dominant 7th", "7", {1: 0, 3: 4, 5: 7, 7: 10}),
        ChordQuality("maj7", "Major 7th", "maj7", {1: 0, 3: 4, 5: 7, 7: 11}),
        ChordQuality("m7", "Minor 7th", "m7", {1: 0, 3: 3, 5: 7, 7: 10}),
        ChordQuality("m7b5", "Half Diminished", "m7b5", {1: 0, 3: 3, 5: 6, 7: 10}),
        ChordQuality("dim", "Diminished", "dim", {1: 0, 3: 3, 5: 6}),
        ChordQuality("dim7", "Diminished 7th", "dim7", {1: 0, 3: 3, 5: 6, 7: 9}),
        ChordQuality("aug", "Augmented", "aug", {1: 0, 3: 4, 5: 8}),
        ChordQuality("sus4", "Suspended 4th", "sus4", {1: 0, 4: 5, 5: 7}),
        ChordQuality("sus2", "Suspended 2nd", "sus2", {1: 0, 2: 2, 5: 7}),
        ChordQuality("6", "Major 6th", "6", {1: 0, 3: 4, 5: 7, 6: 9}),
        ChordQuality("m6", "Minor 6th", "m6", {1: 0, 3: 3, 5: 7, 6: 9}),
    )
}

# Backward-compatible alias for callers that think in terms of "chord qualities".
CHORD_QUALITIES = BASE_QUALITIES


@dataclass(frozen=True)
class Tension:
    """Alters an existing scale degree, or adds a new upper-structure degree."""

    id: str
    label: str
    symbol: str
    kind: Literal["alter", "add"]
    degree: int
    offset: int


TENSIONS: dict[str, Tension] = {
    t.id: t
    for t in (
        Tension("b5", "♭5（5度をフラット）", "b5", "alter", 5, 6),
        Tension("#5", "♯5（5度をシャープ）", "#5", "alter", 5, 8),
        Tension("b9", "♭9（9度を追加・フラット）", "b9", "add", 9, 13),
        Tension("9", "9（9度を追加）", "9", "add", 9, 14),
        Tension("#9", "♯9（9度を追加・シャープ）", "#9", "add", 9, 15),
        Tension("11", "11（11度を追加）", "11", "add", 11, 17),
        Tension("#11", "♯11（11度を追加・シャープ）", "#11", "add", 11, 18),
        Tension("b13", "♭13（13度を追加・フラット）", "b13", "add", 13, 20),
        Tension("13", "13（13度を追加）", "13", "add", 13, 21),
    )
}

# Plain (unaltered) upper extensions conventionally absorb/imply the base
# quality's own 7th digit (e.g. dominant7 + 13 -> "13", not "713"; maj7 + 9 ->
# "maj9", not "maj79"). Altered tensions (b9, #9, #11, b13) do not -- e.g.
# dominant7 + b9 stays "7b9", keeping the 7 explicit, per standard chord chart
# notation.
_SEVENTH_ABSORBING_TENSIONS = {"9", "11", "13"}
_SYMBOL_WITHOUT_SEVENTH_DIGIT = {"7": "", "maj7": "maj", "m7": "m"}


@dataclass(frozen=True)
class Chord:
    """A chord as root pitch class + base quality + tensions. Rests are `chord=None` elsewhere.

    `bass_pc` supports slash chords (e.g. C/E): when set to a pitch class other
    than the root, the bass instrument plays that note instead of the root,
    while the piano voicing (midi_notes()) is unaffected.
    """

    root_pc: int
    quality_id: str
    tensions: tuple[str, ...] = field(default=())
    bass_pc: int | None = None

    def __post_init__(self) -> None:
        if not 0 <= self.root_pc <= 11:
            raise ValueError(f"root_pc must be 0-11, got {self.root_pc}")
        if self.quality_id not in BASE_QUALITIES:
            raise ValueError(f"unknown chord quality id: {self.quality_id!r}")
        for tension_id in self.tensions:
            if tension_id not in TENSIONS:
                raise ValueError(f"unknown tension id: {tension_id!r}")
        if self.bass_pc is not None and not 0 <= self.bass_pc <= 11:
            raise ValueError(f"bass_pc must be 0-11, got {self.bass_pc}")

    @property
    def quality(self) -> ChordQuality:
        return BASE_QUALITIES[self.quality_id]

    def name(self) -> str:
        has_seventh = 7 in self.quality.degrees
        quality_symbol = self.quality.symbol
        if has_seventh and self.quality_id in _SYMBOL_WITHOUT_SEVENTH_DIGIT and any(
            t in _SEVENTH_ABSORBING_TENSIONS for t in self.tensions
        ):
            quality_symbol = _SYMBOL_WITHOUT_SEVENTH_DIGIT[self.quality_id]

        tension_parts = []
        for tension_id in self.tensions:
            tension = TENSIONS[tension_id]
            symbol = tension.symbol
            if tension.kind == "add" and tension.degree in (9, 11, 13) and not has_seventh:
                symbol = f"add{symbol}"
            tension_parts.append(symbol)

        name = f"{pitch_class_name(self.root_pc)}{quality_symbol}{''.join(tension_parts)}"
        if self.bass_pc is not None and self.bass_pc != self.root_pc:
            name += f"/{pitch_class_name(self.bass_pc)}"
        return name

    def midi_notes(self, octave: int = DEFAULT_CHORD_OCTAVE) -> list[int]:
        """Return MIDI note numbers for the piano voicing (C4 = MIDI 60). Unaffected by bass_pc."""
        base = (octave + 1) * 12 + self.root_pc
        degree_offsets: dict[int, int] = dict(self.quality.degrees)
        for tension_id in self.tensions:
            tension = TENSIONS[tension_id]
            degree_offsets[tension.degree] = tension.offset
        return [base + offset for offset in sorted(degree_offsets.values())]

    def bass_note(self, octave: int = DEFAULT_BASS_OCTAVE) -> int:
        """Return the single MIDI note the bass instrument should play.

        Normally the chord's root; for a slash chord (bass_pc set), the specified
        bass note instead.
        """
        pc = self.bass_pc if self.bass_pc is not None else self.root_pc
        return (octave + 1) * 12 + pc
