"""Copy/paste for a range of a Score, addressed in global ticks (measure_idx * ticks_per_measure + tick).

Copying only picks up items whose entire span lies inside the selected range
(a boundary-crossing item is left alone, not clipped). Pasting overwrites
whatever currently occupies the destination range, then places the copied
items there; an item that would cross a measure boundary at the destination
is skipped (items can never span measures, per the Score model) and counted
so the caller can inform the user.
"""

from __future__ import annotations

from dataclasses import dataclass

from easy_chords_player.music.chords import Chord
from easy_chords_player.score.model import MeasureOverflowError, OverlapError, Score


@dataclass(frozen=True)
class ClipboardEntry:
    relative_start: int
    duration_ticks: int
    chord: Chord | None


@dataclass(frozen=True)
class Clipboard:
    entries: tuple[ClipboardEntry, ...]
    length_ticks: int


def _global_start(score: Score, measure_idx: int, tick: int) -> int:
    return measure_idx * score.settings.time_signature.measure_ticks + tick


def copy_range(score: Score, start: int, end: int) -> Clipboard:
    """Copy items fully contained in the global-tick range [start, end)."""
    entries = []
    for measure_idx, measure in enumerate(score.measures):
        measure_start = _global_start(score, measure_idx, 0)
        for item in measure.items:
            item_start = measure_start + item.start_tick
            item_end = item_start + item.duration_ticks
            if item_start >= start and item_end <= end:
                entries.append(ClipboardEntry(item_start - start, item.duration_ticks, item.chord))
    return Clipboard(entries=tuple(entries), length_ticks=end - start)


def clear_range(score: Score, start: int, end: int) -> None:
    """Remove any item that overlaps at all with the global-tick range [start, end)."""
    for measure_idx, measure in enumerate(score.measures):
        measure_start = _global_start(score, measure_idx, 0)
        for item in list(measure.items):
            item_start = measure_start + item.start_tick
            item_end = item_start + item.duration_ticks
            if item_start < end and item_end > start:
                score.remove_item(measure_idx, item.start_tick)


def paste_at(score: Score, clipboard: Clipboard, target_start: int) -> int:
    """Paste clipboard at global tick target_start, overwriting the destination range first.

    Returns the number of entries that could not be placed (out of range, or
    would have crossed a measure boundary at the destination).
    """
    ticks_per_measure = score.settings.time_signature.measure_ticks
    clear_range(score, target_start, target_start + clipboard.length_ticks)

    skipped = 0
    for entry in clipboard.entries:
        global_start = target_start + entry.relative_start
        measure_idx, tick = divmod(global_start, ticks_per_measure)
        if not 0 <= measure_idx < len(score.measures):
            skipped += 1
            continue
        try:
            score.place_item(measure_idx, tick, entry.duration_ticks, entry.chord)
        except (OverlapError, MeasureOverflowError):
            skipped += 1
    return skipped
