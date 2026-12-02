"""
Voice Cloner for VYROX Voice Studio (OpenVoice V2 Backend).
Handles loading user calibration audio (.wav/.mp3), silence trimming,
OpenVoice V2 speaker embedding extraction, and persistent custom voice storage.
"""
import os
import re
import json
import time
import urllib.request
from typing import Dict, Any, Optional, Callable, Tuple
import numpy as np
import soundfile as sf

from app.core.exceptions import TTSError
from app.tts.openvoice_converter import OpenVoiceV2Converter


OPENVOICE_V2_FILES = [
    {
        "filename": "config.json",
        "url": "https://huggingface.co/myshell-ai/OpenVoiceV2/resolve/main/converter/config.json",
        "min_bytes": 100,
    },
    {
        "filename": "checkpoint.pth",
        "url": "https://huggingface.co/myshell-ai/OpenVoiceV2/resolve/main/converter/checkpoint.pth",
        "min_bytes": 10_000_000,
    },
]


class VoiceCloner:
    """Creates and manages cloned custom voice profiles using OpenVoice V2."""

    def __init__(self, models_dir: str, custom_voices_dir: str):
        self.models_dir = os.path.abspath(models_dir)
        self.custom_voices_dir = os.path.abspath(custom_voices_dir)
        os.makedirs(self.custom_voices_dir, exist_ok=True)
        self.openvoice_dir = os.path.join(self.models_dir, "openvoice_v2")
        self.converter = OpenVoiceV2Converter(self.openvoice_dir)

    def is_converter_ready(self) -> bool:
        return self.converter.is_available()

    @staticmethod
    def sanitize_voice_id(name: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9_]+", "_", (name or "").strip().lower()).strip("_")
        if not slug:
            slug = f"voice_{int(time.time())}"
        if not slug.startswith("custom_"):
            slug = f"custom_{slug}"
        return slug

    @staticmethod
    def load_and_trim_audio(audio_path: str, top_db: float = 28.0) -> Tuple[np.ndarray, int]:
        """Loads a .wav or .mp3 file, converts to mono float32, and trims leading/trailing silence."""
        if not os.path.exists(audio_path):
            raise TTSError(f"Calibration audio file not found: {audio_path}")

        try:
            audio, sr = sf.read(audio_path, dtype="float32", always_2d=True)
        except Exception as e:
            raise TTSError(f"Could not read audio file '{os.path.basename(audio_path)}': {e}")

        # Mix down to mono
        mono = np.mean(audio, axis=1).astype(np.float32)
        if len(mono) == 0:
            raise TTSError("Uploaded audio file is empty.")

        # Frame-energy silence trimming
        frame_len = max(256, int(sr * 0.02))
        hop = frame_len // 2
        peak = float(np.max(np.abs(mono)))
        if peak > 1e-6:
            thresh = peak * (10.0 ** (-top_db / 20.0))
            active_indices = np.where(np.abs(mono) >= thresh)[0]
            if len(active_indices) > 0:
                pad = int(sr * 0.1)
                start = max(0, int(active_indices[0]) - pad)
                end = min(len(mono), int(active_indices[-1]) + pad)
                mono = mono[start:end]

        duration_sec = len(mono) / float(sr)
        if duration_sec < 3.0:
            raise TTSError(
                f"Trimmed speech is too short ({duration_sec:.1f}s). "
                "Please upload a clear 15–45 second voice recording."
            )

        # Normalize peak to 0.90
        max_val = float(np.max(np.abs(mono)))
        if max_val > 0:
            mono = (mono / max_val) * 0.90

        return mono.astype(np.float32), int(sr)

    def create_cloned_voice(
        self,
        character_name: str,
        audio_path: str,
        language_code: str = "en",
        gender: str = "Male",
        style: str = "Cloned Studio Voice",
    ) -> Dict[str, Any]:
        """Extracts OpenVoice V2 speaker embedding and persists `<voice_id>.json` + `<voice_id>_se.npy`."""
        if not self.is_converter_ready():
            raise TTSError(
                "OpenVoice V2 converter weights are not installed yet. "
                "Click 'Download OpenVoice V2' first."
            )

        clean_name = (character_name or "").strip()
        if not clean_name:
            raise TTSError("Please enter a Character Name (e.g., abhi_studio).")

        voice_id = self.sanitize_voice_id(clean_name)
        lang_code = "kn" if (language_code or "").lower().startswith("kn") else "en"

        audio, sr = self.load_and_trim_audio(audio_path)
        duration_sec = round(len(audio) / float(sr), 2)
        se = self.converter.extract_speaker_embedding(audio, sr)

        se_filename = f"{voice_id}_se.npy"
        se_path = os.path.join(self.custom_voices_dir, se_filename)
        np.save(se_path, se)

        meta: Dict[str, Any] = {
            "id": voice_id,
            "name": clean_name,
            "gender": gender if gender in ("Male", "Female") else "Male",
            "language": "Kannada" if lang_code == "kn" else "English",
            "language_code": lang_code,
            "accent": "Cloned (OpenVoice V2)",
            "style": style.strip() or "Cloned Studio Voice",
            "description": f"Custom cloned voice ({duration_sec}s calibration) powered by OpenVoice V2.",
            "popular": True,
            "is_custom": True,
            "se_path": se_path,
            "base_voice": "kn_ravi" if lang_code == "kn" else "am_michael",
            "source_duration_sec": duration_sec,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        if lang_code == "kn":
            meta["language_native"] = "ಕನ್ನಡ"

        json_path = os.path.join(self.custom_voices_dir, f"{voice_id}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)

        return meta

    def delete_custom_voice(self, voice_id: str) -> bool:
        """Removes a custom voice's .json and _se.npy files."""
        json_path = os.path.join(self.custom_voices_dir, f"{voice_id}.json")
        se_path = os.path.join(self.custom_voices_dir, f"{voice_id}_se.npy")
        removed = False
        for p in (json_path, se_path):
            if os.path.exists(p):
                os.remove(p)
                removed = True
        return removed

    def download_openvoice_v2(self, progress_callback: Optional[Callable[[int, str], None]] = None):
        """Downloads OpenVoice V2 config.json and checkpoint.pth into models/openvoice_v2/."""
        os.makedirs(self.openvoice_dir, exist_ok=True)
        for idx, item in enumerate(OPENVOICE_V2_FILES):
            dest = os.path.join(self.openvoice_dir, item["filename"])
            if os.path.exists(dest) and os.path.getsize(dest) >= item["min_bytes"]:
                continue
            tmp_dest = dest + ".tmp"
            for attempt in range(1, 4):
                try:
                    req = urllib.request.Request(item["url"], headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=30) as resp, open(tmp_dest, "wb") as out_f:
                        total = int(resp.headers.get("Content-Length", 0) or 0)
                        downloaded = 0
                        while True:
                            chunk = resp.read(1024 * 128)
                            if not chunk:
                                break
                            out_f.write(chunk)
                            downloaded += len(chunk)
                            if progress_callback and total > 0:
                                pct = int((downloaded / total) * 100)
                                progress_callback(pct, f"Downloading {item['filename']} ({downloaded / 1024 / 1024:.1f}/{total / 1024 / 1024:.1f} MB)...")
                    if os.path.exists(dest):
                        os.remove(dest)
                    os.rename(tmp_dest, dest)
                    break
                except Exception:
                    if os.path.exists(tmp_dest):
                        try:
                            os.remove(tmp_dest)
                        except Exception:
                            pass
                    if attempt == 3:
                        raise
                    time.sleep(1.5 * attempt)
        if progress_callback:
            progress_callback(100, "OpenVoice V2 ready!")
