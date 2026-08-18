"""Long-lived fluidsynth wrapper. Reuses the setup pattern proven in
scripts/test_soundfont_playback.py, but keeps a single Synth instance alive
for the lifetime of the app instead of one-shot note playback.

Two channels are set up: a piano channel for the chord voicing, and a
separate acoustic (wood) bass channel that plays the chord's root (or slash
bass note).
"""

from __future__ import annotations

from pathlib import Path

import fluidsynth

from easy_chords_player.constants import (
    ACOUSTIC_BASS_PROGRAM,
    ACOUSTIC_GRAND_PIANO_PROGRAM,
    BASS_MIDI_CHANNEL,
    DEFAULT_VELOCITY,
    MIDI_BANK,
    MIDI_CHANNEL,
    SYNTH_GAIN,
)

ALL_NOTES_OFF_CC = 123


class AudioEngine:
    """Owns a single fluidsynth Synth loaded with piano (ch 0) and bass (ch 1) programs."""

    def __init__(self, soundfont_path: Path, driver: str) -> None:
        if not soundfont_path.exists():
            raise FileNotFoundError(
                f"SoundFont not found at {soundfont_path}. Run scripts/download_soundfont.py first."
            )
        self._synth = fluidsynth.Synth(gain=SYNTH_GAIN)
        self._synth.start(driver=driver)
        sfid = self._synth.sfload(str(soundfont_path))
        self._synth.program_select(MIDI_CHANNEL, sfid, MIDI_BANK, ACOUSTIC_GRAND_PIANO_PROGRAM)
        self._synth.program_select(BASS_MIDI_CHANNEL, sfid, MIDI_BANK, ACOUSTIC_BASS_PROGRAM)

    def note_on(self, notes: list[int], channel: int = MIDI_CHANNEL, velocity: int = DEFAULT_VELOCITY) -> None:
        for note in notes:
            self._synth.noteon(channel, note, velocity)

    def note_off(self, notes: list[int], channel: int = MIDI_CHANNEL) -> None:
        for note in notes:
            self._synth.noteoff(channel, note)

    def all_notes_off(self) -> None:
        """Release currently-sounding notes gracefully so their tail still decays naturally."""
        self._synth.cc(MIDI_CHANNEL, ALL_NOTES_OFF_CC, 0)
        self._synth.cc(BASS_MIDI_CHANNEL, ALL_NOTES_OFF_CC, 0)

    def close(self) -> None:
        self._synth.delete()
