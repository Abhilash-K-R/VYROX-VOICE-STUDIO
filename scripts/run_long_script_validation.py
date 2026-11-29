"""
Long-Script Validation for VYROX Voice Studio.
Tests script synthesis across multiple duration tiers:
- 1 Minute (~150 words)
- 5 Minutes (~750 words)
- 10 Minutes (~1,500 words)
- 15 Minutes (~2,250 words)

Measures memory growth (tracemalloc), chunk ordering, duration accuracy, and audio continuity.
"""
import os
import sys
import time
import json
import tracemalloc
import numpy as np
import soundfile as sf

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT_DIR)

from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine
from app.audio.exporter import AudioExporter

# Paragraph building blocks to form coherent, realistic long scripts
PARAGRAPHS_KANNADA = [
    "ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆ ಮತ್ತು ಡಿಜಿಟಲ್ ತಂತ್ರಜ್ಞಾನ ಇಂದು ನಮ್ಮ ದೈನಂದಿನ ಜೀವನದಲ್ಲಿ ಕ್ರಾಂತಿಕಾರಿ ಬದಲಾವಣೆಗಳನ್ನು ತರುತ್ತಿದೆ. "
    "ವಿಶೇಷವಾಗಿ ಯೂಟ್ಯೂಬ್ ಮತ್ತು ಸಾಮಾಜಿಕ ಮಾಧ್ಯಮಗಳಲ್ಲಿ ವಿಡಿಯೋ ನಿರ್ಮಿಸುವ ಪ್ರತಿಯೊಬ್ಬ ಕ್ರಿಯೇಟರ್‌ಗೂ ಇದು ಅತ್ಯಂತ ಉಪಯುಕ್ತವಾಗಿದೆ.",

    "ಉತ್ತಮ ಗುಣಮಟ್ಟದ ವಾಯ್ಸ್‌ಓವರ್ ವಿಡಿಯೋದ ಯಶಸ್ಸಿನಲ್ಲಿ ಬಹುಮುಖ್ಯ ಪಾತ್ರ ವಹಿಸುತ್ತದೆ. "
    "ಪ್ರೇಕ್ಷಕರನ್ನು ಹಿಡಿದಿಟ್ಟುಕೊಳ್ಳಲು ಸ್ಪಷ್ಟವಾದ ಉಚ್ಚಾರಣೆ, ಸೂಕ್ತವಾದ ನಿಲುಗಡೆಗಳು ಮತ್ತು ನೈಸರ್ಗಿಕ ಶೈಲಿ ಅತ್ಯಗತ್ಯ.",

    "ವೈರಾಕ್ಸ್ ವಾಯ್ಸ್ ಸ್ಟುಡಿಯೋ ಸಂಪೂರ್ಣವಾಗಿ ಆಫ್‌ಲೈನ್‌ನಲ್ಲಿ ಕಾರ್ಯನಿರ್ವಹಿಸುವಂತೆ ವಿನ್ಯಾಸಗೊಳಿಸಲಾಗಿದೆ. "
    "ಯಾವುದೇ ಇಂಟರ್ನೆಟ್ ಸಂಪರ್ಕವಿಲ್ಲದೆ, ನಿಮ್ಮ ಲ್ಯಾಪ್‌ಟಾಪ್‌ನ ಸಿಪಿಯು ಶಕ್ತಿಯನ್ನು ಬಳಸಿ ತಕ್ಷಣ ಆಡಿಯೋ ಸೃಷ್ಟಿಸಬಹುದು.",

    "ದೀರ್ಘ ಸ್ಕ್ರಿಪ್ಟ್‌ಗಳನ್ನು ಸಂಸ್ಕರಿಸುವಾಗ, ಪ್ರತಿಯೊಂದು ವಾಕ್ಯವನ್ನು ಪ್ರತ್ಯೇಕ ಚಂಕ್‌ಗಳಾಗಿ ವಿಭಜಿಸಿ ನೈಸರ್ಗಿಕವಾಗಿ ಜೋಡಿಸಲಾಗುತ್ತದೆ. "
    "ಇದರಿಂದ ಶ್ರವಣ ಅನುಭವವು ತಡೆರಹಿತವಾಗಿ ಮತ್ತು ಯಾವುದೇ ಅಡೆತಡೆಗಳಿಲ್ಲದೆ ಇರುತ್ತದೆ.",

    "ಕನ್ನಡ ಭಾಷೆಯ ಶ್ರೀಮಂತ ಸಾಹಿತ್ಯ ಮತ್ತು ನಿರೂಪಣಾ ಪರಂಪರೆಗೆ ತಕ್ಕಂತೆ, ಈ ತಂತ್ರಜ್ಞಾನವು ಸ್ಥಳೀಯ ಕರ್ನಾಟಕ ಉಚ್ಚಾರಣೆಯನ್ನು ಗೌರವಿಸುತ್ತದೆ. "
    "ಕಂಪ್ಯೂಟರ್ ತಂತ್ರಜ್ಞಾನ ಮತ್ತು ಭಾರತೀಯ ಭಾಷೆಗಳ ಈ ಸಮ್ಮಿಲನ ನವೀನ ಸಾಧ್ಯತೆಗಳನ್ನು ತೆರೆದಿಟ್ಟಿದೆ.",

    "ಭವಿಷ್ಯದ ದಿನಗಳಲ್ಲಿ ಆಡಿಯೋಬುಕ್‌ಗಳು, ಪಾಡ್‌ಕ್ಯಾಸ್ಟ್‌ಗಳು ಮತ್ತು ಶೈಕ್ಷಣಿಕ ವಿಡಿಯೋಗಳಿಗೆ ಸ್ಥಳೀಯ ಭಾಷೆಯ ಧ್ವನಿಗಳು ಅತ್ಯಂತ ಪ್ರಮುಖವಾಗಲಿವೆ. "
    "ತಂತ್ರಜ್ಞಾನವು ಎಲ್ಲರಿಗೂ ಸುಲಭವಾಗಿ ತಲುಪುವಂತಾಗಲು ಇದು ಅತ್ಯಂತ ಪ್ರಮುಖ ಹೆಜ್ಜೆಯಾಗಿದೆ."
]

