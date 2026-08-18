"""Turns a Score into a real-time note_on/note_off schedule and plays it back.

build_schedule() is a pure function (no Qt, no audio) so timing/correctness is
unit-testable in isolation. PlaybackController wires that schedule to QTimers
driving an AudioEngine, without blocking the Qt event loop.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Literal

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from easy_chords_player.audio.engine import AudioEngine
from easy_chords_player.constants import BASS_MIDI_CHANNEL, MIDI_CHANNEL
from easy_chords_player.score.model import Score

SECONDS_PER_QUARTER_NOTE_AT_60BPM = 60.0


@dataclass(frozen=True)
class PlaybackEvent:
    time_seconds: float
    kind: Literal["note_on", "note_off"]
    notes: tuple[int, ...]
    channel: int


def build_schedule(score: Score) -> list[PlaybackEvent]:
    """Compute the ordered note_on/note_off events (in real seconds from t=0) for a Score.

    Each chord produces two simultaneous voices: the full piano voicing on the
    piano channel, and a single root (or slash bass) note on the bass channel.
    """
    seconds_per_tick = SECONDS_PER_QUARTER_NOTE_AT_60BPM / score.settings.bpm
    events: list[PlaybackEvent] = []
    tick_cursor = 0
    for measure in score.measures:
        for item in measure.items:
            if item.chord is not None:
                piano_notes = tuple(item.chord.midi_notes())
                bass_notes = (item.chord.bass_note(),)
                t_on = (tick_cursor + item.start_tick) * seconds_per_tick
                t_off = (tick_cursor + item.end_tick) * seconds_per_tick
                events.append(PlaybackEvent(t_on, "note_on", piano_notes, MIDI_CHANNEL))
                events.append(PlaybackEvent(t_off, "note_off", piano_notes, MIDI_CHANNEL))
                events.append(PlaybackEvent(t_on, "note_on", bass_notes, BASS_MIDI_CHANNEL))
                events.append(PlaybackEvent(t_off, "note_off", bass_notes, BASS_MIDI_CHANNEL))
        tick_cursor += score.settings.time_signature.measure_ticks
    events.sort(key=lambda e: e.time_seconds)
    return events


class PlaybackController(QObject):
    """Schedules a Score's playback as one-shot QTimers driving an AudioEngine."""

    playback_finished = Signal()

    def __init__(self, engine: AudioEngine, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._timers: list[QTimer] = []
        self._is_playing = False

    @property
    def is_playing(self) -> bool:
        return self._is_playing

    def play(self, score: Score) -> None:
        """Start playback from t=0, replacing any playback already in progress."""
        self.stop()
        events = build_schedule(score)
        if not events:
            return

        self._is_playing = True
        for event in events:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setTimerType(Qt.TimerType.PreciseTimer)
            timer.timeout.connect(partial(self._fire, event))
            timer.start(max(0, round(event.time_seconds * 1000)))
            self._timers.append(timer)

        end_timer = QTimer(self)
        end_timer.setSingleShot(True)
        end_timer.timeout.connect(self._on_finished)
        end_timer.start(round(events[-1].time_seconds * 1000) + 1)
        self._timers.append(end_timer)

    def stop(self) -> None:
        """Stop any pending events and let currently-sounding notes decay naturally."""
        for timer in self._timers:
            timer.stop()
        self._timers.clear()
        if self._is_playing:
            self._engine.all_notes_off()
        self._is_playing = False

    def _fire(self, event: PlaybackEvent) -> None:
        notes = list(event.notes)
        if event.kind == "note_on":
            self._engine.note_on(notes, channel=event.channel)
        else:
            self._engine.note_off(notes, channel=event.channel)

    def _on_finished(self) -> None:
        self._is_playing = False
        self.playback_finished.emit()
