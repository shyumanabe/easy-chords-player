"""Dialog for placing/editing a chord or rest at a grid cell.

Lays out the chord decision in the order a musician makes it: root note,
then the basic quality/shape, then any tensions layered on top.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from easy_chords_player.music.chords import BASE_QUALITIES, TENSIONS, Chord
from easy_chords_player.music.pitch import PITCH_CLASS_NAMES
from easy_chords_player.score.model import Duration, GridItem

_DURATION_LABELS: list[tuple[str, Duration]] = [
    ("全音符", Duration.WHOLE),
    ("2分音符", Duration.HALF),
    ("4分音符", Duration.QUARTER),
]


@dataclass(frozen=True)
class ChordPickerResult:
    action: Literal["place", "remove"]
    chord: Chord | None = None
    duration_ticks: int = 0


class ChordPickerDialog(QDialog):
    """Picks root note, base quality, tensions (or rest), and duration."""

    def __init__(self, existing_item: GridItem | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("コード・休符を配置")

        # i. Root note
        self._root_combo = QComboBox(self)
        for pc, name in enumerate(PITCH_CLASS_NAMES):
            self._root_combo.addItem(name, pc)

        # ii. Basic quality
        self._quality_combo = QComboBox(self)
        for quality in BASE_QUALITIES.values():
            self._quality_combo.addItem(f"{quality.label} ({quality.symbol or quality.id})", quality.id)

        # iii. Tensions (multi-select)
        self._tension_list = QListWidget(self)
        self._tension_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        for tension in TENSIONS.values():
            item = QListWidgetItem(tension.label)
            item.setData(Qt.ItemDataRole.UserRole, tension.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self._tension_list.addItem(item)
        self._tension_list.setMaximumHeight(140)

        # iv. Slash chord (optional separate bass note)
        self._slash_checkbox = QCheckBox("分数コードにする（ベース音を別に指定）", self)
        self._slash_checkbox.toggled.connect(self._on_slash_toggled)
        self._bass_combo = QComboBox(self)
        for pc, name in enumerate(PITCH_CLASS_NAMES):
            self._bass_combo.addItem(name, pc)
        self._bass_combo.setEnabled(False)

        self._rest_checkbox = QCheckBox("休符にする", self)
        self._rest_checkbox.toggled.connect(self._on_rest_toggled)

        self._duration_combo = QComboBox(self)
        for label, duration in _DURATION_LABELS:
            self._duration_combo.addItem(label, int(duration))

        if existing_item is not None:
            self._duration_combo.setCurrentIndex(
                next(
                    i
                    for i, (_, d) in enumerate(_DURATION_LABELS)
                    if int(d) == existing_item.duration_ticks
                )
            )
            if existing_item.chord is None:
                self._rest_checkbox.setChecked(True)
            else:
                self._root_combo.setCurrentIndex(existing_item.chord.root_pc)
                self._quality_combo.setCurrentIndex(
                    list(BASE_QUALITIES).index(existing_item.chord.quality_id)
                )
                selected = set(existing_item.chord.tensions)
                for i in range(self._tension_list.count()):
                    item = self._tension_list.item(i)
                    if item.data(Qt.ItemDataRole.UserRole) in selected:
                        item.setCheckState(Qt.CheckState.Checked)
                if (
                    existing_item.chord.bass_pc is not None
                    and existing_item.chord.bass_pc != existing_item.chord.root_pc
                ):
                    self._slash_checkbox.setChecked(True)
                    self._bass_combo.setCurrentIndex(existing_item.chord.bass_pc)

        chord_box = QGroupBox("コードの構成", self)
        chord_form = QFormLayout()
        chord_form.addRow("i. 根音:", self._root_combo)
        chord_form.addRow("ii. 基本的な性質:", self._quality_combo)
        chord_form.addRow("iii. テンション（複数選択可）:", self._tension_list)
        chord_form.addRow("iv. ", self._slash_checkbox)
        chord_form.addRow("　　ベース音:", self._bass_combo)
        chord_box.setLayout(chord_form)

        form = QFormLayout()
        form.addRow(chord_box)
        form.addRow(self._rest_checkbox)
        form.addRow("長さ:", self._duration_combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        if existing_item is not None:
            remove_button = buttons.addButton("削除", QDialogButtonBox.ButtonRole.DestructiveRole)
            remove_button.clicked.connect(self._on_remove_clicked)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

        self._removed = False
        self._update_enabled_states()

    def _on_rest_toggled(self, _checked: bool) -> None:
        self._update_enabled_states()

    def _on_slash_toggled(self, _checked: bool) -> None:
        self._update_enabled_states()

    def _update_enabled_states(self) -> None:
        is_rest = self._rest_checkbox.isChecked()
        self._root_combo.setEnabled(not is_rest)
        self._quality_combo.setEnabled(not is_rest)
        self._tension_list.setEnabled(not is_rest)
        self._slash_checkbox.setEnabled(not is_rest)
        self._bass_combo.setEnabled(not is_rest and self._slash_checkbox.isChecked())

    def _on_remove_clicked(self) -> None:
        self._removed = True
        self.accept()

    def _selected_tensions(self) -> tuple[str, ...]:
        selected = []
        for i in range(self._tension_list.count()):
            item = self._tension_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                selected.append(item.data(Qt.ItemDataRole.UserRole))
        return tuple(selected)

    def result_value(self) -> ChordPickerResult:
        if self._removed:
            return ChordPickerResult(action="remove")

        duration_ticks = self._duration_combo.currentData()
        if self._rest_checkbox.isChecked():
            return ChordPickerResult(action="place", chord=None, duration_ticks=duration_ticks)

        bass_pc = self._bass_combo.currentData() if self._slash_checkbox.isChecked() else None
        chord = Chord(
            root_pc=self._root_combo.currentData(),
            quality_id=self._quality_combo.currentData(),
            tensions=self._selected_tensions(),
            bass_pc=bass_pc,
        )
        return ChordPickerResult(action="place", chord=chord, duration_ticks=duration_ticks)

    @staticmethod
    def get_result(
        existing_item: GridItem | None = None, parent: QWidget | None = None
    ) -> ChordPickerResult | None:
        dialog = ChordPickerDialog(existing_item, parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.result_value()
        return None
