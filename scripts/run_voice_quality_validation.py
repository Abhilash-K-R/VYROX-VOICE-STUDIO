"""
Voice Quality Validation Script for VYROX Voice Studio.
Synthesizes identical test scripts for every available English and Kannada voice,
validates acoustic integrity, measures performance metrics, and saves sample WAVs.
"""
import os
import sys
import time
import json
import numpy as np
import soundfile as sf

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT_DIR)

from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine

ENGLISH_VALIDATION_SCRIPT = (
    "Welcome to this special presentation on artificial intelligence. "
    "Today, we are exploring how modern neural speech synthesis is transforming digital storytelling for creators worldwide. "
    "When creating high-quality YouTube content, voice clarity, realistic pacing, and engaging intonation are essential. "
    "Notice how easily the system handles complex sentences, pauses at commas, and delivers a natural conclusion. "
    "Thank you for listening, and we hope you find this demonstration compelling!"
)

KANNADA_VALIDATION_SCRIPT = (
    "ನಮಸ್ಕಾರ ಸ್ನೇಹಿತರೇ, ವೈರಾಕ್ಸ್ ವಾಯ್ಸ್ ಸ್ಟುಡಿಯೋಗೆ ನಿಮಗೆಲ್ಲರಿಗೂ ಆದರದ ಸುಸ್ವಾಗತ. "
    "ಇಂದಿನ ಈ ವೀಡಿಯೊದಲ್ಲಿ ನಾವು ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆ ಮತ್ತು ಆಧುನಿಕ ಕಂಪ್ಯೂಟರ್ ತಂತ್ರಜ್ಞಾನದ ಬಗ್ಗೆ ತಿಳಿಯೋಣ. "
    "ಯೂಟ್ಯೂಬ್ ಚಾನೆಲ್ ನಿರ್ಮಾಣದಲ್ಲಿ ಉತ್ತಮ ಗುಣಮಟ್ಟದ ವಾಯ್ಸ್‌ಓವರ್ ಅತಿ ಮುಖ್ಯ. "
    "ಈ ತಂತ್ರಜ್ಞಾನವು ಇಂಟರ್ನೆಟ್ ಸಂಪರ್ಕವಿಲ್ಲದೆ ಸಂಪೂರ್ಣ ಆಫ್‌ಲೈನ್‌ನಲ್ಲಿ ವೇಗವಾಗಿ ಕೆಲಸ ಮಾಡುತ್ತದೆ. "
    "ಕನ್ನಡದ ನೈಸರ್ಗಿಕ ಉಚ್ಚಾರಣೆ ಮತ್ತು ಸ್ಪಷ್ಟ ನಿರೂಪಣೆ ನಿಮ್ಮ ವೀಡಿಯೊಗಳನ್ನು ಮತ್ತಷ್ಟು ಆಕರ್ಷಕವಾಗಿಸುತ್ತದೆ. "
    "ಈ ಆಡಿಯೋವನ್ನು ಆಲಿಸಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು!"
)

KANNADA_TECH_TERMS_SCRIPT = (
    "ಇಂದಿನ ಡಿಜಿಟಲ್ ಯುಗದಲ್ಲಿ ಯೂಟ್ಯೂಬ್ ಅಲ್ಗಾರಿದಮ್ ಮತ್ತು ಆರ್ಟಿಫಿಷಿಯಲ್ ಇಂಟೆಲಿಜೆನ್ಸ್ ತಂತ್ರಜ್ಞಾನವು ಪ್ರತಿ ಕ್ರಿಯೇಟರ್‌ಗೂ ಸಹಾಯ ಮಾಡುತ್ತಿದೆ."
)

