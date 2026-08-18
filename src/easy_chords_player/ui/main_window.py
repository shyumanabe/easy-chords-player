"""Main application window: menu bar, grid, transport, save/load."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox

from easy_chords_player.audio.engine import AudioEngine
from easy_chords_player.audio.playback import PlaybackController
from easy_chords_player.score.clipboard import Clipboard, copy_range, paste_at
from easy_chords_player.score.model import MeasureOverflowError, OverlapError, Score
from easy_chords_player.score.serialization import ScoreFileError, load_score, save_score
from easy_chords_player.ui.chord_picker_dialog import ChordPickerDialog
from easy_chords_player.ui.grid_widget import ScoreGridWidget
from easy_chords_player.ui.startup_dialogs import MeasureCountDialog, TimeSignatureBpmDialog

_APP_TITLE = "easy-chords-player"
_UNTITLED_LABEL = "無題"


class MainWindow(QMainWindow):
    def __init__(self, score: Score, engine: AudioEngine) -> None:
        super().__init__()
        self.score = score
        self.engine = engine
        self.playback_controller = PlaybackController(engine, self)
        self.playback_controller.playback_finished.connect(self._on_playback_finished)
        self._current_path: Path | None = None
        self._clipboard: Clipboard | None = None

        self.grid = ScoreGridWidget(self)
        self.grid.cell_double_clicked.connect(self._on_cell_edit)
        self.setCentralWidget(self.grid)

        self._build_menus()
        self._refresh_grid()
        self._update_window_title()

    def _build_menus(self) -> None:
        score_menu = self.menuBar().addMenu("スコア")

        save_action = QAction("保存", self)
        save_action.triggered.connect(self._on_save)
        score_menu.addAction(save_action)

        save_as_action = QAction("名前を付けて保存...", self)
        save_as_action.triggered.connect(self._on_save_as)
        score_menu.addAction(save_as_action)

        open_action = QAction("開く...", self)
        open_action.triggered.connect(self._on_open)
        score_menu.addAction(open_action)

        score_menu.addSeparator()

        change_measures_action = QAction("小節数を変更...", self)
        change_measures_action.triggered.connect(self._on_change_measures)
        score_menu.addAction(change_measures_action)

        change_sig_action = QAction("拍子・BPMを変更...", self)
        change_sig_action.triggered.connect(self._on_change_time_signature)
        score_menu.addAction(change_sig_action)

        score_menu.addSeparator()

        exit_action = QAction("終了", self)
        exit_action.triggered.connect(self.close)
        score_menu.addAction(exit_action)

        edit_menu = self.menuBar().addMenu("編集")

        copy_action = QAction("コピー", self)
        copy_action.setShortcut(QKeySequence.StandardKey.Copy)
        copy_action.triggered.connect(self._on_copy)
        edit_menu.addAction(copy_action)

        paste_action = QAction("貼り付け", self)
        paste_action.setShortcut(QKeySequence.StandardKey.Paste)
        paste_action.triggered.connect(self._on_paste)
        edit_menu.addAction(paste_action)

        playback_menu = self.menuBar().addMenu("再生")

        self._play_action = QAction("再生", self)
        self._play_action.triggered.connect(self._on_play)
        playback_menu.addAction(self._play_action)

        self._stop_action = QAction("停止", self)
        self._stop_action.triggered.connect(self._on_stop)
        self._stop_action.setEnabled(False)
        playback_menu.addAction(self._stop_action)

    def _on_cell_edit(self, measure_idx: int, tick: int) -> None:
        existing = self.score.item_at(measure_idx, tick)
        result = ChordPickerDialog.get_result(existing_item=existing, parent=self)
        if result is None:
            return

        start_tick = existing.start_tick if existing is not None else tick

        if result.action == "remove":
            if existing is not None:
                self.score.remove_item(measure_idx, start_tick)
            self._refresh_grid()
            return

        if existing is not None:
            self.score.remove_item(measure_idx, start_tick)
        try:
            self.score.place_item(measure_idx, start_tick, result.duration_ticks, result.chord)
        except (OverlapError, MeasureOverflowError) as exc:
            if existing is not None:
                self.score.place_item(
                    measure_idx, existing.start_tick, existing.duration_ticks, existing.chord
                )
            QMessageBox.warning(self, "配置エラー", str(exc))
        self._refresh_grid()

    def _on_copy(self) -> None:
        selection = self.grid.selection_range()
        if selection is None:
            return
        start, end = selection
        clipboard = copy_range(self.score, start, end)
        if not clipboard.entries:
            QMessageBox.information(self, "コピー", "選択範囲にコピーできるコード・休符がありません。")
            return
        self._clipboard = clipboard

    def _on_paste(self) -> None:
        if self._clipboard is None:
            return
        selection = self.grid.selection_range()
        if selection is None:
            return
        target_start = selection[0]
        skipped = paste_at(self.score, self._clipboard, target_start)
        self._refresh_grid()
        if skipped:
            QMessageBox.information(
                self,
                "貼り付け",
                f"{skipped}個のコード・休符は小節をまたぐため貼り付けられませんでした。",
            )

    def _on_play(self) -> None:
        self.playback_controller.play(self.score)
        self._update_transport_actions()

    def _on_stop(self) -> None:
        self.playback_controller.stop()
        self._update_transport_actions()

    def _on_playback_finished(self) -> None:
        self._update_transport_actions()

    def _update_transport_actions(self) -> None:
        playing = self.playback_controller.is_playing
        self._play_action.setEnabled(not playing)
        self._stop_action.setEnabled(playing)

    def _on_change_measures(self) -> None:
        new_count = MeasureCountDialog.get_value(default=self.score.settings.num_measures, parent=self)
        if new_count is None or new_count == self.score.settings.num_measures:
            return

        if new_count < self.score.settings.num_measures:
            dropped = self.score.preview_resize_measures(new_count)
            if dropped and not self._confirm(
                f"{len(dropped)}個の小節に配置済みのコード・休符があります。"
                "小節数を減らすとこれらは削除されます。続けますか？"
            ):
                return

        self.score.resize_measures(new_count)
        self._refresh_grid()
        self._update_window_title()

    def _on_change_time_signature(self) -> None:
        new_sig, new_bpm = TimeSignatureBpmDialog.get_values(
            default_sig=self.score.settings.time_signature,
            default_bpm=self.score.settings.bpm,
            parent=self,
        )
        if new_sig is None:
            return

        if new_sig != self.score.settings.time_signature:
            dropped = self.score.preview_change_time_signature(new_sig)
            dropped_count = sum(len(items) for items in dropped.values())
            if dropped_count and not self._confirm(
                f"拍子を変更すると、はみ出す{dropped_count}個のコード・休符が削除されます。"
                "続けますか？"
            ):
                return
            self.score.change_time_signature(new_sig)

        if new_bpm != self.score.settings.bpm:
            self.score.set_bpm(new_bpm)

        self._refresh_grid()
        self._update_window_title()

    def _confirm(self, message: str) -> bool:
        reply = QMessageBox.question(
            self,
            "確認",
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return reply == QMessageBox.StandardButton.Yes

    def _on_save(self) -> None:
        if self._current_path is None:
            self._on_save_as()
            return
        self._save_to(self._current_path)

    def _on_save_as(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(self, "名前を付けて保存", "", "JSON Files (*.json)")
        if not path_str:
            return
        path = Path(path_str)
        if path.suffix != ".json":
            path = path.with_suffix(".json")
        self._save_to(path)

    def _save_to(self, path: Path) -> None:
        try:
            save_score(self.score, path)
        except OSError as exc:
            QMessageBox.critical(self, "保存エラー", str(exc))
            return
        self._current_path = path
        self._update_window_title()

    def _on_open(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(self, "開く", "", "JSON Files (*.json)")
        if not path_str:
            return
        try:
            score = load_score(Path(path_str))
        except ScoreFileError as exc:
            QMessageBox.critical(self, "読み込みエラー", str(exc))
            return

        self.playback_controller.stop()
        self.score = score
        self._current_path = Path(path_str)
        self._refresh_grid()
        self._update_window_title()

    def _refresh_grid(self) -> None:
        self.grid.rebuild(self.score)

    def _update_window_title(self) -> None:
        name = self._current_path.name if self._current_path is not None else _UNTITLED_LABEL
        self.setWindowTitle(f"{_APP_TITLE} - {name}")

    def closeEvent(self, event) -> None:
        self.playback_controller.stop()
        self.engine.close()
        super().closeEvent(event)