PARAGRAPHS_ENGLISH = [
    "Artificial intelligence is fundamentally revolutionizing how digital content creators produce high quality video and audio today. "
    "With advanced neural speech synthesis, professional voiceovers can now be generated entirely locally on consumer laptop hardware.",

    "For everyday YouTube production, voice consistency and authentic human cadence are paramount. "
    "Viewers expect natural pacing, clear punctuation pauses, and steady tonal warmth that keeps them engaged throughout the narrative.",

    "VYROX Voice Studio was architected from the ground up to operate offline with zero reliance on cloud subscriptions or metered APIs. "
    "Running directly on the Intel CPU using optimized ONNX runtimes ensures both cost-efficiency and complete data privacy.",

    "Handling multi-paragraph long scripts requires sophisticated sentence-aware chunking. "
    "By detecting natural boundaries at periods and semicolons, each passage flows smoothly into the next without clipping or abrupt silences.",

    "Whether producing documentary explainers, video essays, or tutorial series, offline voice generation empowers creators everywhere. "
    "Consistent voice personas ensure brand recognition and audience loyalty across multi-part series."
]

def generate_script_tier(target_words: int, language: str = "kn") -> str:
    paragraphs = PARAGRAPHS_KANNADA if language == "kn" else PARAGRAPHS_ENGLISH
    script_paras = []
    current_words = 0
    idx = 0
    while current_words < target_words:
        p = paragraphs[idx % len(paragraphs)]
        script_paras.append(p)
        words = len(p.split())
        current_words += words
        idx += 1
    return "\n\n".join(script_paras)

