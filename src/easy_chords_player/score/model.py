"""Score/grid data model.

Ticks are the shared time unit across the whole app: 1 tick = 1 quarter note,
regardless of time signature. A GridItem's start_tick/duration_ticks are always
relative to the start of its own measure, which keeps per-measure JSON diffs
small and makes time-signature changes only ever affect measure *capacity*,
never the meaning of an existing placement.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import IntEnum

from easy_chords_player.music.chords import Chord

# Denominators are restricted to those that divide evenly into a quarter-note
# tick (4/1, 4/2, 4/4); an eighth-note beat (denominator 8) has no meaning at
# quarter-note tick resolution.
VALID_DENOMINATORS = (1, 2, 4)


class ScoreError(Exception):
    """Base class for score-model errors."""


class OverlapError(ScoreError):
    """Raised when placing an item would overlap an existing item in the same measure."""


class MeasureOverflowError(ScoreError):
    """Raised when an item's tick range does not fit within its measure."""


class Duration(IntEnum):
    """Placeable note/rest lengths, expressed in ticks (1 tick = 1 quarter note)."""

    QUARTER = 1
    HALF = 2
    WHOLE = 4


@dataclass(frozen=True)
class TimeSignature:
    numerator: int
    denominator: int

    def __post_init__(self) -> None:
        if self.numerator < 1:
            raise ValueError(f"numerator must be >= 1, got {self.numerator}")
        if self.denominator not in VALID_DENOMINATORS:
            raise ValueError(f"denominator must be one of {VALID_DENOMINATORS}, got {self.denominator}")

    @property
    def beat_ticks(self) -> int:
        return 4 // self.denominator

    @property
    def measure_ticks(self) -> int:
        return self.numerator * self.beat_ticks


@dataclass(frozen=True)
class GridItem:
    """A placed chord or rest. `chord=None` means an explicit rest (not blank/unset space)."""

    start_tick: int
    duration_ticks: int
    chord: Chord | None

    def __post_init__(self) -> None:
        if self.start_tick < 0:
            raise ValueError(f"start_tick must be >= 0, got {self.start_tick}")
        if self.duration_ticks < 1:
            raise ValueError(f"duration_ticks must be >= 1, got {self.duration_ticks}")

    @property
    def end_tick(self) -> int:
        return self.start_tick + self.duration_ticks


@dataclass
class Measure:
    items: list[GridItem] = field(default_factory=list)

    def item_at(self, tick: int) -> GridItem | None:
        for item in self.items:
            if item.start_tick <= tick < item.end_tick:
                return item
        return None


@dataclass(frozen=True)
class ScoreSettings:
    num_measures: int
    time_signature: TimeSignature
    bpm: int

    def __post_init__(self) -> None:
        if self.num_measures < 1:
            raise ValueError(f"num_measures must be >= 1, got {self.num_measures}")
        if self.bpm < 1:
            raise ValueError(f"bpm must be >= 1, got {self.bpm}")


@dataclass
class Score:
    settings: ScoreSettings
    measures: list[Measure]

    @classmethod
    def new(cls, settings: ScoreSettings) -> Score:
        return cls(settings=settings, measures=[Measure() for _ in range(settings.num_measures)])

    def _check_measure_idx(self, measure_idx: int) -> Measure:
        if not 0 <= measure_idx < len(self.measures):
            raise IndexError(f"measure_idx {measure_idx} out of range (0-{len(self.measures) - 1})")
        return self.measures[measure_idx]

    def place_item(
        self, measure_idx: int, start_tick: int, duration_ticks: int, chord: Chord | None
    ) -> None:
        """Place a chord (or rest, if chord is None). Raises OverlapError/MeasureOverflowError."""
        measure = self._check_measure_idx(measure_idx)
        new_item = GridItem(start_tick, duration_ticks, chord)

        measure_ticks = self.settings.time_signature.measure_ticks
        if new_item.end_tick > measure_ticks:
            raise MeasureOverflowError(
                f"item [{start_tick}, {new_item.end_tick}) does not fit in a "
                f"{measure_ticks}-tick measure"
            )

        for existing in measure.items:
            if new_item.start_tick < existing.end_tick and existing.start_tick < new_item.end_tick:
                raise OverlapError(
                    f"item [{start_tick}, {new_item.end_tick}) overlaps existing "
                    f"item [{existing.start_tick}, {existing.end_tick})"
                )

        measure.items.append(new_item)
        measure.items.sort(key=lambda i: i.start_tick)

    def remove_item(self, measure_idx: int, start_tick: int) -> None:
        """Remove the item that starts exactly at start_tick. Raises ValueError if none does."""
        measure = self._check_measure_idx(measure_idx)
        for i, item in enumerate(measure.items):
            if item.start_tick == start_tick:
                del measure.items[i]
                return
        raise ValueError(f"no item starting at tick {start_tick} in measure {measure_idx}")

    def item_at(self, measure_idx: int, tick: int) -> GridItem | None:
        return self._check_measure_idx(measure_idx).item_at(tick)

    def preview_resize_measures(self, new_count: int) -> list[int]:
        """Pure. Returns indices of measures beyond new_count that contain items."""
        if new_count < 1:
            raise ValueError(f"new_count must be >= 1, got {new_count}")
        return [i for i in range(new_count, len(self.measures)) if self.measures[i].items]

    def resize_measures(self, new_count: int) -> None:
        """Grow by padding with empty measures, or shrink by truncating (caller confirms first)."""
        if new_count < 1:
            raise ValueError(f"new_count must be >= 1, got {new_count}")
        if new_count > len(self.measures):
            self.measures.extend(Measure() for _ in range(new_count - len(self.measures)))
        elif new_count < len(self.measures):
            del self.measures[new_count:]
        self.settings = replace(self.settings, num_measures=new_count)

    def preview_change_time_signature(self, new_sig: TimeSignature) -> dict[int, list[GridItem]]:
        """Pure. Returns {measure_idx: [items that would no longer fit]} for new_sig."""
        new_measure_ticks = new_sig.measure_ticks
        result: dict[int, list[GridItem]] = {}
        for i, measure in enumerate(self.measures):
            dropped = [item for item in measure.items if item.end_tick > new_measure_ticks]
            if dropped:
                result[i] = dropped
        return result

    def change_time_signature(self, new_sig: TimeSignature) -> None:
        """Apply new_sig, dropping items that no longer fit (caller confirms via preview first)."""
        new_measure_ticks = new_sig.measure_ticks
        for measure in self.measures:
            measure.items = [item for item in measure.items if item.end_tick <= new_measure_ticks]
        self.settings = replace(self.settings, time_signature=new_sig)

    def set_bpm(self, bpm: int) -> None:
        self.settings = replace(self.settings, bpm=bpm)
