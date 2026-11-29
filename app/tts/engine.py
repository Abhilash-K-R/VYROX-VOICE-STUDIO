"""
Unified TTS Inference Engine for VYROX Voice Studio.
Orchestrates Kokoro-82M ONNX for English and Indic-Tiny-TTS for native Kannada (ಕನ್ನಡ).
Provides thread-safe execution, speed modulation, progress callbacks, cancellation tokens,
and seamless long-script concatenation at a unified 24,000 Hz studio sample rate.
"""
import os
import time
import threading
import numpy as np
import soundfile as sf
from typing import Callable, Optional, Dict, Any, List, Tuple
import kokoro_onnx

from app.core.exceptions import TTSError, ModelNotFoundError, VoiceNotFoundError
from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.text_preprocessor import TextPreprocessor
from app.tts.chunk_processor import ChunkProcessor
from app.tts.kannada_engine import KannadaTTSEngine

class CancellationToken:
    """Thread-safe cancellation flag for speech generation."""
    def __init__(self):
        self._cancelled = threading.Event()

    def cancel(self):
        self._cancelled.set()

    def reset(self):
        self._cancelled.clear()

    @property
    def is_cancelled(self) -> bool:
        return self._cancelled.is_set()

class TTSEngine:
    """
    Unified speech synthesis engine routing requests between:
    1. Kokoro-82M ONNX (English voices)
    2. Indic-Tiny-TTS (Native Kannada voices)
    Both operate at a unified 24,000 Hz float32 mono audio output.
    """

    def __init__(self, model_manager: ModelManager, voice_manager: VoiceManager):
        self.model_manager = model_manager
        self.voice_manager = voice_manager
        self.chunk_processor = ChunkProcessor()
        self._lock = threading.Lock()
        
        # English Engine (Kokoro)
        self._current_model_path: Optional[str] = None
        self._kokoro_instance: Optional[kokoro_onnx.Kokoro] = None
        
        # Kannada Engine
        self.kannada_engine = KannadaTTSEngine(model_manager.models_dir)
        
        self.sample_rate = 24000

    def load_model(self, model_name: str = "kokoro-v1.0.onnx") -> kokoro_onnx.Kokoro:
        """Loads and caches the Kokoro ONNX model instance for English."""
        with self._lock:
            model_path = self.model_manager.get_model_path(model_name)
            voices_path = self.voice_manager.get_voices_bin_path()
            
            if self._kokoro_instance is not None and self._current_model_path == model_path:
                return self._kokoro_instance
                
            print(f"[TTSEngine] Initializing Kokoro ONNX with model: {model_path}")
            try:
                self._kokoro_instance = kokoro_onnx.Kokoro(
                    model_path=model_path,
                    voices_path=voices_path
                )
                self._current_model_path = model_path
                return self._kokoro_instance
            except Exception as e:
                raise TTSError(f"Failed to load Kokoro ONNX model from {model_path}: {e}")

    def is_kannada_voice(self, voice: str) -> bool:
        """Determines if a voice ID belongs to the native Kannada engine."""
        v = (voice or "").lower().strip()
        return v.startswith("kn_") or v in ("female", "male", "deepa", "ravi")

    def generate_chunk(
        self,
        text: str,
        voice: str,
        speed: float = 1.0,
        model_name: str = "kokoro-v1.0.onnx",
        language: Optional[str] = None
    ) -> Tuple[np.ndarray, int]:
        """Synthesizes speech for a single piece of text."""
        cleaned = TextPreprocessor.clean_text(text)
        if not cleaned:
            return np.zeros(0, dtype=np.float32), self.sample_rate

        # Determine language (explicit or inferred)
        detected_lang = language or ("kn" if self.is_kannada_voice(voice) or TextPreprocessor.detect_language(cleaned) == "kn" else "en")

        if detected_lang == "kn" or self.is_kannada_voice(voice):
            # Route to Kannada Engine
            return self.kannada_engine.generate_chunk(cleaned, voice=voice, speed=speed)
        else:
            # Route to English Engine (Kokoro-82M)
            kokoro = self.load_model(model_name)
            speed_clamped = max(0.5, min(2.0, float(speed)))
            try:
                samples, sr = kokoro.create(
                    text=cleaned,
                    voice=voice,
                    speed=speed_clamped,
                    lang="en-us"
                )
                return samples, sr
            except Exception as e:
                raise TTSError(f"English synthesis failed on text '{text[:30]}...': {e}")

    def generate_script(
        self,
        script: str,
        voice: str,
        speed: float = 1.0,
        model_name: str = "kokoro-v1.0.onnx",
        language: Optional[str] = None,
        temp_dir: str = "data/temporary",
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancellation_token: Optional[CancellationToken] = None
    ) -> Dict[str, Any]:
        """
        Executes complete long-script generation with chunking, progress updates,
        cancellation support, and chunk concatenation for English and Kannada.
        """
        valid, msg = TextPreprocessor.validate_script(script)
        if not valid:
            raise TTSError(msg)

        chunks = self.chunk_processor.create_chunks(script)
        total_chunks = len(chunks)
        if total_chunks == 0:
            raise TTSError("No valid sentences found in script.")

        os.makedirs(temp_dir, exist_ok=True)
        start_time = time.time()
        completed_audio_parts = []
        
        # 0.25 second pause between chunks
        pause_samples = int(self.sample_rate * 0.25)
        pause_array = np.zeros(pause_samples, dtype=np.float32)

        for i, chunk in enumerate(chunks):
            if cancellation_token and cancellation_token.is_cancelled:
                print("[TTSEngine] Generation cancelled by user.")
                return {
                    "status": "cancelled",
                    "completed_chunks": i,
                    "total_chunks": total_chunks,
                    "audio": None,
                    "sample_rate": self.sample_rate,
                    "elapsed_sec": time.time() - start_time
                }

            if progress_callback:
                status_msg = f"Generating chunk {i + 1} of {total_chunks} ({chunk['word_count']} words)..."
                progress_callback(i, total_chunks, status_msg)

            # Generate chunk with unified routing
            chunk_audio, sr = self.generate_chunk(
                text=chunk["text"],
                voice=voice,
                speed=speed,
                model_name=model_name,
                language=language
            )

            # Save temporary chunk audio file
            chunk_file = os.path.join(temp_dir, f"chunk_{i:04d}.wav")
            try:
                sf.write(chunk_file, chunk_audio, sr)
                chunk["audio_path"] = chunk_file
                chunk["status"] = "done"
                chunk["duration"] = len(chunk_audio) / sr
            except Exception as e:
                print(f"Warning: Could not save chunk cache: {e}")

            completed_audio_parts.append(chunk_audio)
            if i < total_chunks - 1:
                completed_audio_parts.append(pause_array)

        # Concatenate all parts
        if completed_audio_parts:
            final_audio = np.concatenate(completed_audio_parts)
        else:
            final_audio = np.zeros(0, dtype=np.float32)

        total_duration = len(final_audio) / self.sample_rate
        elapsed = time.time() - start_time
        rtf = elapsed / total_duration if total_duration > 0 else 0.0

        if progress_callback:
            progress_callback(total_chunks, total_chunks, f"Completed in {elapsed:.1f}s (RTF: {rtf:.2f}x)")

        return {
            "status": "completed",
            "audio": final_audio,
            "sample_rate": self.sample_rate,
            "duration": total_duration,
            "elapsed_sec": elapsed,
            "real_time_factor": rtf,
            "total_chunks": total_chunks,
            "chunks_metadata": chunks
        }
