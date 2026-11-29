"""
Audio Library View for VYROX Voice Studio.
Manages and plays previously generated audio files stored in the local SQLite database.
"""
import os
import shutil
import subprocess
import soundfile as sf
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QMessageBox,
    QFileDialog
)
from PySide6.QtCore import Signal, Qt
from app.database.repository import Repository
from app.audio.player import AudioPlayer
from app.audio.exporter import AudioExporter
from app.utils.file_utils import format_duration, get_file_size_formatted, sanitize_filename

class AudioLibraryView(QWidget):
    """View to browse, play, and re-export previously generated audio files."""

    status_message_requested = Signal(str, str)

    def __init__(self, repository: Repository, audio_player: AudioPlayer, parent=None):
        super().__init__(parent)
        self.repository = repository
        self.player = audio_player
        self._all_records = []

        self._init_ui()
        self.refresh()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(20)

        # Header Toolbar
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        lbl_title = QLabel("Audio Library")
        lbl_title.setProperty("class", "heading-1")
        lbl_subtitle = QLabel("Browse, playback, and export your generated AI voice tracks.")
        lbl_subtitle.setProperty("class", "muted")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("🔍 Search tracks...")
        self.edit_search.setFixedWidth(240)
        self.edit_search.textChanged.connect(self._apply_search)
        header_layout.addWidget(self.edit_search)

        btn_refresh = QPushButton("🔄 Refresh")
        btn_refresh.setProperty("class", "btn-secondary")
        btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_refresh.clicked.connect(self.refresh)
        header_layout.addWidget(btn_refresh)

        main_layout.addLayout(header_layout)

        # Audio Table
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Title", "Format", "Duration", "Size", "Voice", "Date Generated", "Actions"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)

        main_layout.addWidget(self.table)

    def refresh(self):
        """Reloads records from database."""
        self._all_records = self.repository.list_audio_records(limit=200)
        self._apply_search()

    def _apply_search(self):
        query = self.edit_search.text().lower().strip()
        filtered = [
            r for r in self._all_records
            if not query or query in r.title.lower() or query in r.voice_used.lower()
        ]

        self.table.setRowCount(0)
        for row_idx, rec in enumerate(filtered):
            self.table.insertRow(row_idx)

            # Title
            item_title = QTableWidgetItem(rec.title)
            item_title.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)

            # Format
            item_fmt = QTableWidgetItem(rec.format.upper())
            item_fmt.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Duration
            item_dur = QTableWidgetItem(format_duration(rec.duration))
            item_dur.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Size
            size_str = get_file_size_formatted(rec.file_path)
            item_size = QTableWidgetItem(size_str)
            item_size.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Voice
            item_voice = QTableWidgetItem(f"{rec.voice_used} ({rec.speed_used:.2f}x)")
            item_voice.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Date
            date_str = rec.created_at.split("T")[0] if "T" in rec.created_at else rec.created_at
            item_date = QTableWidgetItem(date_str)
            item_date.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Actions Cell
            actions_widget = QWidget()
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(4, 2, 4, 2)
            actions_layout.setSpacing(6)

            btn_play = QPushButton("▶ Play")
            btn_play.setProperty("class", "btn-secondary")
            btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_play.clicked.connect(lambda _, path=rec.file_path, t=rec.title: self._play_audio(t, path))

            btn_export = QPushButton("📥 Export...")
            btn_export.setProperty("class", "btn-primary")
            btn_export.setToolTip("Extract and save to any location on your computer")
            btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_export.clicked.connect(lambda _, r=rec: self._export_audio_track(r.title, r.file_path, r.format))

            btn_folder = QPushButton("📁")
            btn_folder.setToolTip("Open in File Explorer")
            btn_folder.setFixedSize(30, 28)
            btn_folder.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_folder.clicked.connect(lambda _, path=rec.file_path: self._open_folder(path))

            btn_delete = QPushButton("🗑️")
            btn_delete.setToolTip("Delete Record")
            btn_delete.setFixedSize(30, 28)
            btn_delete.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_delete.clicked.connect(lambda _, aid=rec.id, path=rec.file_path: self._delete_audio(aid, path))

            actions_layout.addWidget(btn_play)
            actions_layout.addWidget(btn_export)
            actions_layout.addWidget(btn_folder)
            actions_layout.addWidget(btn_delete)

            self.table.setItem(row_idx, 0, item_title)
            self.table.setItem(row_idx, 1, item_fmt)
            self.table.setItem(row_idx, 2, item_dur)
            self.table.setItem(row_idx, 3, item_size)
            self.table.setItem(row_idx, 4, item_voice)
            self.table.setItem(row_idx, 5, item_date)
            self.table.setCellWidget(row_idx, 6, actions_widget)

    def _play_audio(self, title: str, file_path: str):
        if not os.path.exists(file_path):
            self.status_message_requested.emit(f"File not found on disk: {file_path}", "error")
            return
        self.player.load_audio(file_path)
        self.player.play()
        self.status_message_requested.emit(f"Now playing: {title}", "info")

    def _export_audio_track(self, title: str, file_path: str, format_type: str):
        """Allows extracting/exporting a library audio track to any user-chosen folder."""
        if not os.path.exists(file_path):
            QMessageBox.warning(
                self,
                "File Not Found",
                f"The original audio file is no longer available at:\n{file_path}"
            )
            return

        fmt = (format_type or "mp3").lower().strip()
        default_filename = f"{sanitize_filename(title)}.{fmt}"
        music_dir = os.path.join(os.path.expanduser("~"), "Music")
        if not os.path.exists(music_dir):
            music_dir = os.path.expanduser("~")
        default_target = os.path.join(music_dir, default_filename)

        filter_str = "MP3 Audio (*.mp3);;All Files (*.*)" if fmt == "mp3" else "WAV Audio (*.wav);;All Files (*.*)"
        dest_path, _ = QFileDialog.getSaveFileName(
            self,
            f"Save {fmt.upper()} Track to Your Computer",
            default_target,
            filter_str
        )
        if not dest_path:
            return

        if not dest_path.lower().endswith(f".{fmt}"):
            dest_path += f".{fmt}"

        try:
            # Check source format
            _, src_ext = os.path.splitext(file_path)
            src_ext = src_ext.replace(".", "").lower()

            if src_ext == fmt:
                # Fast direct copy
                shutil.copy2(file_path, dest_path)
            else:
                # Transcode via AudioExporter
                data, sr = sf.read(file_path)
                if fmt == "mp3":
                    AudioExporter.export_mp3(data, dest_path, sr)
                else:
                    AudioExporter.export_wav(data, dest_path, sr)

            success_box = QMessageBox(self)
            success_box.setWindowTitle("Export Successful")
            success_box.setText("Audio track successfully exported to your computer!")
            success_box.setInformativeText(f"File: {os.path.basename(dest_path)}\nLocation:\n{dest_path}")
            btn_open_folder = success_box.addButton("📁 Open in File Explorer", QMessageBox.ButtonRole.ActionRole)
            btn_ok = success_box.addButton("Done", QMessageBox.ButtonRole.AcceptRole)
            success_box.setDefaultButton(btn_open_folder)
            success_box.setIcon(QMessageBox.Icon.Information)
            success_box.exec()

            if success_box.clickedButton() == btn_open_folder:
                clean_path = os.path.normpath(os.path.abspath(dest_path))
                subprocess.Popen(f'explorer /select,"{clean_path}"')

            self.status_message_requested.emit(f"Successfully exported {os.path.basename(dest_path)}", "success")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", f"Could not export audio:\n{str(e)}")
            self.status_message_requested.emit(f"Export failed: {e}", "error")

    def _open_folder(self, file_path: str):
        if os.path.exists(file_path):
            clean_path = os.path.normpath(os.path.abspath(file_path))
            subprocess.Popen(f'explorer /select,"{clean_path}"')
        else:
            self.status_message_requested.emit("File no longer exists at original path.", "warning")

    def _delete_audio(self, audio_id: str, file_path: str):
        reply = QMessageBox.question(
            self, "Delete Audio Record",
            "Are you sure you want to delete this audio record from history?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.repository.delete_audio_record(audio_id)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception:
                    pass
            self.refresh()
            self.status_message_requested.emit("Audio record deleted.", "info")
