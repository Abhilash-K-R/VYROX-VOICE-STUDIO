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

from app.core.configuration import Configuration
from app.core.exceptions import TTSError, ModelNotFoundError, VoiceNotFoundError
from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.text_preprocessor import TextPreprocessor
from app.tts.chunk_processor import ChunkProcessor
from app.tts.kannada_engine import KannadaTTSEngine
from app.tts.script_formatter import ScriptFormatter
from app.tts.chirp3_engine import Chirp3Engine
from app.tts.openvoice_converter import OpenVoiceV2Converter
from app.tts.voice_cloner import synthesize_pitch_aligned_base
from app.audio.processor import AudioProcessor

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
        
        # Chirp 3: HD Engine
        self.chirp3_engine = Chirp3Engine()

        # OpenVoice V2 Tone-Color Converter (lazy-loaded for custom_* cloned voices)
        self.openvoice_converter = OpenVoiceV2Converter(
            os.path.join(model_manager.models_dir, "openvoice_v2")
        )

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
        if v.startswith("custom_"):
            info = self.voice_manager.get_voice_info(voice)
            return info.get("language_code") == "kn"
        return v.startswith("kn_") or v in ("female", "male", "deepa", "ravi")

    def is_frifri_voice(self, voice: str) -> bool:
        """Checks if selected voice is the 'frifri' conversational storyteller voice."""
        v = (voice or "").lower().strip()
        return "frifri" in v

    def _resolve_kokoro_voice(self, kokoro: kokoro_onnx.Kokoro, voice: str, is_frifri: bool):
        """Returns a Kokoro voice ID or a blended embedding for 'frifri'."""
        if not is_frifri:
            return voice
        try:
            if "am_michael" in kokoro.voices and "am_onyx" in kokoro.voices:
                return (
                    0.75 * kokoro.get_voice_style("am_michael")
                    + 0.25 * kokoro.get_voice_style("am_onyx")
                ).astype(np.float32)
        except Exception:
            pass
        return "am_michael"

    def generate_chunk(
        self,
        text: str,
        voice: str,
        speed: float = 1.0,
        model_name: str = "kokoro-v1.0.onnx",
        language: Optional[str] = None,
        tau: Optional[float] = None,
    ) -> Tuple[np.ndarray, int]:
        """Synthesizes speech for a single piece of text."""
        is_frifri = self.is_frifri_voice(voice)

        # Apply phonetic dictionary, timestamp normalization, markdown strip, and contractions
        cleaned = ScriptFormatter.format_script(text, naturalize=is_frifri)

        if not cleaned:
            return np.zeros(0, dtype=np.float32), self.sample_rate

        # Determine language (explicit or inferred)
        detected_lang = language or ("kn" if self.is_kannada_voice(voice) or TextPreprocessor.detect_language(cleaned) == "kn" else "en")

        # 1. Chirp 3: HD Cloud synthesis if available for frifri
        if is_frifri and self.chirp3_engine.is_available():
            try:
                chirp_locale = "kn-IN" if detected_lang == "kn" else "en-US"
                chirp_persona = "Puck" if detected_lang == "kn" else "Charon"
                return self.chirp3_engine.synthesize_chunk_chirp3(
                    script_markup=cleaned,
                    language_code=chirp_locale,
                    voice_persona=chirp_persona,
                    speaking_rate=speed
                )
            except Exception as e:
                print(f"[TTSEngine] Chirp 3 HD Cloud synthesis bypassed, falling back to local studio: {e}")

        # 2. Local Studio Synthesis (Offline)
        cleaned = ScriptFormatter.convert_pause_tags_for_offline(cleaned)

        is_custom = (voice or "").lower().strip().startswith("custom_")
        custom_info = self.voice_manager.get_voice_info(voice) if is_custom else {}
        base_voice = custom_info.get("base_voice_id", custom_info.get("base_voice", voice)) if is_custom else voice

        cfg = Configuration.get_instance()
        use_legacy = bool(cfg.get("tts.use_legacy_clone_pipeline", False))
        effective_tau = float(tau if tau is not None else cfg.get("tts.openvoice_tau", 0.3))

        if detected_lang == "kn" or self.is_kannada_voice(voice):
            target_voice = "male" if is_frifri else base_voice
            samples, sr = self.kannada_engine.generate_chunk(cleaned, voice=target_voice, speed=speed)
        else:
            kokoro = self.load_model(model_name)
            if is_custom and not use_legacy:
                target_f0 = float(custom_info.get("target_f0_hz", 0.0) or 0.0)
                base_f0 = float(custom_info.get("base_f0_hz", 0.0) or 0.0)
                try:
                    samples, sr, _ = synthesize_pitch_aligned_base(
                        kokoro=kokoro,
                        text=cleaned,
                        base_voice_id=base_voice,
                        user_speed=speed,
                        target_f0_hz=target_f0,
                        base_f0_hz=base_f0,
                    )
                except Exception as e:
                    raise TTSError(f"English synthesis failed on text '{text[:30]}...': {e}")
            else:
                effective_speed = float(speed) * 0.96 if is_frifri else float(speed)
                speed_clamped = max(0.5, min(2.0, effective_speed))

                actual_voice = self._resolve_kokoro_voice(kokoro, base_voice, is_frifri)
                try:
                    samples, sr = kokoro.create(
                        text=cleaned,
                        voice=actual_voice,
                        speed=speed_clamped,
                        lang="en-us"
                    )
                except Exception as e:
                    raise TTSError(f"English synthesis failed on text '{text[:30]}...': {e}")

        # 3. OpenVoice V2 Tone-Color Conversion for custom_* cloned voices
        if is_custom and len(samples) > 0:
            se_path = custom_info.get("se_path")
            if not se_path or not os.path.exists(se_path):
                raise TTSError(f"Cloned speaker embedding missing for '{voice}'.")
            if not self.openvoice_converter.is_available():
                raise TTSError(
                    "OpenVoice V2 converter weights are not downloaded. "
                    "Open the Voice Clone tab to download them."
                )
            target_se = np.load(se_path)
            src_se = None
            src_se_path = custom_info.get("src_se_path", "")
            if not use_legacy and src_se_path and os.path.exists(src_se_path):
                src_se = np.load(src_se_path)
            samples = self.openvoice_converter.convert_tone_color(
                samples, sr, target_se, src_se=src_se, tau=effective_tau
            )

        return samples, sr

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

            chunk_audio = AudioProcessor.apply_fade(
                chunk_audio, fade_in_ms=10, fade_out_ms=15, sample_rate=sr
            )
            completed_audio_parts.append(chunk_audio)
            if i < total_chunks - 1:
                pause_sec = float(chunk.get("pause_after_sec", 0.25))
                if pause_sec > 0:
                    use_breath = bool(Configuration.get_instance().get("tts.enable_breath_pauses", True))
                    if use_breath:
                        completed_audio_parts.append(
                            AudioProcessor.create_breath_pause(pause_sec, self.sample_rate, seed=100 + i)
                        )
                    else:
                        completed_audio_parts.append(
                            AudioProcessor.create_silence(pause_sec, self.sample_rate)
                        )

        # Concatenate all parts & apply broadcast Studio EQ + soft limiter
        if completed_audio_parts:
            final_audio = np.concatenate(completed_audio_parts)
            final_audio = AudioProcessor.apply_studio_eq(final_audio, sample_rate=self.sample_rate)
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
