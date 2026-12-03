"""
Voice Cloner for VYROX Voice Studio (OpenVoice V2 Backend).
Handles loading user calibration audio (.wav/.mp3), voiced-only F0 tracking,
dynamic base-voice selection, shared pitch-aligned Kokoro synthesis,
OpenVoice V2 speaker embedding extraction (tgt_se + src_se), and persistence.
"""
import os
import re
import json
import time
import urllib.request
from fractions import Fraction
from typing import Dict, Any, Optional, Callable, Tuple, List
import numpy as np
import scipy.signal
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

# 3 sentences used for dynamic base-voice F0 scanning
BASE_SCAN_SENTENCES: List[str] = [
    "Welcome back to the studio today.",
    "Have you ever wondered how it works?",
    "Let's walk through every step clearly.",
]

# 6 diverse sentences used for eager src_se calibration (matches production path)
SRC_SE_CALIBRATION_SENTENCES: List[str] = [
    "Hey everyone, welcome back! Today we are exploring how modern systems communicate cleanly.",
    "Have you ever noticed how much smoother a conversation feels when pacing stays natural?",
    "Let's check the server logs, verify the endpoint response, and confirm everything is secure.",
    "Wait a second — why did that latency spike happen right after the database migration?",
    "Take a calm breath, focus on the core architecture, and keep every module simple.",
    "In this final step, we test the audio pipeline end to end and export our master track.",
]


def compute_pitch_ratio(target_f0_hz: float, base_f0_hz: float) -> float:
    """Computes clamped pitch ratio r = clamp(target_f0 / base_f0, 2^(-4/12), 2^(4/12))."""
    if target_f0_hz <= 0 or base_f0_hz <= 0:
        return 1.0
    min_r = 2.0 ** (-4.0 / 12.0)
    max_r = 2.0 ** (4.0 / 12.0)
    return max(min_r, min(max_r, float(target_f0_hz) / float(base_f0_hz)))


def apply_rational_pitch_shift(audio: np.ndarray, r: float) -> np.ndarray:
    """
    Shifts pitch by ratio `r` using exact rational resampling:
    resample_poly(audio, up=f.denominator, down=f.numerator).
    r > 1 raises pitch (shortens duration); r < 1 lowers pitch (lengthens duration).
    """
    if len(audio) == 0 or abs(r - 1.0) < 1e-4:
        return audio.astype(np.float32)
    f = Fraction(float(r)).limit_denominator(200)
    shifted = scipy.signal.resample_poly(audio, up=f.denominator, down=f.numerator)
    return shifted.astype(np.float32)


def synthesize_pitch_aligned_base(
    kokoro: Any,
    text: str,
    base_voice_id: str,
    user_speed: float,
    target_f0_hz: float,
    base_f0_hz: float,
    min_kokoro_speed: float = 0.5,
    max_kokoro_speed: float = 2.0,
) -> Tuple[np.ndarray, int, float]:
    """
    Shared base-synthesis + pitch-alignment helper used by BOTH eager src_se calibration
    and production TTS generation so there is zero code-path mismatch:
      1. r = clamp(target_f0_hz / base_f0_hz, 2**(-4/12), 2**(4/12))
      2. effective_speed = clamp(user_speed / r, min_kokoro_speed, max_kokoro_speed)
      3. Kokoro synthesizes at effective_speed
      4. Rational resample_poly shifts pitch by r while restoring target user_speed duration.
    """
    r = compute_pitch_ratio(target_f0_hz, base_f0_hz)
    effective_speed = max(min_kokoro_speed, min(max_kokoro_speed, float(user_speed) / r))
    audio, sr = kokoro.create(
        text=text,
        voice=base_voice_id,
        speed=effective_speed,
        lang="en-us",
    )
    shifted = apply_rational_pitch_shift(audio, r)
    return shifted, int(sr), r


