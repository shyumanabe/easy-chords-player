"""Tests for music-theory primitives: pitch classes and chord construction."""

from __future__ import annotations

import pytest

from easy_chords_player.music.chords import BASE_QUALITIES, TENSIONS, Chord
from easy_chords_player.music.pitch import pitch_class_from_name, pitch_class_name


@pytest.mark.parametrize("pc", range(12))
def test_pitch_class_name_round_trip(pc: int) -> None:
    name = pitch_class_name(pc)
    assert pitch_class_from_name(name) == pc


def test_pitch_class_name_invalid() -> None:
    with pytest.raises(ValueError):
        pitch_class_name(12)


def test_pitch_class_from_name_invalid() -> None:
    with pytest.raises(ValueError):
        pitch_class_from_name("H")


@pytest.mark.parametrize("root_pc", [0, 6])  # C and F#
@pytest.mark.parametrize("quality_id", list(BASE_QUALITIES))
def test_midi_notes_match_base_quality_table(root_pc: int, quality_id: str) -> None:
    chord = Chord(root_pc=root_pc, quality_id=quality_id)
    base = (3 + 1) * 12 + root_pc  # default octave = 3, MIDI convention C4 = 60
    expected = sorted(base + offset for offset in BASE_QUALITIES[quality_id].degrees.values())
    assert chord.midi_notes() == expected


def test_cmaj7_midi_notes() -> None:
    assert Chord(root_pc=0, quality_id="maj7").midi_notes() == [48, 52, 55, 59]


def test_c_minor_triad_midi_notes() -> None:
    assert Chord(root_pc=0, quality_id="min").midi_notes() == [48, 51, 55]


def test_chord_name_major_has_no_suffix() -> None:
    assert Chord(root_pc=0, quality_id="maj").name() == "C"


def test_chord_name_minor_seventh() -> None:
    assert Chord(root_pc=2, quality_id="m7").name() == "Dm7"


def test_chord_invalid_root_pc() -> None:
    with pytest.raises(ValueError):
        Chord(root_pc=12, quality_id="maj")


def test_chord_invalid_quality_id() -> None:
    with pytest.raises(ValueError):
        Chord(root_pc=0, quality_id="nope")


def test_chord_invalid_tension_id() -> None:
    with pytest.raises(ValueError):
        Chord(root_pc=0, quality_id="maj", tensions=("nope",))


def test_tension_alter_replaces_degree() -> None:
    # C7b5: dominant 7th with a flattened 5th.
    chord = Chord(root_pc=0, quality_id="7", tensions=("b5",))
    assert chord.midi_notes() == [48, 52, 54, 58]  # root, 3rd, b5, b7 -- no natural 5th
    assert chord.name() == "C7b5"


def test_tension_add_appends_degree() -> None:
    # G13 built as dominant 7th + 13 tension (composition, not a standalone quality).
    # The plain "13" extension conventionally absorbs the base's own "7" digit.
    chord = Chord(root_pc=7, quality_id="7", tensions=("13",))
    assert chord.midi_notes() == [55, 59, 62, 65, 76]
    assert chord.name() == "G13"


def test_altered_tension_keeps_seventh_digit_explicit() -> None:
    # Unlike a plain 9/11/13, an altered extension (b9) does not absorb the "7".
    chord = Chord(root_pc=0, quality_id="7", tensions=("b9",))
    assert chord.name() == "C7b9"


def test_maj7_plus_natural_9_drops_seventh_digit() -> None:
    assert Chord(root_pc=0, quality_id="maj7", tensions=("9",)).name() == "Cmaj9"


def test_m7_plus_natural_9_drops_seventh_digit() -> None:
    assert Chord(root_pc=2, quality_id="m7", tensions=("9",)).name() == "Dm9"


def test_half_diminished_via_m7_plus_b5() -> None:
    # m7 base + b5 tension should match the standalone "m7b5" base quality.
    plain_m7 = Chord(root_pc=0, quality_id="m7").midi_notes()
    composed = Chord(root_pc=0, quality_id="m7", tensions=("b5",)).midi_notes()
    standalone = Chord(root_pc=0, quality_id="m7b5").midi_notes()
    assert composed != plain_m7
    assert composed == standalone == [48, 51, 54, 58]


def test_half_diminished_base_quality_name() -> None:
    assert Chord(root_pc=0, quality_id="m7b5").name() == "Cm7b5"


def test_add9_via_major_plus_9_tension() -> None:
    # add9 (9th added without a 7th) = major triad base + 9 tension.
    chord = Chord(root_pc=0, quality_id="maj", tensions=("9",))
    assert chord.midi_notes() == [48, 52, 55, 62]
    assert chord.name() == "Cadd9"


def test_multiple_tensions_combine() -> None:
    chord = Chord(root_pc=0, quality_id="7", tensions=("b5", "9"))
    assert chord.midi_notes() == [48, 52, 54, 58, 62]


@pytest.mark.parametrize("tension_id", list(TENSIONS))
def test_all_tensions_are_applicable(tension_id: str) -> None:
    # Every tension should compose cleanly with a dominant 7th base without error.
    chord = Chord(root_pc=0, quality_id="7", tensions=(tension_id,))
    assert chord.midi_notes()  # no exception, non-empty


def test_bass_note_defaults_to_root() -> None:
    chord = Chord(root_pc=0, quality_id="maj")  # C
    assert chord.bass_note(octave=2) == 36  # C2


def test_slash_chord_bass_note_overrides_root() -> None:
    # C/E: C major with E in the bass.
    chord = Chord(root_pc=0, quality_id="maj", bass_pc=4)
    assert chord.bass_note(octave=2) == 40  # E2
    assert chord.name() == "C/E"


def test_slash_chord_matching_root_has_no_suffix() -> None:
    chord = Chord(root_pc=0, quality_id="maj", bass_pc=0)
    assert chord.name() == "C"


def test_slash_chord_does_not_affect_piano_voicing() -> None:
    plain = Chord(root_pc=0, quality_id="maj").midi_notes()
    slash = Chord(root_pc=0, quality_id="maj", bass_pc=4).midi_notes()
    assert plain == slash


def test_chord_invalid_bass_pc() -> None:
    with pytest.raises(ValueError):
        Chord(root_pc=0, quality_id="maj", bass_pc=12)
