"""Manual smoke test: verify chord/rest scheduling and playback timing by ear.

Builds a small score mixing several chord qualities, durations, and a rest,
then dispatches AudioEngine calls straight off build_schedule()'s timestamps
using plain time.sleep (bypassing QTimer/Qt entirely), isolating playback
correctness from any GUI concerns.

Run with: uv run python scripts/test_playback_scheduler.py
"""

from __future__ import annotations

import time

from easy_chords_player.audio.engine import AudioEngine
from easy_chords_player.audio.playback import build_schedule
from easy_chords_player.constants import AUDIO_DRIVER, SOUNDFONT_PATH
from easy_chords_player.music.chords import Chord
from easy_chords_player.score.model import Score, ScoreSettings, TimeSignature


def _build_sample_score() -> Score:
    settings = ScoreSettings(num_measures=3, time_signature=TimeSignature(4, 4), bpm=120)
    score = Score.new(settings)
    # Measure 1: Cmaj7 (half) -> Dm7 (quarter) -> rest (quarter)
    score.place_item(0, 0, 2, Chord(root_pc=0, quality_id="maj7"))
    score.place_item(0, 2, 1, Chord(root_pc=2, quality_id="m7"))
    score.place_item(0, 3, 1, None)
    # Measure 2: G13 (whole note; dominant 7th base + 13 tension, tests composition)
    score.place_item(1, 0, 4, Chord(root_pc=7, quality_id="7", tensions=("13",)))
    # Measure 3: C/E (whole note; slash chord -- bass should play E, not C)
    score.place_item(2, 0, 4, Chord(root_pc=0, quality_id="maj", bass_pc=4))
    return score


def main() -> None:
    score = _build_sample_score()
    events = build_schedule(score)

    engine = AudioEngine(SOUNDFONT_PATH, driver=AUDIO_DRIVER)
    print(f"Playing {len(events)} scheduled events...")

    start = time.monotonic()
    for event in events:
        target = start + event.time_seconds
        remaining = target - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        channel_label = "piano" if event.channel == 0 else "bass "
        if event.kind == "note_on":
            print(f"  t={event.time_seconds:5.2f}s  [{channel_label}] note_on  {list(event.notes)}")
            engine.note_on(list(event.notes), channel=event.channel)
        else:
            print(f"  t={event.time_seconds:5.2f}s  [{channel_label}] note_off {list(event.notes)}")
            engine.note_off(list(event.notes), channel=event.channel)

    time.sleep(2.0)  # let the final chord's decay tail ring out
    engine.close()
    print("Done.")


if __name__ == "__main__":
    main()
