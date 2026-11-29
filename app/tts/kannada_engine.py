"""
Kannada TTS Engine for VYROX Voice Studio.
Wraps Indic-Tiny-TTS (AI4Bharat SYSPIN Kannada / Matcha-TTS + Vocos)
for high-quality, 100% offline native Kannada speech synthesis at 24kHz.
Supports distinct female and male voices, native pronunciation, and speed control.
"""
import os
import sys
import threading
import numpy as np
import scipy.signal
from typing import Tuple, List, Dict, Any, Optional

from app.core.exceptions import TTSError, VoiceNotFoundError
from app.core.configuration import Configuration

# Curated Kannada Voice Metadata
KANNADA_VOICE_METADATA: Dict[str, Dict[str, Any]] = {
    "kn_deepa": {
        "id": "kn_deepa",
        "internal_voice": "female",
        "name": "Deepa (ದೀಪಾ)",
        "native_name": "ದೀಪಾ",
        "gender": "Female",
        "language": "Kannada",
        "language_code": "kn",
        "language_native": "ಕನ್ನಡ",
        "accent": "Karnataka (Native)",
        "style": "Warm & Natural Narrator",
        "description": "Natural conversational and professional Kannada female voice, ideal for YouTube narration, explainer videos, and podcasts.",
        "popular": True
    },
    "kn_ravi": {
        "id": "kn_ravi",
        "internal_voice": "male",
        "name": "Ravi (ರವಿ)",
        "native_name": "ರವಿ",
        "gender": "Male",
        "language": "Kannada",
        "language_code": "kn",
        "language_native": "ಕನ್ನಡ",
        "accent": "Karnataka (Native)",
        "style": "Storytelling & Documentary",
        "description": "Deep, clear, and engaging Kannada male voice with natural Karnataka cadence, ideal for storytelling and educational content.",
        "popular": True
    },
    "kn_frifri": {
        "id": "kn_frifri",
        "internal_voice": "male",
        "name": "frifri (ಫ್ರಿಫ್ರಿ)",
        "native_name": "ಫ್ರಿಫ್ರಿ",
        "gender": "Male",
        "language": "Kannada",
        "language_code": "kn",
        "language_native": "ಕನ್ನಡ",
        "accent": "Karnataka (Conversational)",
        "style": "Natural Conversational Storyteller",
        "description": "Warm, natural, and expressive Kannada conversational male voice with natural breathing pauses and storytelling cadence.",
        "popular": True,
        "engine_type": "hybrid_chirp3",
        "chirp3_persona": "Puck"
    }
}

class KannadaTTSEngine:
    """Offline Native Kannada Speech Synthesis Engine."""

    def __init__(self, models_dir: Optional[str] = None):
        self.config = Configuration.get_instance()
        base_models_dir = models_dir or self.config.get_path("models_dir")
        self.kannada_model_dir = os.path.abspath(os.path.join(base_models_dir, "kannada"))
        self._lock = threading.Lock()
        self._tts_instance = None
        self.sample_rate = 24000

    def is_model_installed(self) -> bool:
        """Checks if local Kannada model files exist on disk."""
        safetensor_path = os.path.join(self.kannada_model_dir, "model.safetensors")
        return os.path.exists(safetensor_path)

    def is_available(self) -> bool:
        """Alias for is_model_installed()."""
        return self.is_model_installed()

    def load_model(self):
        """Loads and caches the Indic-Tiny-TTS model instance."""
        with self._lock:
            if self._tts_instance is not None:
                return self._tts_instance

            if not self.is_model_installed():
                raise TTSError(
                    f"Kannada TTS model not found in {self.kannada_model_dir}. "
                    "Please verify model files in Settings -> Models."
                )

            # Ensure model vendor code directory is in sys.path
            if self.kannada_model_dir not in sys.path:
                sys.path.insert(0, self.kannada_model_dir)

            try:
                from indic_tiny_tts import TinyTTS
                print(f"[KannadaTTSEngine] Loading local model from: {self.kannada_model_dir}")
                self._tts_instance = TinyTTS.from_pretrained(self.kannada_model_dir)
                self.sample_rate = getattr(self._tts_instance, "sample_rate", 24000)
                return self._tts_instance
            except Exception as e:
                raise TTSError(f"Failed to initialize Kannada TTS engine: {e}")

    def list_voices(self) -> List[Dict[str, Any]]:
        """Returns the curated list of native Kannada voices."""
        return list(KANNADA_VOICE_METADATA.values())

    def get_voice_info(self, voice_id: str) -> Dict[str, Any]:
        """Retrieves metadata for a specific Kannada voice."""
        if voice_id in KANNADA_VOICE_METADATA:
            return KANNADA_VOICE_METADATA[voice_id]
        # Fallback
        return KANNADA_VOICE_METADATA["kn_deepa"]

    def generate_chunk(
        self,
        text: str,
        voice: str = "kn_deepa",
        speed: float = 1.0
    ) -> Tuple[np.ndarray, int]:
        """Synthesizes a chunk of Kannada text to a 24kHz float32 audio buffer."""
        tts = self.load_model()
        cleaned_text = text.strip()
        if not cleaned_text:
            return np.zeros(0, dtype=np.float32), self.sample_rate

        # Resolve internal speaker ("female" or "male")
        meta = KANNADA_VOICE_METADATA.get(voice, {})
        internal_speaker = meta.get("internal_voice", "female")
        if voice in ("female", "male"):
            internal_speaker = voice

        try:
            # Generate raw audio
            wav = tts.synthesize(cleaned_text, voice=internal_speaker)
            
            # Ensure 1D float32 array
            if isinstance(wav, np.ndarray):
                audio = wav.astype(np.float32)
            else:
                audio = np.array(wav, dtype=np.float32)

            # Normalize peak volume to [-0.95, 0.95]
            max_val = np.max(np.abs(audio))
            if max_val > 0.01:
                audio = (audio / max_val) * 0.95

            # Apply speed modulation if speed != 1.0
            speed_clamped = max(0.5, min(2.0, float(speed)))
            if abs(speed_clamped - 1.0) > 0.05 and len(audio) > 100:
                # Time-stretch via resampling without pitch corruption
                target_len = int(len(audio) / speed_clamped)
                audio = scipy.signal.resample(audio, target_len).astype(np.float32)

            return audio, self.sample_rate
        except Exception as e:
            raise TTSError(f"Kannada synthesis error for '{text[:30]}...': {e}")

    def generate_speech(
        self,
        text: str,
        voice: str = "kn_deepa",
        speed: float = 1.0
    ) -> Tuple[np.ndarray, int]:
        """Alias for generate_chunk."""
        return self.generate_chunk(text=text, voice=voice, speed=speed)
