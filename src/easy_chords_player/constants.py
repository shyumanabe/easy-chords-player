"""Application-wide default values and fixed configuration constants."""

from __future__ import annotations

from pathlib import Path

DEFAULT_NUM_MEASURES = 32
DEFAULT_TIME_SIGNATURE_NUMERATOR = 4
DEFAULT_TIME_SIGNATURE_DENOMINATOR = 4
DEFAULT_BPM = 180

MIN_NUM_MEASURES = 1
MAX_NUM_MEASURES = 999
MIN_BPM = 20
MAX_BPM = 400

SOUNDFONT_PATH = Path(__file__).resolve().parent.parent.parent / "assets" / "soundfonts" / "FluidR3_GM_GS.sf2"
AUDIO_DRIVER = "coreaudio"
ACOUSTIC_GRAND_PIANO_PROGRAM = 0
ACOUSTIC_BASS_PROGRAM = 32  # GM "Acoustic Bass" (wood/upright bass)
MIDI_BANK = 0
MIDI_CHANNEL = 0
BASS_MIDI_CHANNEL = 1
DEFAULT_VELOCITY = 100
# fluidsynth.Synth()'s own default gain is 0.2; doubling it roughly doubles output loudness.
SYNTH_GAIN = 0.4

DEFAULT_CHORD_OCTAVE = 3
DEFAULT_BASS_OCTAVE = 2

# v2: chord dict gained a "tensions" list; some v1 quality ids (e.g. "9", "13",
# "add9", "m7b5", "aug7") no longer exist as base qualities and are now expressed
# as a base quality plus tensions instead.
JSON_SCHEMA_VERSION = 2
