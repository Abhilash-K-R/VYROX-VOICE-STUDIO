"""
Dev-only helper: renders candidate respellings of 'API' (and IPA if supported)
with Kokoro-82M to WAV files so we can audition the cleanest pronunciation.
Excluded from dist/.
"""
import os
import sys
import soundfile as sf

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.core.configuration import Configuration
from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine


def main():
    out_dir = os.path.join(ROOT_DIR, "data", "temporary", "api_pronunciation_test")
    os.makedirs(out_dir, exist_ok=True)

    cfg = Configuration(root_dir=ROOT_DIR)
    mm = ModelManager(cfg.get_path("models_dir"))
    vm = VoiceManager(cfg.get_path("voices_dir"))
    engine = TTSEngine(mm, vm)
    kokoro = engine.load_model()

    candidates = [
        ("A_P_I", "How an A P I connects to a modern database.", False),
        ("Ay_P_I", "How an Ay P I connects to a modern database.", False),
        ("Eh_P_I", "How an Eh P I connects to a modern database.", False),
        ("Ey_Pee_Eye", "How an Ey Pee Eye connects to a modern database.", False),
        ("IPA_eipi_ai", "ˌeɪpiˈaɪ", True),
    ]

    for label, text, is_phonemes in candidates:
        out_path = os.path.join(out_dir, f"{label}.wav")
        try:
            audio, sr = kokoro.create(
                text=text,
                voice="am_michael",
                speed=1.0,
                lang="en-us",
                is_phonemes=is_phonemes,
            )
            sf.write(out_path, audio, sr)
            print(f"[OK] {label} -> {out_path} ({len(audio) / sr:.2f}s)")
        except Exception as e:
            print(f"[SKIP] {label} failed: {e}")


if __name__ == "__main__":
    main()
