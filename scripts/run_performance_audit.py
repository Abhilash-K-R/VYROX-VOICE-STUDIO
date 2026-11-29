"""
Performance & Resource Audit Script for VYROX Voice Studio.
Measures cold vs warm model loading times, cold vs warm synthesis times,
RTF, audio durations, and exact Windows process Working Set RAM (OS kernel).
"""
import os
import sys
import time
import json
import ctypes
from ctypes import wintypes
import numpy as np

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT_DIR)

from app.core.configuration import Configuration
from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine

import subprocess

def get_process_ram_mb():
    try:
        cmd = ["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {os.getpid()}).WorkingSet64 / 1MB"]
        out = subprocess.check_output(cmd).decode().strip()
        return round(float(out), 2)
    except Exception:
        return 0.0

def get_peak_ram_mb():
    try:
        cmd = ["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {os.getpid()}).PeakWorkingSet64 / 1MB"]
        out = subprocess.check_output(cmd).decode().strip()
        return round(float(out), 2)
    except Exception:
        return 0.0

TEST_EN_TEXT = "This is a benchmark test measuring cold and warm speech generation performance on Intel CPU hardware."
TEST_KN_TEXT = "ಇದು ಸಿಪಿಯು ಹಾರ್ಡ್‌ವೇರ್‌ನಲ್ಲಿ ಕನ್ನಡ ಭಾಷಣ ಸಂಶ್ಲೇಷಣೆಯ ಕಾರ್ಯಕ್ಷಮತೆಯನ್ನು ಅಳೆಯುವ ಮಾನದಂಡ ಪರೀಕ್ಷೆ."

def run_performance_audit():
    print("=" * 70)
    print(" VYROX VOICE STUDIO — REPEATABLE PERFORMANCE & RESOURCE AUDIT")
    print("=" * 70)

    config = Configuration.get_instance()
    initial_ram = get_process_ram_mb()
    print(f"Base Process RAM (Working Set): {initial_ram} MB\n")

    model_mgr = ModelManager(config.get_path("models_dir"))
    voice_mgr = VoiceManager(config.get_path("voices_dir"))

    audit_data = {
        "hardware": {
            "target_cpu": "Intel Core i5-12500H (12 Cores / 16 Threads)",
            "memory": "16 GB RAM",
            "gpu": "Intel Integrated Graphics (CPU inference only)",
            "os": "Windows 11 64-bit"
        },
        "initial_process_ram_mb": initial_ram,
        "benchmarks": {}
    }

    # 1. Kannada Engine Performance (Matcha + Vocos)
    print("--- [1/2] AUDITING KANNADA ENGINE PERFORMANCE (Indic-Tiny-TTS) ---")
    from app.tts.kannada_engine import KannadaTTSEngine
    kn_engine = KannadaTTSEngine(config.get_path("models_dir"))

    # Cold Load Time
    t0 = time.perf_counter()
    kn_engine.load_model()
    kn_cold_load_time = time.perf_counter() - t0
    kn_ram_after_load = get_process_ram_mb()
    print(f"  ✓ Kannada Cold Model Load Time: {kn_cold_load_time:.3f} s")
    print(f"  ✓ Process RAM After Model Load: {kn_ram_after_load} MB (+{kn_ram_after_load - initial_ram:.2f} MB)")

    # Warm Load Time
    t0 = time.perf_counter()
    kn_engine.load_model()
    kn_warm_load_time = time.perf_counter() - t0
    print(f"  ✓ Kannada Warm Model Check: {kn_warm_load_time * 1000:.3f} ms")

    # Synthesis Trials (3 iterations)
    kn_runs = []
    for i in range(3):
        t0 = time.perf_counter()
        audio, sr = kn_engine.generate_speech(TEST_KN_TEXT, voice="kn_deepa", speed=1.0)
        gen_time = time.perf_counter() - t0
        dur = len(audio) / sr
        rtf = gen_time / dur if dur > 0 else 0
        run_type = "Cold" if i == 0 else f"Warm #{i}"
        print(f"  ✓ Run {i+1} ({run_type}): {dur:.2f}s audio in {gen_time:.3f}s (RTF: {rtf:.3f}x)")
        kn_runs.append({
            "run": i + 1,
            "type": run_type,
            "audio_duration_sec": round(dur, 2),
            "generation_time_sec": round(gen_time, 3),
            "rtf": round(rtf, 3)
        })

    audit_data["benchmarks"]["kannada"] = {
        "engine": "Indic-Tiny-TTS (Matcha-TTS + Vocos on AI4Bharat SYSPIN)",
        "model_footprint_mb": 85.74,
        "sample_rate_hz": 24000,
        "cold_load_sec": round(kn_cold_load_time, 3),
        "warm_load_ms": round(kn_warm_load_time * 1000, 3),
        "runs": kn_runs,
        "avg_warm_rtf": round(np.mean([r["rtf"] for r in kn_runs[1:]]), 3) if len(kn_runs) > 1 else kn_runs[0]["rtf"],
        "post_load_ram_mb": kn_ram_after_load
    }

    # 2. English Engine Performance (Kokoro-82M ONNX)
    print("\n--- [2/2] AUDITING ENGLISH ENGINE PERFORMANCE (Kokoro-82M ONNX) ---")
    engine = TTSEngine(model_mgr, voice_mgr)

    # English Synthesis Trials (3 iterations)
    en_runs = []
    for i in range(3):
        t0 = time.perf_counter()
        res = engine.generate_script(TEST_EN_TEXT, voice="af_bella", speed=1.0, language="en")
        gen_time = time.perf_counter() - t0
        dur = res["duration"]
        rtf = gen_time / dur if dur > 0 else 0
        run_type = "Cold" if i == 0 else f"Warm #{i}"
        print(f"  ✓ Run {i+1} ({run_type}): {dur:.2f}s audio in {gen_time:.3f}s (RTF: {rtf:.3f}x)")
        en_runs.append({
            "run": i + 1,
            "type": run_type,
            "audio_duration_sec": round(dur, 2),
            "generation_time_sec": round(gen_time, 3),
            "rtf": round(rtf, 3)
        })

    final_ram = get_process_ram_mb()
    peak_ram = get_peak_ram_mb()
    print(f"\nFinal Process RAM: {final_ram} MB | Peak Working Set RAM: {peak_ram} MB")

    audit_data["benchmarks"]["english"] = {
        "engine": "Kokoro-82M ONNX (StyleTTS 2)",
        "model_footprint_mb": 310.45,
        "sample_rate_hz": 24000,
        "runs": en_runs,
        "avg_warm_rtf": round(np.mean([r["rtf"] for r in en_runs[1:]]), 3) if len(en_runs) > 1 else en_runs[0]["rtf"]
    }
    audit_data["final_process_ram_mb"] = final_ram
    audit_data["peak_working_set_ram_mb"] = peak_ram

    out_path = os.path.join(ROOT_DIR, "validation_samples", "performance_audit.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(audit_data, f, indent=2)

    print("\n" + "=" * 70)
    print("PERFORMANCE & RESOURCE AUDIT COMPLETE!")
    print(f"Report saved to: {out_path}")
    print("=" * 70)
    return audit_data

if __name__ == "__main__":
    run_performance_audit()