def estimate_median_f0_with_tracker(audio: np.ndarray, sr: int, gender: str = "Male") -> Tuple[float, str]:
    """
    Estimates median voiced fundamental frequency (F0 in Hz) and returns `(f0_hz, tracker_name)`.
    Prefers `librosa.pyin` or `pyworld` if installed; otherwise uses normalized
    autocorrelation with voiced-energy gating and an octave-jump rejection guard.
    """
    if len(audio) < int(sr * 0.1):
        return (125.0 if gender == "Male" else 210.0), "fallback_short"

    fmin = 70.0 if gender == "Male" else 130.0
    fmax = 300.0 if gender == "Male" else 450.0
    fallback_f0 = 125.0 if gender == "Male" else 210.0

    # 1. Try librosa.pyin if available
    try:
        import librosa
        f0, voiced_flag, _ = librosa.pyin(
            audio.astype(np.float32), fmin=fmin, fmax=fmax, sr=sr
        )
        valid = f0[voiced_flag & ~np.isnan(f0)]
        valid = valid[(valid >= fmin) & (valid <= fmax)]
        if len(valid) > 0:
            return float(np.median(valid)), "librosa.pyin"
    except Exception:
        pass

    # 2. Try pyworld if available
    try:
        import pyworld as pw
        x64 = audio.astype(np.float64)
        f0, _ = pw.harvest(x64, sr, f0_floor=fmin, f0_ceil=fmax)
        valid = f0[(f0 >= fmin) & (f0 <= fmax)]
        if len(valid) > 0:
            return float(np.median(valid)), "pyworld"
    except Exception:
        pass

    # 3. SciPy/NumPy autocorrelation fallback with voiced gating + octave-jump guard
    win_len = int(sr * 0.04)
    hop_len = int(sr * 0.01)
    if len(audio) < win_len:
        return fallback_f0, "autocorrelation_guarded"

    min_lag = max(1, int(sr / fmax))
    max_lag = min(win_len - 1, int(sr / fmin))
    if max_lag <= min_lag:
        return fallback_f0, "autocorrelation_guarded"

    rms_vals = []
    frames = []
    for start in range(0, len(audio) - win_len + 1, hop_len):
        frame = audio[start:start + win_len]
        rms = float(np.sqrt(np.mean(frame ** 2)))
        rms_vals.append(rms)
        frames.append(frame)

    if not rms_vals:
        return fallback_f0, "autocorrelation_guarded"

    rms_thresh = max(1e-4, float(np.percentile(rms_vals, 35)) * 0.8)
    hann = np.hanning(win_len).astype(np.float32)
    f0_candidates = []

    for frame, rms in zip(frames, rms_vals):
        if rms < rms_thresh:
            continue
        w_frame = (frame - np.mean(frame)) * hann
        ac = np.correlate(w_frame, w_frame, mode="full")[win_len - 1:]
        if ac[0] <= 1e-8:
            continue
        ac_norm = ac / ac[0]
        segment = ac_norm[min_lag:max_lag + 1]
        best_rel = int(np.argmax(segment))
        peak_corr = float(segment[best_rel])
        if peak_corr < 0.45:
            continue
        lag = min_lag + best_rel
        # Parabolic interpolation for sub-sample lag precision
        if 0 < best_rel < len(segment) - 1:
            y0, y1, y2 = segment[best_rel - 1], segment[best_rel], segment[best_rel + 1]
            denom = 2.0 * (y0 - 2.0 * y1 + y2)
            if abs(denom) > 1e-9:
                lag = lag + (y0 - y2) / denom
        hz = float(sr) / float(lag)
        if fmin <= hz <= fmax:
            f0_candidates.append(hz)

    if not f0_candidates:
        return fallback_f0, "autocorrelation_guarded"

    # Octave-jump rejection guard: reject ~2x or ~0.5x outliers relative to local median
    arr = np.array(f0_candidates, dtype=np.float64)
    med = float(np.median(arr))
    guarded = arr[(arr >= 0.65 * med) & (arr <= 1.55 * med)]
    if len(guarded) > 0:
        return float(np.median(guarded)), "autocorrelation_guarded"
    return med, "autocorrelation_guarded"


