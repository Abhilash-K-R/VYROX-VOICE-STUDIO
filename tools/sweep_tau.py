"""
Dev-only script: renders one test sentence with a saved custom cloned voice
at tau = 0.1, 0.3, and 0.5 into data/temporary/tau_sweep/ for listening comparison.
Excluded from dist/.
"""
import os
import sys
import argparse
import soundfile as sf

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.core.configuration import Configuration
from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine


def main():
    parser = argparse.ArgumentParser(description="Sweep OpenVoice V2 tau values for a custom voice.")
    parser.add_argument("voice_id", help="Custom voice ID (e.g., custom_abhi_studio)")
    parser.add_argument(
        "--text",
        default="Welcome back to Codvexa Vyrox! Today we are checking how an API connects to a database.",
        help="Test sentence to render",
    )
    args = parser.parse_args()

    out_dir = os.path.join(ROOT_DIR, "data", "temporary", "tau_sweep")
    os.makedirs(out_dir, exist_ok=True)

    cfg = Configuration(root_dir=ROOT_DIR)
    mm = ModelManager(cfg.get_path("models_dir"))
    vm = VoiceManager(cfg.get_path("voices_dir"))
    engine = TTSEngine(mm, vm)

    for tau in (0.1, 0.3, 0.5):
        audio, sr = engine.generate_chunk(args.text, voice=args.voice_id, speed=1.0, tau=tau)
        out_path = os.path.join(out_dir, f"{args.voice_id}_tau_{str(tau).replace('.', '_')}.wav")
        sf.write(out_path, audio, sr)
        print(f"[OK] tau={tau} -> {out_path} ({len(audio) / sr:.2f}s)")


if __name__ == "__main__":
    main()
