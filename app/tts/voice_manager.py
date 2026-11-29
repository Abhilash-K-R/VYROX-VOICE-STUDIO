"""
Voice Manager for VYROX Voice Studio.
Discovers, catalogs, and categorizes AI voices for English and Kannada (ಕನ್ನಡ).
"""
import os
import numpy as np
from typing import List, Dict, Optional, Any
from app.core.exceptions import VoiceNotFoundError
from app.tts.kannada_engine import KANNADA_VOICE_METADATA

# Detailed voice metadata for English voices (Kokoro v1.0)
ENGLISH_VOICE_METADATA: Dict[str, Dict[str, Any]] = {
    # American Female
    "af_bella": {
        "id": "af_bella", "name": "Bella", "gender": "Female", "language": "English", "language_code": "en",
        "accent": "American", "style": "Warm & Natural Narrator", "popular": True,
        "description": "Warm, natural, and expressive American female voice. Highly engaging for YouTube storytelling."
    },
    "af_sarah": {
        "id": "af_sarah", "name": "Sarah", "gender": "Female", "language": "English", "language_code": "en",
        "accent": "American", "style": "Professional & Articulate", "popular": True,
        "description": "Clear, professional, and articulate corporate or educational female narrator."
    },
    "af_nicole": {
        "id": "af_nicole", "name": "Nicole", "gender": "Female", "language": "English", "language_code": "en",
        "accent": "American", "style": "Casual & Conversational", "popular": False,
        "description": "Youthful, modern, and casual American conversational style."
    },
    "af_sky": {
        "id": "af_sky", "name": "Sky", "gender": "Female", "language": "English", "language_code": "en",
        "accent": "American", "style": "Clear & Youthful", "popular": False,
        "description": "Bright, clear, and energetic tone."
    },
    
    # American Male
    "am_adam": {
        "id": "am_adam", "name": "Adam", "gender": "Male", "language": "English", "language_code": "en",
        "accent": "American", "style": "Authoritative & Confident", "popular": True,
        "description": "Deep, confident, and authoritative American male voice for tech and business videos."
    },
    "am_michael": {
        "id": "am_michael", "name": "Michael", "gender": "Male", "language": "English", "language_code": "en",
        "accent": "American", "style": "Documentary & Storyteller", "popular": True,
        "description": "Resonant, cinematic documentary voice with excellent pacing."
    },
    "am_eric": {
        "id": "am_eric", "name": "Eric", "gender": "Male", "language": "English", "language_code": "en",
        "accent": "American", "style": "Friendly Tech Review", "popular": True,
        "description": "Approachable, conversational tech reviewer cadence."
    },
    "am_onyx": {
        "id": "am_onyx", "name": "Onyx", "gender": "Male", "language": "English", "language_code": "en",
        "accent": "American", "style": "Rich & Cinematic", "popular": True,
        "description": "Deep, resonant, dramatic narration — great for movie trailers, history, and deep-toned video essays."
    },
    "am_frifri": {
        "id": "am_frifri", "name": "frifri", "gender": "Male", "language": "English", "language_code": "en",
        "accent": "Conversational", "style": "Natural Conversational Storyteller", "popular": True,
        "description": "Warm, authentic coffee-chat conversational male voice with natural breathing pauses, spoken contractions, and close-mic podcast warmth.",
        "engine_type": "hybrid_chirp3",
        "chirp3_persona": "Charon"
    },
    
    # British Female
    "bf_emma": {
        "id": "bf_emma", "name": "Emma", "gender": "Female", "language": "English", "language_code": "en",
        "accent": "British", "style": "Refined & Sophisticated", "popular": True,
        "description": "Elegant British female narrator with impeccable diction."
    },

    # British Male
    "bm_george": {
        "id": "bm_george", "name": "George", "gender": "Male", "language": "English", "language_code": "en",
        "accent": "British", "style": "Classic & Distinguished", "popular": True,
        "description": "Distinguished BBC-style classical British male voice."
    }
}

class VoiceManager:
    """Manages voice discovery, cataloging, and retrieval across English and Kannada."""
    
    def __init__(self, voices_dir: str):
        self.voices_dir = os.path.abspath(voices_dir)
        self.voices_bin_path = os.path.join(self.voices_dir, "voices-v1.0.bin")
        self._cached_voices: Optional[List[str]] = None

    def get_voices_bin_path(self) -> str:
        """Returns path to voices-v1.0.bin or raises VoiceNotFoundError."""
        if not os.path.exists(self.voices_bin_path):
            if os.path.exists(self.voices_dir):
                for f in os.listdir(self.voices_dir):
                    if f.endswith(".bin") or f.endswith(".npz"):
                        return os.path.join(self.voices_dir, f)
            raise VoiceNotFoundError(f"Voice embeddings package not found in {self.voices_dir}")
        return self.voices_bin_path

    def list_voices(
        self,
        filter_language: Optional[str] = None,
        filter_gender: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Returns rich list of voice records for the UI.
        filter_language: 'en', 'kn', or None for all.
        filter_gender: 'Female', 'Male', or None for all.
        """
        voices = []

        # 1. Kannada Voices
        if filter_language in (None, "kn", "kannada", "all"):
            for v_id, meta in KANNADA_VOICE_METADATA.items():
                if filter_gender and meta["gender"].lower() != filter_gender.lower():
                    continue
                v_copy = dict(meta)
                v_copy["display_name"] = f"{meta['name']} ({meta['gender']}) - {meta['style']}"
                voices.append(v_copy)

        # 2. English Voices
        if filter_language in (None, "en", "english", "all"):
            for v_id, meta in ENGLISH_VOICE_METADATA.items():
                if filter_gender and meta["gender"].lower() != filter_gender.lower():
                    continue
                v_copy = dict(meta)
                v_copy["display_name"] = f"{meta['name']} ({meta['accent']} {meta['gender']}) - {meta['style']}"
                voices.append(v_copy)

        return voices

    def get_voice_info(self, voice_id: str) -> Dict[str, Any]:
        """Gets metadata for any English or Kannada voice ID."""
        if voice_id in KANNADA_VOICE_METADATA:
            meta = KANNADA_VOICE_METADATA[voice_id]
            res = dict(meta)
            res["display_name"] = f"{meta['name']} ({meta['gender']})"
            return res

        if voice_id in ENGLISH_VOICE_METADATA:
            meta = ENGLISH_VOICE_METADATA[voice_id]
            res = dict(meta)
            res["display_name"] = f"{meta['name']} ({meta['accent']} {meta['gender']})"
            return res

        # Generic fallback
        is_female = voice_id.startswith(("af", "bf", "female", "kn_d"))
        return {
            "id": voice_id,
            "name": voice_id.replace("_", " ").title(),
            "gender": "Female" if is_female else "Male",
            "language": "English",
            "language_code": "en",
            "accent": "Natural",
            "style": "Natural Voice",
            "popular": False,
            "display_name": f"{voice_id.replace('_', ' ').title()}"
        }