def estimate_median_f0(audio: np.ndarray, sr: int, gender: str = "Male") -> float:
    """Estimates median voiced fundamental frequency (F0 in Hz)."""
    f0_hz, _ = estimate_median_f0_with_tracker(audio, sr, gender=gender)
    return f0_hz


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

        mono = np.mean(audio, axis=1).astype(np.float32)
        if len(mono) == 0:
            raise TTSError("Uploaded audio file is empty.")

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

        max_val = float(np.max(np.abs(mono)))
        if max_val > 0:
            mono = (mono / max_val) * 0.90

        return mono.astype(np.float32), int(sr)

    @staticmethod
    def select_best_base_voice(
        kokoro: Any,
        target_f0_hz: float,
        gender: str = "Male",
        cache_path: Optional[str] = None,
        voices_mtime: str = "0",
        expected_tracker: Optional[str] = None,
    ) -> Tuple[str, float]:
        """
        Dynamically scans all matching-gender speaker keys in `voices-v1.0.bin`
        (`am_*`/`bm_*` for Male, `af_*`/`bf_*` for Female), measures each candidate's
        median F0 across 3 calibration sentences, and selects the closest base voice.
        Cache keys use `"{tracker}|{voices_mtime}|{voice_id}"`.
        """
        prefixes = ("am_", "bm_") if gender == "Male" else ("af_", "bf_")
        candidates = sorted([k for k in kokoro.voices.keys() if k.startswith(prefixes)])
        if not candidates:
            fallback = "am_michael" if gender == "Male" else "af_bella"
            return fallback, (125.0 if gender == "Male" else 210.0)

        cache_data: Dict[str, float] = {}
        if cache_path and os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    # Only accept flat string-keyed entries ("{tracker}|{mtime}|{vid}": float)
                    cache_data = {k: float(v) for k, v in loaded.items() if isinstance(v, (int, float)) and "|" in k}
            except Exception:
                cache_data = {}

        cache_dirty = False
        best_id = candidates[0]
        best_f0 = 125.0 if gender == "Male" else 210.0
        best_diff = float("inf")
        active_tracker = expected_tracker

        scan_text = " ".join(BASE_SCAN_SENTENCES)
        for vid in candidates:
            cache_key = f"{active_tracker}|{voices_mtime}|{vid}" if active_tracker else None
            if cache_key and cache_key in cache_data:
                med_f0 = float(cache_data[cache_key])
            else:
                combined, sr_val = kokoro.create(text=scan_text, voice=vid, speed=1.0, lang="en-us")
                med_f0, measured_tracker = estimate_median_f0_with_tracker(combined, sr_val, gender=gender)
                active_tracker = measured_tracker
                cache_key = f"{active_tracker}|{voices_mtime}|{vid}"
                cache_data[cache_key] = round(med_f0, 2)
                cache_dirty = True

            diff = abs(med_f0 - target_f0_hz)
            if diff < best_diff:
                best_diff = diff
                best_id = vid
                best_f0 = med_f0

        if cache_dirty and cache_path:
            try:
                os.makedirs(os.path.dirname(cache_path), exist_ok=True)
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump(cache_data, f, indent=2)
            except Exception:
                pass

        return best_id, round(best_f0, 2)

    def _compute_eager_src_se(
        self,
        kokoro: Any,
        base_voice_id: str,
        target_f0_hz: float,
        base_f0_hz: float,
    ) -> np.ndarray:
        """
        Synthesizes 6 diverse calibration sentences through the shared
        `synthesize_pitch_aligned_base` helper and averages their extracted
        OpenVoice V2 embeddings with a plain mean (no L2 normalization).
        """
        embs = []
        for sent in SRC_SE_CALIBRATION_SENTENCES:
            audio, sr, _ = synthesize_pitch_aligned_base(
                kokoro=kokoro,
                text=sent,
                base_voice_id=base_voice_id,
                user_speed=1.0,
                target_f0_hz=target_f0_hz,
                base_f0_hz=base_f0_hz,
            )
            embs.append(self.converter.extract_speaker_embedding(audio, sr))
        return np.mean(np.stack(embs, axis=0), axis=0).astype(np.float32)

    def create_cloned_voice(
        self,
        character_name: str,
        audio_path: str,
        language_code: str = "en",
        gender: str = "Male",
        style: str = "Cloned Studio Voice",
        kokoro: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Extracts plain-mean tgt_se from reference audio, estimates voiced F0,
        dynamically selects the closest base voice (for English), eagerly computes
        pitch-aligned src_se, and persists `<voice_id>.json`, `_se.npy`, `_src_se.npy`.
        """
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
        norm_gender = gender if gender in ("Male", "Female") else "Male"

        audio, sr = self.load_and_trim_audio(audio_path)
        duration_sec = round(len(audio) / float(sr), 2)

        # 1. Reference tgt_se (plain mean over overlapping windows, NO pitch shift, NO L2 norm)
        tgt_se = self.converter.extract_speaker_embedding(audio, sr)
        raw_target_f0, f0_tracker = estimate_median_f0_with_tracker(audio, sr, gender=norm_gender)
        target_f0_hz = round(raw_target_f0, 2)

        se_path = os.path.join(self.custom_voices_dir, f"{voice_id}_se.npy")
        np.save(se_path, tgt_se)

        # 2. Dynamic base-voice scan & eager src_se calibration
        base_voice_id = ("kn_ravi" if norm_gender == "Male" else "kn_deepa") if lang_code == "kn" else ("am_michael" if norm_gender == "Male" else "af_bella")
        base_f0_hz = target_f0_hz
        pitch_ratio_r = 1.0
        src_se_path = ""

        if lang_code == "en" and kokoro is not None:
            cache_file = os.path.join(self.custom_voices_dir, "base_f0_cache.json")
            voices_bin = os.path.join(os.path.dirname(self.models_dir), "voices", "voices-v1.0.bin")
            voices_mtime = str(int(os.path.getmtime(voices_bin))) if os.path.exists(voices_bin) else "0"
            base_voice_id, base_f0_hz = self.select_best_base_voice(
                kokoro=kokoro,
                target_f0_hz=target_f0_hz,
                gender=norm_gender,
                cache_path=cache_file,
                voices_mtime=voices_mtime,
                expected_tracker=f0_tracker,
            )
            pitch_ratio_r = round(compute_pitch_ratio(target_f0_hz, base_f0_hz), 6)
            src_se = self._compute_eager_src_se(
                kokoro=kokoro,
                base_voice_id=base_voice_id,
                target_f0_hz=target_f0_hz,
                base_f0_hz=base_f0_hz,
            )
            src_se_path = os.path.join(self.custom_voices_dir, f"{voice_id}_src_se.npy")
            np.save(src_se_path, src_se)

        print(
            f"[VoiceCloner] Created '{voice_id}' | f0_tracker={f0_tracker} | "
            f"base={base_voice_id} ({base_f0_hz} Hz) -> target={target_f0_hz} Hz | r={pitch_ratio_r}"
        )

        meta: Dict[str, Any] = {
            "id": voice_id,
            "name": clean_name,
            "gender": norm_gender,
            "language": "Kannada" if lang_code == "kn" else "English",
            "language_code": lang_code,
            "accent": "Cloned (OpenVoice V2)",
            "style": style.strip() or "Cloned Studio Voice",
            "description": f"Custom cloned voice ({duration_sec}s calibration) powered by OpenVoice V2.",
            "popular": True,
            "is_custom": True,
            "se_path": se_path,
            "src_se_path": src_se_path,
            "base_voice": base_voice_id,
            "base_voice_id": base_voice_id,
            "base_f0_hz": base_f0_hz,
            "target_f0_hz": target_f0_hz,
            "pitch_ratio_r": pitch_ratio_r,
            "f0_tracker": f0_tracker,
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
        """Removes a custom voice's .json, _se.npy, and _src_se.npy files."""
        json_path = os.path.join(self.custom_voices_dir, f"{voice_id}.json")
        se_path = os.path.join(self.custom_voices_dir, f"{voice_id}_se.npy")
        src_se_path = os.path.join(self.custom_voices_dir, f"{voice_id}_src_se.npy")
        removed = False
        for p in (json_path, se_path, src_se_path):
            if os.path.exists(p):
                os.remove(p)
                removed = True
        return removed

    def download_openvoice_v2(self, progress_callback: Optional[Callable[[int, str], None]] = None):
        """Downloads OpenVoice V2 config.json and checkpoint.pth into models/openvoice_v2/."""
        os.makedirs(self.openvoice_dir, exist_ok=True)
        for item in OPENVOICE_V2_FILES:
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
