"""
Unified Audio Player Control Bar.
Docked at bottom of window, providing Play/Pause, Seek, Volume, and Export buttons.
"""
import os
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QLabel, QSlider, QFrame, QFileDialog
)
from PySide6.QtCore import Signal, Qt
from app.audio.player import AudioPlayer
from app.utils.file_utils import format_duration

class PlayerWidget(QFrame):
    """Modern docked player widget with transport controls, waveform scrubber, and export."""

    export_wav_requested = Signal()
    export_mp3_requested = Signal()

    def __init__(self, audio_player: AudioPlayer, parent=None):
        super().__init__(parent)
        self.player = audio_player
        self._user_is_seeking = False
        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        self.setStyleSheet("""
            QFrame#player-widget {
                background-color: #161b22;
                border-top: 1px solid #30363d;
                padding: 10px 20px;
            }
        """)
        self.setObjectName("player-widget")
        self.setFixedHeight(82)

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(16, 8, 16, 8)
        main_layout.setSpacing(20)

        # Left Section: Track Title & Timecode
        left_layout = QVBoxLayout()
        left_layout.setSpacing(2)
        left_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        
        self.lbl_track_title = QLabel("No audio loaded")
        self.lbl_track_title.setStyleSheet("font-weight: 600; font-size: 13px; color: #f0f6fc;")
        self.lbl_timecode = QLabel("00:00 / 00:00")
        self.lbl_timecode.setStyleSheet("font-size: 11px; color: #8b949e; font-family: monospace;")
        
        left_layout.addWidget(self.lbl_track_title)
        left_layout.addWidget(self.lbl_timecode)
        main_layout.addLayout(left_layout, 2)

        # Center Section: Transport Controls & Scrubber Slider
        center_layout = QVBoxLayout()
        center_layout.setSpacing(4)
        center_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Button row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_stop = QPushButton("⏹")
        self.btn_stop.setFixedSize(32, 32)
        self.btn_stop.setToolTip("Stop")
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_play_pause = QPushButton("▶")
        self.btn_play_pause.setFixedSize(40, 40)
        self.btn_play_pause.setStyleSheet("""
            QPushButton {
                background-color: #8957e5;
                border: 1px solid #a371f7;
                border-radius: 20px;
                color: #ffffff;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #9a67ea;
            }
        """)
        self.btn_play_pause.setToolTip("Play / Pause")
        self.btn_play_pause.setCursor(Qt.CursorShape.PointingHandCursor)

        btn_row.addWidget(self.btn_stop)
        btn_row.addWidget(self.btn_play_pause)
        center_layout.addLayout(btn_row)

        # Scrubber slider
        self.slider_seek = QSlider(Qt.Orientation.Horizontal)
        self.slider_seek.setRange(0, 1000)
        self.slider_seek.setValue(0)
        self.slider_seek.setCursor(Qt.CursorShape.PointingHandCursor)
        center_layout.addWidget(self.slider_seek)

        main_layout.addLayout(center_layout, 5)

        # Right Section: Volume & Export Buttons
        right_layout = QHBoxLayout()
        right_layout.setSpacing(12)
        right_layout.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # Volume
        lbl_vol = QLabel("🔊")
        lbl_vol.setStyleSheet("font-size: 14px; color: #8b949e;")
        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(85)
        self.slider_volume.setFixedWidth(80)
        self.slider_volume.setCursor(Qt.CursorShape.PointingHandCursor)

        right_layout.addWidget(lbl_vol)
        right_layout.addWidget(self.slider_volume)
        right_layout.addSpacing(8)

        # Export Buttons
        self.btn_export_wav = QPushButton("WAV")
        self.btn_export_wav.setToolTip("Export Lossless WAV")
        self.btn_export_wav.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_wav.setFixedHeight(32)

        self.btn_export_mp3 = QPushButton("MP3")
        self.btn_export_mp3.setToolTip("Export Compressed MP3")
        self.btn_export_mp3.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_mp3.setFixedHeight(32)
        self.btn_export_mp3.setProperty("class", "btn-success")

        right_layout.addWidget(self.btn_export_wav)
        right_layout.addWidget(self.btn_export_mp3)

        main_layout.addLayout(right_layout, 3)

    def _connect_signals(self):
        # Transport
        self.btn_play_pause.clicked.connect(self._toggle_playback)
        self.btn_stop.clicked.connect(self.player.stop)

        # Scrubber
        self.slider_seek.sliderPressed.connect(self._on_seek_started)
        self.slider_seek.sliderReleased.connect(self._on_seek_finished)
        self.slider_seek.valueChanged.connect(self._on_slider_value_changed)

        # Volume
        self.slider_volume.valueChanged.connect(lambda v: self.player.set_volume(v / 100.0))

        # Audio Player signals
        self.player.playback_started.connect(lambda: self.btn_play_pause.setText("⏸"))
        self.player.playback_paused.connect(lambda: self.btn_play_pause.setText("▶"))
        self.player.playback_stopped.connect(self._on_stopped)
        self.player.position_changed.connect(self._update_position)
        self.player.duration_changed.connect(self._update_duration)

        # Exports
        self.btn_export_wav.clicked.connect(self.export_wav_requested.emit)
        self.btn_export_mp3.clicked.connect(self.export_mp3_requested.emit)

    def load_track(self, title: str, file_path: str):
        self.lbl_track_title.setText(title)
        self.player.load_audio(file_path)

    def _toggle_playback(self):
        if self.player.is_playing():
            self.player.pause()
        else:
            self.player.play()

    def _on_stopped(self):
        self.btn_play_pause.setText("▶")
        self.slider_seek.setValue(0)
        self._update_timecode(0, self.player.duration_ms)

    def _on_seek_started(self):
        self._user_is_seeking = True

    def _on_seek_finished(self):
        self._user_is_seeking = False
        duration = self.player.duration_ms
        if duration > 0:
            target_ms = int((self.slider_seek.value() / 1000.0) * duration)
            self.player.seek(target_ms)

    def _on_slider_value_changed(self, val: int):
        if self._user_is_seeking:
            duration = self.player.duration_ms
            cur_ms = int((val / 1000.0) * duration)
            self._update_timecode(cur_ms, duration)

    def _update_position(self, pos_ms: int):
        if not self._user_is_seeking:
            dur = self.player.duration_ms
            if dur > 0:
                slider_val = int((pos_ms / dur) * 1000)
                self.slider_seek.setValue(slider_val)
            self._update_timecode(pos_ms, dur)

    def _update_duration(self, dur_ms: int):
        self._update_timecode(0, dur_ms)

    def _update_timecode(self, pos_ms: int, dur_ms: int):
        pos_s = pos_ms / 1000.0
        dur_s = dur_ms / 1000.0
        self.lbl_timecode.setText(f"{format_duration(pos_s)} / {format_duration(dur_s)}")