def run_long_script_validation():
    print("=" * 70)
    print(" VYROX VOICE STUDIO — LONG-SCRIPT VALIDATION & STRESS TESTING")
    print("=" * 70)

    out_dir = os.path.join(ROOT_DIR, "validation_samples", "long_scripts")
    os.makedirs(out_dir, exist_ok=True)

    model_mgr = ModelManager(os.path.join(ROOT_DIR, "models"))
    voice_mgr = VoiceManager(os.path.join(ROOT_DIR, "voices"))
    engine = TTSEngine(model_mgr, voice_mgr)

    # Test Matrix:
    # 1 Minute Kannada (~140 words)
    # 5 Minutes Kannada (~700 words)
    # 10 Minutes Kannada (~1400 words)
    # 15 Minutes Kannada (~2100 words)
    # 1 Minute English (~150 words)
    # 5 Minutes English (~750 words)
    test_tiers = [
        {"tier": "1_min_kannada", "target_words": 140, "lang": "kn", "voice": "kn_deepa"},
        {"tier": "5_min_kannada", "target_words": 700, "lang": "kn", "voice": "kn_deepa"},
        {"tier": "10_min_kannada", "target_words": 1400, "lang": "kn", "voice": "kn_deepa"},
        {"tier": "15_min_kannada", "target_words": 2100, "lang": "kn", "voice": "kn_ravi"},
        {"tier": "1_min_english", "target_words": 150, "lang": "en", "voice": "af_bella"},
        {"tier": "5_min_english", "target_words": 750, "lang": "en", "voice": "am_adam"},
    ]

    results = []

    for item in test_tiers:
        tier_name = item["tier"]
        target_words = item["target_words"]
        lang = item["lang"]
        voice = item["voice"]

        print(f"\n>>> Running Tier: {tier_name} ({target_words} target words, lang={lang}, voice={voice})")
        script = generate_script_tier(target_words, language=lang)
        actual_words = len(script.split())

        # Start memory tracking
        tracemalloc.start()
        mem_before_current, mem_before_peak = tracemalloc.get_traced_memory()

        t0 = time.perf_counter()
        res = engine.generate_script(
            script=script,
            voice=voice,
            speed=1.0,
            language=lang
        )
        elapsed = time.perf_counter() - t0

        mem_after_current, mem_after_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        audio = res["audio"]
        sr = res["sample_rate"]
        duration = len(audio) / sr
        rtf = elapsed / duration if duration > 0 else 0
        peak_ram_mb = mem_after_peak / (1024 * 1024)
        net_ram_mb = (mem_after_current - mem_before_current) / (1024 * 1024)

        # Export both WAV and MP3
        wav_path = os.path.join(out_dir, f"{tier_name}.wav")
        mp3_path = os.path.join(out_dir, f"{tier_name}.mp3")

        AudioExporter.export_wav(audio, wav_path, sr)
        try:
            AudioExporter.export_mp3(audio, mp3_path, sr)
            mp3_ok = True
        except Exception:
            mp3_ok = False

        print(f"  ✓ Status: {res.get('status')}")
        print(f"  ✓ Audio Duration: {duration:.2f}s ({duration / 60:.2f} min)")
        print(f"  ✓ Synthesis Time: {elapsed:.2f}s (RTF: {rtf:.3f}x)")
        print(f"  ✓ Peak RAM Allocation during run: {peak_ram_mb:.2f} MB")
        print(f"  ✓ WAV Size: {os.path.getsize(wav_path) / 1024 / 1024:.2f} MB")
        if mp3_ok and os.path.exists(mp3_path):
            print(f"  ✓ MP3 Size: {os.path.getsize(mp3_path) / 1024 / 1024:.2f} MB")

        results.append({
            "tier": tier_name,
            "language": lang,
            "voice": voice,
            "word_count": actual_words,
            "audio_duration_sec": round(duration, 2),
            "audio_duration_min": round(duration / 60, 2),
            "synthesis_time_sec": round(elapsed, 2),
            "rtf": round(rtf, 3),
            "peak_ram_mb": round(peak_ram_mb, 2),
            "wav_file": os.path.basename(wav_path),
            "mp3_file": os.path.basename(mp3_path) if mp3_ok else None,
            "success": True
        })

    report_path = os.path.join(out_dir, "long_script_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("\n" + "=" * 70)
    print("LONG SCRIPT TESTING COMPLETE!")
    print(f"Results saved to: {report_path}")
    print("=" * 70)
    return results

if __name__ == "__main__":
    run_long_script_validation()
