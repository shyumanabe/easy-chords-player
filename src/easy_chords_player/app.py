"""Application entry point: audio init, startup dialogs, main window."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from easy_chords_player.audio.engine import AudioEngine
from easy_chords_player.constants import (
    AUDIO_DRIVER,
    DEFAULT_BPM,
    DEFAULT_NUM_MEASURES,
    DEFAULT_TIME_SIGNATURE_DENOMINATOR,
    DEFAULT_TIME_SIGNATURE_NUMERATOR,
    SOUNDFONT_PATH,
)
from easy_chords_player.score.model import Score, ScoreSettings, TimeSignature
from easy_chords_player.ui.main_window import MainWindow
from easy_chords_player.ui.startup_dialogs import MeasureCountDialog, TimeSignatureBpmDialog


def main() -> None:
    app = QApplication(sys.argv)

    try:
        engine = AudioEngine(SOUNDFONT_PATH, driver=AUDIO_DRIVER)
    except Exception as exc:  # fail fast: no point continuing without sound
        QMessageBox.critical(
            None,
            "起動エラー",
            f"音源の初期化に失敗しました:\n{exc}\n\nscripts/download_soundfont.py を実行してください。",
        )
        sys.exit(1)

    num_measures = MeasureCountDialog.get_value(default=DEFAULT_NUM_MEASURES)
    if num_measures is None:
        engine.close()
        sys.exit(0)

    default_sig = TimeSignature(DEFAULT_TIME_SIGNATURE_NUMERATOR, DEFAULT_TIME_SIGNATURE_DENOMINATOR)
    time_sig, bpm = TimeSignatureBpmDialog.get_values(default_sig=default_sig, default_bpm=DEFAULT_BPM)
    if time_sig is None:
        engine.close()
        sys.exit(0)

    score = Score.new(ScoreSettings(num_measures=num_measures, time_signature=time_sig, bpm=bpm))
    window = MainWindow(score, engine)
    window.resize(900, 600)
    window.show()

    sys.exit(app.exec())
