"""
Background Speech Generation Worker for PySide6.
Executes TTS inference asynchronously off the main Qt UI thread.
Supports English and native Kannada (ಕನ್ನಡ) speech generation.
"""
from PySide6.QtCore import QThread, Signal
from typing import Optional, Dict, Any
from app.tts.engine import TTSEngine, CancellationToken

class SpeechGenerationWorker(QThread):
    """Worker thread that executes long-script TTS generation without blocking GUI."""

    # Qt Signals
    progress_updated = Signal(int, int, str)  # current_chunk, total_chunks, message
    generation_finished = Signal(dict)        # result dict
    generation_failed = Signal(str)           # error message
    generation_cancelled = Signal()

    def __init__(
        self,
        engine: TTSEngine,
        script: str,
        voice: str,
        speed: float = 1.0,
        model_name: str = "kokoro-v1.0.onnx",
        language: Optional[str] = None,
        temp_dir: str = "data/temporary",
        parent=None
    ):
        super().__init__(parent)
        self.engine = engine
        self.script = script
        self.voice = voice
        self.speed = speed
        self.model_name = model_name
        self.language = language
        self.temp_dir = temp_dir
        self.cancellation_token = CancellationToken()

    def cancel(self):
        """Requests cancellation of active speech generation."""
        self.cancellation_token.cancel()

    def run(self):
        """Thread worker execution entrypoint."""
        def on_progress(current: int, total: int, msg: str):
            self.progress_updated.emit(current, total, msg)

        try:
            result = self.engine.generate_script(
                script=self.script,
                voice=self.voice,
                speed=self.speed,
                model_name=self.model_name,
                language=self.language,
                temp_dir=self.temp_dir,
                progress_callback=on_progress,
                cancellation_token=self.cancellation_token
            )

            if result.get("status") == "cancelled":
                self.generation_cancelled.emit()
            else:
                self.generation_finished.emit(result)
        except Exception as e:
            self.generation_failed.emit(str(e))
