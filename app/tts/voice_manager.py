"""
Voice Manager for VYROX Voice Studio.
Discovers, catalogs, and categorizes AI voices from local voice packages.
"""
import os
import numpy as np
from typing import List, Dict, Optional, Any
from app.core.exceptions import VoiceNotFoundError

# Detailed voice metadata for Kokoro v1.0 English voices
VOICE_METADATA: Dict[str, Dict[str, str]] = {
    # American Female
    "af_bella": {"name": "Bella", "gender": "Female", "accent": "American", "style": "Warm & Natural Narrator", "popular": True},
    "af_sarah": {"name": "Sarah", "gender": "Female", "accent": "American", "style": "Professional & Articulate", "popular": True},
    "af_nicole": {"name": "Nicole", "gender": "Female", "accent": "American", "style": "Casual & Conversational", "popular": False},
    "af_sky": {"name": "Sky", "gender": "Female", "accent": "American", "style": "Clear & Youthful", "popular": False},
    "af_alloy": {"name": "Alloy", "gender": "Female", "accent": "American", "style": "Energetic & Direct", "popular": False},
    "af_jessica": {"name": "Jessica", "gender": "Female", "accent": "American", "style": "Friendly & Engaging", "popular": False},
    "af_river": {"name": "River", "gender": "Female", "accent": "American", "style": "Calm & Relaxed", "popular": False},
    "af_kore": {"name": "Kore", "gender": "Female", "accent": "American", "style": "Storyteller & Expressive", "popular": False},
    
    # American Male
    "am_adam": {"name": "Adam", "gender": "Male", "accent": "American", "style": "Authoritative & Confident", "popular": True},
    "am_michael": {"name": "Michael", "gender": "Male", "accent": "American", "style": "Deep & Documentary", "popular": True},
    "am_echo": {"name": "Echo", "gender": "Male", "accent": "American", "style": "Polished & Radio", "popular": False},
    "am_eric": {"name": "Eric", "gender": "Male", "accent": "American", "style": "Friendly & Tech Review", "popular": True},
    "am_liam": {"name": "Liam", "gender": "Male", "accent": "American", "style": "Modern & Dynamic", "popular": False},
    "am_onyx": {"name": "Onyx", "gender": "Male", "accent": "American", "style": "Rich & Cinematic", "popular": False},
    "am_puck": {"name": "Puck", "gender": "Male", "accent": "American", "style": "Playful & Vibrant", "popular": False},
    "am_fenrir": {"name": "Fenrir", "gender": "Male", "accent": "American", "style": "Bold & Epic", "popular": False},

    # British Female
    "bf_emma": {"name": "Emma", "gender": "Female", "accent": "British", "style": "Refined & Sophisticated", "popular": True},
    "bf_isabella": {"name": "Isabella", "gender": "Female", "accent": "British", "style": "Graceful & Eloquent", "popular": True},
    "bf_alice": {"name": "Alice", "gender": "Female", "accent": "British", "style": "Gentle & Clear", "popular": False},
    "bf_lily": {"name": "Lily", "gender": "Female", "accent": "British", "style": "Melodic & Bright", "popular": False},

    # British Male
    "bm_george": {"name": "George", "gender": "Male", "accent": "British", "style": "Classic & Distinguished", "popular": True},
    "bm_fable": {"name": "Fable", "gender": "Male", "accent": "British", "style": "Literary & Atmospheric", "popular": False},
    "bm_lewis": {"name": "Lewis", "gender": "Male", "accent": "British", "style": "Scholarly & Composed", "popular": False},
    "bm_daniel": {"name": "Daniel", "gender": "Male", "accent": "British", "style": "Modern British Professional", "popular": True},
}

class VoiceManager:
    """Manages voice discovery, cataloging, and retrieval."""
    
    def __init__(self, voices_dir: str):
        self.voices_dir = os.path.abspath(voices_dir)
        self.voices_bin_path = os.path.join(self.voices_dir, "voices-v1.0.bin")
        self._cached_voices: Optional[List[str]] = None

    def get_voices_bin_path(self) -> str:
        """Returns path to voices-v1.0.bin or raises VoiceNotFoundError."""
        if not os.path.exists(self.voices_bin_path):
            # Check any .bin or .npz in voices_dir
            if os.path.exists(self.voices_dir):
                for f in os.listdir(self.voices_dir):
                    if f.endswith(".bin") or f.endswith(".npz"):
                        return os.path.join(self.voices_dir, f)
            raise VoiceNotFoundError(f"Voice embeddings package not found in {self.voices_dir}")
        return self.voices_bin_path

    def get_installed_voice_ids(self) -> List[str]:
        """Loads and returns voice IDs from the voice binary."""
        if self._cached_voices is not None:
            return self._cached_voices
            
        try:
            bin_path = self.get_voices_bin_path()
            data = np.load(bin_path)
            self._cached_voices = list(sorted(data.keys()))
            return self._cached_voices
        except Exception as e:
            # Fallback to predefined English voices
            print(f"Warning: Could not load voices from binary: {e}")
            return list(VOICE_METADATA.keys())

    def list_voices(self, filter_accent: Optional[str] = None, filter_gender: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns rich list of voice records for the UI."""
        installed_ids = self.get_installed_voice_ids()
        voices = []
        
        for voice_id in installed_ids:
            # Focus on English voices (af, am, bf, bm)
            prefix = voice_id[:2]
            if prefix not in ("af", "am", "bf", "bm"):
                continue
                
            meta = VOICE_METADATA.get(voice_id, {
                "name": voice_id.replace("_", " ").title(),
                "gender": "Female" if voice_id.startswith(("af", "bf")) else "Male",
                "accent": "British" if voice_id.startswith(("bf", "bm")) else "American",
                "style": "Natural Voice",
                "popular": False
            })
            
            if filter_accent and meta["accent"].lower() != filter_accent.lower():
                continue
            if filter_gender and meta["gender"].lower() != filter_gender.lower():
                continue
                
            voices.append({
                "id": voice_id,
                "name": meta["name"],
                "gender": meta["gender"],
                "accent": meta["accent"],
                "style": meta["style"],
                "popular": meta.get("popular", False),
                "display_name": f"{meta['name']} ({meta['accent']} {meta['gender']}) - {meta['style']}"
            })
            
        return voices

    def get_voice_info(self, voice_id: str) -> Dict[str, Any]:
        """Gets metadata for a specific voice ID."""
        meta = VOICE_METADATA.get(voice_id, {
            "name": voice_id.replace("_", " ").title(),
            "gender": "Female" if voice_id.startswith(("af", "bf")) else "Male",
            "accent": "British" if voice_id.startswith(("bf", "bm")) else "American",
            "style": "Natural Voice",
            "popular": False
        })
        return {
            "id": voice_id,
            "name": meta["name"],
            "gender": meta["gender"],
            "accent": meta["accent"],
            "style": meta["style"],
            "popular": meta.get("popular", False),
            "display_name": f"{meta['name']} ({meta['accent']} {meta['gender']})"
        }
