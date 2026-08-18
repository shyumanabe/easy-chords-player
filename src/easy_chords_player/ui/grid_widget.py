"""Measure x tick grid widget, laid out as staff-like "lines" of several measures each.

Rows in the widget are *display rows*, each holding MEASURES_PER_ROW consecutive
measures side by side (with a thin spacer column between them), not one measure
per row. Chord/rest duration within a measure is rendered as a merged cell span.

Mouse interaction follows a spreadsheet-like convention: a single click (no
drag) selects a cell or, if dragged, a range -- used as the copy source / paste
target. A double-click opens the chord/rest editor for that cell instead.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QMouseEvent
from PySide6.QtWidgets import QAbstractItemView, QTableWidget, QTableWidgetItem

from easy_chords_player.score.model import Score

MEASURES_PER_ROW = 4

_COLUMN_WIDTH = 60
_SPACER_WIDTH = 10
_ROW_HEIGHT = 28
_REST_LABEL = "休符"
_DISABLED_BRUSH_COLOR = Qt.GlobalColor.lightGray
_SELECTION_BRUSH_COLOR = QColor(255, 213, 79)  # amber highlight, visible in light and dark themes


class ScoreGridWidget(QTableWidget):
    """Displays MEASURES_PER_ROW measures per line.

    - Single click (no drag): selects a cell (or, when dragged, a tick range),
      used as the copy source / paste target. Query with selection_range().
    - Double click: emits cell_double_clicked(measure_idx, tick) to open the
      chord/rest editor.

    Spacer columns and cells beyond the score's actual measure count are
    inert (not selectable, not editable).
    """

    cell_double_clicked = Signal(int, int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.verticalHeader().setDefaultSectionSize(_ROW_HEIGHT)
        self._num_measures = 0
        self._ticks_per_measure = 0
        self._block_width = 0
        self._selection: tuple[int, int] | None = None  # (start_global_tick, end_global_tick)
        self._press_placement: tuple[int, int] | None = None
        self._dragging = False

    def rebuild(self, score: Score) -> None:
        self.clearSpans()
        self._num_measures = len(score.measures)
        self._ticks_per_measure = score.settings.time_signature.measure_ticks
        self._block_width = self._ticks_per_measure + 1  # +1 for the spacer column
        self._selection = None

        num_rows = (self._num_measures + MEASURES_PER_ROW - 1) // MEASURES_PER_ROW
        num_cols = MEASURES_PER_ROW * self._block_width

        self.setRowCount(num_rows)
        self.setColumnCount(num_cols)
        self._set_headers(num_rows)

        for measure_idx, measure in enumerate(score.measures):
            row, measure_offset = divmod(measure_idx, MEASURES_PER_ROW)
            col_base = measure_offset * self._block_width

            covered_ticks = set()
            for item in measure.items:
                covered_ticks.update(range(item.start_tick, item.end_tick))
                label = item.chord.name() if item.chord is not None else _REST_LABEL
                cell = QTableWidgetItem(label)
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.setItem(row, col_base + item.start_tick, cell)
                if item.duration_ticks > 1:
                    self.setSpan(row, col_base + item.start_tick, 1, item.duration_ticks)

            for tick in range(self._ticks_per_measure):
                if tick not in covered_ticks:
                    self.setItem(row, col_base + tick, QTableWidgetItem(""))

        self._style_spacer_and_overflow_columns(num_rows)

    def _set_headers(self, num_rows: int) -> None:
        vertical_labels = []
        for row in range(num_rows):
            first = row * MEASURES_PER_ROW + 1
            last = min(first + MEASURES_PER_ROW - 1, self._num_measures)
            vertical_labels.append(str(first) if first == last else f"{first}-{last}")
        self.setVerticalHeaderLabels(vertical_labels)

        horizontal_labels = []
        for col in range(MEASURES_PER_ROW * self._block_width):
            tick = col % self._block_width
            horizontal_labels.append(str(tick + 1) if tick < self._ticks_per_measure else "")
        self.setHorizontalHeaderLabels(horizontal_labels)

        for col in range(MEASURES_PER_ROW * self._block_width):
            width = _SPACER_WIDTH if col % self._block_width == self._ticks_per_measure else _COLUMN_WIDTH
            self.setColumnWidth(col, width)

    def _style_spacer_and_overflow_columns(self, num_rows: int) -> None:
        for row in range(num_rows):
            for measure_offset in range(MEASURES_PER_ROW):
                measure_idx = row * MEASURES_PER_ROW + measure_offset
                col_base = measure_offset * self._block_width
                spacer_col = col_base + self._ticks_per_measure

                spacer_item = QTableWidgetItem("")
                spacer_item.setFlags(Qt.ItemFlag.NoItemFlags)
                spacer_item.setBackground(_DISABLED_BRUSH_COLOR)
                self.setItem(row, spacer_col, spacer_item)

                if measure_idx >= self._num_measures:
                    for tick in range(self._ticks_per_measure):
                        overflow_item = QTableWidgetItem("")
                        overflow_item.setFlags(Qt.ItemFlag.NoItemFlags)
                        overflow_item.setBackground(_DISABLED_BRUSH_COLOR)
                        self.setItem(row, col_base + tick, overflow_item)

    def cell_to_placement(self, row: int, column: int) -> tuple[int, int] | None:
        """Translate a clicked (row, column) into (measure_idx, tick), or None if not placeable."""
        if row < 0 or column < 0:
            return None
        measure_offset, tick = divmod(column, self._block_width)
        if measure_offset >= MEASURES_PER_ROW or tick >= self._ticks_per_measure:
            return None
        measure_idx = row * MEASURES_PER_ROW + measure_offset
        if measure_idx >= self._num_measures:
            return None
        return measure_idx, tick

    def _global_tick(self, measure_idx: int, tick: int) -> int:
        return measure_idx * self._ticks_per_measure + tick

    def selection_range(self) -> tuple[int, int] | None:
        """Currently selected global-tick range [start, end), or None if nothing is selected."""
        return self._selection

    def clear_selection(self) -> None:
        self._selection = None
        self._apply_selection_highlight()

    # -- Mouse handling: single click (no movement) selects; drag extends the
    # selection to a range; double click opens the editor. --

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            index = self.indexAt(event.position().toPoint())
            placement = self.cell_to_placement(index.row(), index.column()) if index.isValid() else None
            self._press_placement = placement
            self._dragging = False
            if placement is not None:
                self._set_selection_endpoints(placement, placement)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._press_placement is not None and event.buttons() & Qt.MouseButton.LeftButton:
            index = self.indexAt(event.position().toPoint())
            placement = self.cell_to_placement(index.row(), index.column()) if index.isValid() else None
            if placement is not None:
                if placement != self._press_placement:
                    self._dragging = True
                self._set_selection_endpoints(self._press_placement, placement)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_placement = None
            self._dragging = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            index = self.indexAt(event.position().toPoint())
            placement = self.cell_to_placement(index.row(), index.column()) if index.isValid() else None
            if placement is not None:
                self.cell_double_clicked.emit(*placement)
        super().mouseDoubleClickEvent(event)

    def _set_selection_endpoints(self, a: tuple[int, int], b: tuple[int, int]) -> None:
        global_a = self._global_tick(*a)
        global_b = self._global_tick(*b)
        self._selection = (min(global_a, global_b), max(global_a, global_b) + 1)
        self._apply_selection_highlight()

    def _apply_selection_highlight(self) -> None:
        sel = self._selection
        selected_brush = QBrush(_SELECTION_BRUSH_COLOR)
        default_brush = QBrush()
        for measure_idx in range(self._num_measures):
            row, measure_offset = divmod(measure_idx, MEASURES_PER_ROW)
            col_base = measure_offset * self._block_width
            tick = 0
            while tick < self._ticks_per_measure:
                col = col_base + tick
                item = self.item(row, col)
                if item is None:
                    tick += 1
                    continue
                col_span = max(1, self.columnSpan(row, col))
                item_start = self._global_tick(measure_idx, tick)
                item_end = item_start + col_span
                is_selected = sel is not None and item_start < sel[1] and item_end > sel[0]
                item.setBackground(selected_brush if is_selected else default_brush)
                tick += col_span