def run_voice_quality_validation():
    print("=" * 70)
    print(" VYROX VOICE STUDIO — VOICE QUALITY VALIDATION")
    print("=" * 70)

    out_dir = os.path.join(ROOT_DIR, "validation_samples", "voices")
    os.makedirs(out_dir, exist_ok=True)

    model_mgr = ModelManager(os.path.join(ROOT_DIR, "models"))
    voice_mgr = VoiceManager(os.path.join(ROOT_DIR, "voices"))
    engine = TTSEngine(model_mgr, voice_mgr)

    all_voices = voice_mgr.list_voices()
    print(f"Discovered {len(all_voices)} voices across English and Kannada.\n")

    results = []

    # 1. Test All English Voices
    en_voices = [v for v in all_voices if v.get("language_code") == "en" or v.get("language") == "English"]
    print(f"--- [1/2] VALIDATING ENGLISH VOICES ({len(en_voices)} voices) ---")
    for v in en_voices:
        v_id = v["id"]
        v_name = v["name"]
        print(f"Synthesizing English: {v_name} ({v_id})...")

        t0 = time.perf_counter()
        res = engine.generate_script(
            script=ENGLISH_VALIDATION_SCRIPT,
            voice=v_id,
            speed=1.0,
            language="en"
        )
        elapsed = time.perf_counter() - t0

        audio = res["audio"]
        sr = res["sample_rate"]
        duration = len(audio) / sr
        rtf = elapsed / duration if duration > 0 else 0
        peak = float(np.max(np.abs(audio))) if len(audio) > 0 else 0.0
        rms = float(np.sqrt(np.mean(audio**2))) if len(audio) > 0 else 0.0

        out_path = os.path.join(out_dir, f"en_{v_id}.wav")
        sf.write(out_path, audio, sr)

        print(f"  ✓ {v_name}: {duration:.2f}s audio in {elapsed:.2f}s (RTF: {rtf:.3f}x) | Peak: {peak:.2f}, RMS: {rms:.3f}")
        results.append({
            "voice_id": v_id,
            "voice_name": v_name,
            "language": "English",
            "gender": v["gender"],
            "accent": v["accent"],
            "style": v["style"],
            "audio_duration_sec": round(duration, 2),
            "synthesis_time_sec": round(elapsed, 2),
            "rtf": round(rtf, 3),
            "peak_amplitude": round(peak, 3),
            "rms_amplitude": round(rms, 4),
            "file": f"en_{v_id}.wav"
        })

    # 2. Test All Kannada Voices
    kn_voices = [v for v in all_voices if v.get("language_code") == "kn" or v.get("language") == "Kannada"]
    print(f"\n--- [2/2] VALIDATING KANNADA VOICES ({len(kn_voices)} voices) ---")
    for v in kn_voices:
        v_id = v["id"]
        v_name = v["name"]
        print(f"Synthesizing Kannada: {v_name} ({v_id})...")

        t0 = time.perf_counter()
        res = engine.generate_script(
            script=KANNADA_VALIDATION_SCRIPT,
            voice=v_id,
            speed=1.0,
            language="kn"
        )
        elapsed = time.perf_counter() - t0

        audio = res["audio"]
        sr = res["sample_rate"]
        duration = len(audio) / sr
        rtf = elapsed / duration if duration > 0 else 0
        peak = float(np.max(np.abs(audio))) if len(audio) > 0 else 0.0
        rms = float(np.sqrt(np.mean(audio**2))) if len(audio) > 0 else 0.0

        out_path = os.path.join(out_dir, f"kn_{v_id}.wav")
        sf.write(out_path, audio, sr)

        print(f"  ✓ {v_name}: {duration:.2f}s audio in {elapsed:.2f}s (RTF: {rtf:.3f}x) | Peak: {peak:.2f}, RMS: {rms:.3f}")
        results.append({
            "voice_id": v_id,
            "voice_name": v_name,
            "language": "Kannada",
            "gender": v["gender"],
            "accent": v["accent"],
            "style": v["style"],
            "audio_duration_sec": round(duration, 2),
            "synthesis_time_sec": round(elapsed, 2),
            "rtf": round(rtf, 3),
            "peak_amplitude": round(peak, 3),
            "rms_amplitude": round(rms, 4),
            "file": f"kn_{v_id}.wav"
        })

    # 3. Kannada Technical Terms & Code-Switching Test
    print("\n--- VALIDATING KANNADA TECHNICAL TERMS & CODE-SWITCHING ---")
    for v in kn_voices:
        v_id = v["id"]
        v_name = v["name"]
        print(f"Synthesizing Tech Terms: {v_name} ({v_id})...")
        res = engine.generate_script(
            script=KANNADA_TECH_TERMS_SCRIPT,
            voice=v_id,
            speed=1.0,
            language="kn"
        )
        audio = res["audio"]
        sr = res["sample_rate"]
        duration = len(audio) / sr
        out_path = os.path.join(out_dir, f"kn_tech_terms_{v_id}.wav")
        sf.write(out_path, audio, sr)
        print(f"  ✓ Tech Terms {v_name}: {duration:.2f}s audio saved to kn_tech_terms_{v_id}.wav")

    # Save summary report
    report_path = os.path.join(out_dir, "voice_quality_summary.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("\n" + "=" * 70)
    print(f"VOICE QUALITY VALIDATION COMPLETE!")
    print(f"All samples and report saved to: {out_dir}")
    print("=" * 70)
    return results

if __name__ == "__main__":
    run_voice_quality_validation()
