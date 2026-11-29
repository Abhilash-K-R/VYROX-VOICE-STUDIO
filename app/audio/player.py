"""
Audio Player Controller for VYROX Voice Studio.
Uses Qt Multimedia QMediaPlayer & QAudioOutput for high-performance,
responsive audio preview and playback with seek, volume, and state callbacks.
"""
import os
from typing import Optional
from PySide6.QtCore import QObject, Signal, QUrl
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput

class AudioPlayer(QObject):
    """Encapsulates QMediaPlayer and provides clean Qt signals for UI controls."""

    # Signals for UI components
    playback_started = Signal()
    playback_paused = Signal()
    playback_resumed = Signal()
    playback_stopped = Signal()
    position_changed = Signal(int)   # milliseconds
    duration_changed = Signal(int)   # milliseconds
    volume_changed = Signal(float)   # 0.0 to 1.0
    status_changed = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)
        
        self._current_file: Optional[str] = None
        self._duration_ms: int = 0
        
        # Connect signals
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.playbackStateChanged.connect(self._on_playback_state_changed)
        self.player.errorOccurred.connect(self._on_error)
        
        # Default volume
        self.set_volume(0.85)

    def load_audio(self, file_path: str):
        """Loads an audio file into the player."""
        abs_path = os.path.abspath(file_path)
        if not os.path.exists(abs_path):
            self.error_occurred.emit(f"Audio file not found: {abs_path}")
            return
            
        self._current_file = abs_path
        url = QUrl.fromLocalFile(abs_path)
        self.player.setSource(url)
        self.status_changed.emit(f"Loaded: {os.path.basename(abs_path)}")

    def play(self):
        """Starts or resumes playback."""
        if self._current_file and os.path.exists(self._current_file):
            self.player.play()

    def pause(self):
        """Pauses playback."""
        self.player.pause()

    def stop(self):
        """Stops playback and resets position to beginning."""
        self.player.stop()

    def seek(self, position_ms: int):
        """Seeks to a specific millisecond position."""
        self.player.setPosition(position_ms)

    def set_volume(self, volume: float):
        """Sets playback volume (0.0 to 1.0)."""
        vol = max(0.0, min(1.0, float(volume)))
        self.audio_output.setVolume(vol)
        self.volume_changed.emit(vol)

    def get_volume(self) -> float:
        return self.audio_output.volume()

    def is_playing(self) -> bool:
        return self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def is_paused(self) -> bool:
        return self.player.playbackState() == QMediaPlayer.PlaybackState.PausedState

    @property
    def current_file(self) -> Optional[str]:
        return self._current_file

    @property
    def duration_ms(self) -> int:
        return self._duration_ms

    def _on_position_changed(self, pos: int):
        self.position_changed.emit(pos)

    def _on_duration_changed(self, dur: int):
        self._duration_ms = dur
        self.duration_changed.emit(dur)

    def _on_playback_state_changed(self, state: QMediaPlayer.PlaybackState):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.playback_started.emit()
        elif state == QMediaPlayer.PlaybackState.PausedState:
            self.playback_paused.emit()
        elif state == QMediaPlayer.PlaybackState.StoppedState:
            self.playback_stopped.emit()

    def _on_error(self, error: QMediaPlayer.Error, error_string: str):
        self.error_occurred.emit(f"Playback error ({error}): {error_string}")
