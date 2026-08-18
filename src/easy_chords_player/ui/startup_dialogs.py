"""Dialogs for choosing measure count and time-signature/BPM.

Used both at app startup and later, reopened from MainWindow's Score menu with
the current values pre-filled.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from easy_chords_player.constants import (
    MAX_BPM,
    MAX_NUM_MEASURES,
    MIN_BPM,
    MIN_NUM_MEASURES,
)
from easy_chords_player.score.model import TimeSignature, VALID_DENOMINATORS


class MeasureCountDialog(QDialog):
    """Asks the user for the number of measures in the score."""

    def __init__(self, default: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("小節数を設定")

        self._spin_box = QSpinBox(self)
        self._spin_box.setRange(MIN_NUM_MEASURES, MAX_NUM_MEASURES)
        self._spin_box.setValue(default)

        form = QFormLayout()
        form.addRow("小節数:", self._spin_box)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def value(self) -> int:
        return self._spin_box.value()

    @staticmethod
    def get_value(default: int, parent: QWidget | None = None) -> int | None:
        dialog = MeasureCountDialog(default, parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.value()
        return None


class TimeSignatureBpmDialog(QDialog):
    """Asks the user for the time signature and BPM."""

    def __init__(
        self, default_sig: TimeSignature, default_bpm: int, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("拍子とBPMを設定")

        self._numerator_box = QSpinBox(self)
        self._numerator_box.setRange(1, 32)
        self._numerator_box.setValue(default_sig.numerator)

        self._denominator_box = QComboBox(self)
        for denom in VALID_DENOMINATORS:
            self._denominator_box.addItem(str(denom), denom)
        self._denominator_box.setCurrentIndex(VALID_DENOMINATORS.index(default_sig.denominator))

        self._bpm_box = QSpinBox(self)
        self._bpm_box.setRange(MIN_BPM, MAX_BPM)
        self._bpm_box.setValue(default_bpm)

        form = QFormLayout()
        form.addRow("拍子（分子）:", self._numerator_box)
        form.addRow("拍子（分母）:", self._denominator_box)
        form.addRow("BPM:", self._bpm_box)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def values(self) -> tuple[TimeSignature, int]:
        sig = TimeSignature(
            numerator=self._numerator_box.value(),
            denominator=self._denominator_box.currentData(),
        )
        return sig, self._bpm_box.value()

    @staticmethod
    def get_values(
        default_sig: TimeSignature, default_bpm: int, parent: QWidget | None = None
    ) -> tuple[TimeSignature | None, int | None]:
        dialog = TimeSignatureBpmDialog(default_sig, default_bpm, parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.values()
        return None, None
