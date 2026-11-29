"""
Google Chirp 3: HD Speech Synthesis Engine & 'frifri' Voice Controller.
Supports natural breathing disfluencies, pace control, and markup pause tags.
"""
import os
import io
import re
import numpy as np
import soundfile as sf
from typing import Tuple, Optional, Dict, Any, List
from app.core.exceptions import TTSError
from app.core.configuration import Configuration
from app.tts.script_formatter import ScriptFormatter

# 30 Chirp 3: HD Voice Personas
CHIRP3_PERSONAS: Dict[str, str] = {
    # Key Male Personas
    "Charon": "Male - Warm, reflective, and engaging conversational storyteller",
    "Puck": "Male - Lively, vibrant, and energetic delivery",
    "Fenrir": "Male - Bold, dramatic, and commanding narrative",
    "Orus": "Male - Clear, direct, and balanced explainer",
    "Achird": "Male - Smooth, poised, and approachable",
    "Algenib": "Male - Calm and steady instructional tone",
    "Algieba": "Male - Crisp and articulated business presentation",
    "Alnilam": "Male - Confident and authoritative",
    "Enceladus": "Male - Deep, gentle, and resonant",
    "Iapetus": "Male - Grounded, sincere, and thoughtful",
    "Rasalgethi": "Male - Rich, classic storytelling timbre",
    "Sadachbia": "Male - Upbeat, friendly, and informal",
    "Sadaltager": "Male - Modern documentary narrator",
    "Schedar": "Male - Poised, deliberate, and articulate",
    "Umbriel": "Male - Velvet, close-mic podcast cadence",
    "Zubenelgenubi": "Male - Dignified, deep, and measured",

    # Key Female Personas
    "Aoede": "Female - Expressive, warm, and natural conversational narrator",
    "Kore": "Female - Clear, articulate, and engaging explainer",
    "Leda": "Female - Calm, soothing, and reflective storytelling",
    "Zephyr": "Female - Bright, youthful, and energetic flow",
    "Achernar": "Female - Confident, modern, and poised",
    "Autonoe": "Female - Approachable and friendly chat style",
    "Callirrhoe": "Female - Melodic, gentle, and articulate",
    "Despina": "Female - Clear, crisp, and direct instructional tone",
    "Erinome": "Female - Warm, thoughtful, and authentic delivery",
    "Gacrux": "Female - Classical, composed, and refined",
    "Laomedeia": "Female - Engaging and animated storytelling",
    "Pulcherrima": "Female - Polished and professional podcast voice",
    "Sulafat": "Female - Dignified, clear, and reassuring tone",
    "Vindemiatrix": "Female - Sincere, intimate, and friendly conversationalist"
}

class Chirp3Engine:
    """
    Client engine for Google Cloud Chirp 3: HD Conversational Speech Synthesis.
    Integrates markup pause tags, pace control, and byte-safe chunking.
    """

    def __init__(self):
        self.config = Configuration.get_instance()
        self._client = None
        self.sample_rate = 24000

    def is_available(self) -> bool:
        """Checks if Google Cloud credentials or client library is available."""
        # 1. Check if google.cloud.texttospeech is installed
        try:
            from google.cloud import texttospeech
        except ImportError:
            return False

        # 2. Check for GOOGLE_APPLICATION_CREDENTIALS or gcloud auth
        cred_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        if cred_path and os.path.exists(cred_path):
            return True

        # Check in project config directory
        config_cred = os.path.join(self.config.get_path("base_dir"), "config", "google_credentials.json")
        if os.path.exists(config_cred):
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = config_cred
            return True

        return False

    def get_client(self):
        """Initializes or returns cached Google Cloud Text-to-Speech client."""
        if self._client is not None:
            return self._client

        try:
            from google.cloud import texttospeech
            self._client = texttospeech.TextToSpeechClient()
            return self._client
        except Exception as e:
            raise TTSError(
                f"Google Cloud Chirp 3: HD requires active credentials: {e}\n"
                f"Place your 'google_credentials.json' inside the config/ folder or set GOOGLE_APPLICATION_CREDENTIALS."
            )

    def synthesize_chunk_chirp3(
        self,
        script_markup: str,
        language_code: str = "en-US",
        voice_persona: str = "Charon",
        speaking_rate: float = 1.0
    ) -> Tuple[np.ndarray, int]:
        """
        Synthesizes a single chunk using Chirp 3: HD with markup pause tag support.
        Always uses SynthesisInput(markup=...) to ensure [pause short], [pause], and [pause long]
        are interpreted as acoustic breathing pauses and not spoken as text.
        """
        client = self.get_client()
        from google.cloud import texttospeech

        # Format full Chirp 3: HD voice name: e.g. "en-US-Chirp3-HD-Charon"
        voice_name = f"{language_code}-Chirp3-HD-{voice_persona}"

        # Crucial API rule: MUST use markup= for pause tags
        synthesis_input = texttospeech.SynthesisInput(markup=script_markup)

        voice_params = texttospeech.VoiceSelectionParams(
            language_code=language_code,
            name=voice_name
        )

        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.LINEAR16,
            sample_rate_hertz=self.sample_rate,
            speaking_rate=max(0.25, min(2.0, float(speaking_rate)))
        )

        try:
            response = client.synthesize_speech(
                input=synthesis_input,
                voice=voice_params,
                audio_config=audio_config
            )

            # Convert bytes (WAV/LINEAR16) to float32 numpy array
            audio_data, sr = sf.read(io.BytesIO(response.audio_content), dtype="float32")
            if audio_data.ndim > 1:
                audio_data = np.mean(audio_data, axis=1)

            return audio_data, sr
        except Exception as e:
            raise TTSError(f"Chirp 3: HD synthesis failed for voice {voice_name}: {e}")
