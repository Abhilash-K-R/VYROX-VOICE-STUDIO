"""
Performance & Benchmark Measurement Script for VYROX Voice Studio.
Measures real-world generation speed, RAM usage, and Real-Time Factor (RTF)
on representative YouTube video scripts.
"""
import os
import sys
import time
import tracemalloc
import soundfile as sf
import numpy as np

# Ensure root dir in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.tts.model_manager import ModelManager
from app.tts.voice_manager import VoiceManager
from app.tts.engine import TTSEngine
from app.audio.exporter import AudioExporter
from app.tts.text_preprocessor import TextPreprocessor

def run_benchmark():
    print("=" * 70)
    print(" VYROX VOICE STUDIO — HARDWARE PERFORMANCE BENCHMARK")
    print("=" * 70)

    tracemalloc.start()
    mm = ModelManager("models")
    vm = VoiceManager("voices")
    engine = TTSEngine(mm, vm)

    sample_script = (
        "Welcome back to another video. Today we are testing VYROX Voice Studio, "
        "an offline AI voiceover generator built specifically for content creators on YouTube. "
        "With advanced sentence-aware chunking, you can paste full length scripts without worrying about character limits. "
        "The voice generation runs entirely on your local Intel CPU using ONNX Runtime. "
        "There are no subscriptions, no cloud latency, and no mandatory API keys required. "
        "Let us examine how fast it generates clean, broadcast-ready speech."
    )

    words = TextPreprocessor.get_word_count(sample_script)
    chars = TextPreprocessor.get_char_count(sample_script)
    print(f"\n[Script Metrics]")
    print(f"  • Total Words: {words}")
    print(f"  • Total Characters: {chars}")

    for model_name, desc in [("kokoro-v1.0.onnx", "FP32 Full Precision"), ("kokoro-v1.0.int8.onnx", "INT8 Quantized")]:
        print(f"\n--- Testing Engine: {desc} ({model_name}) ---")
        t_start = time.perf_counter()
        
        result = engine.generate_script(
            script=sample_script,
            voice="af_bella",
            speed=1.0,
            model_name=model_name,
            temp_dir="data/temporary"
        )
        
        t_elapsed = time.perf_counter() - t_start
        audio = result["audio"]
        sr = result["sample_rate"]
        dur = len(audio) / sr
        rtf = t_elapsed / dur if dur > 0 else 0
        current_ram, peak_ram = tracemalloc.get_traced_memory()

        # Test Export
        os.makedirs("data/generated_audio", exist_ok=True)
        wav_path = os.path.join("data", "generated_audio", f"benchmark_{model_name}.wav")
        mp3_path = os.path.join("data", "generated_audio", f"benchmark_{model_name}.mp3")
        
        AudioExporter.export_wav(audio, wav_path, sr)
        AudioExporter.export_mp3(audio, mp3_path, sr)
        
        wav_size = os.path.getsize(wav_path) / (1024 * 1024)
        mp3_size = os.path.getsize(mp3_path) / (1024)

        print(f"  ✓ Total Audio Duration: {dur:.2f} seconds")
        print(f"  ✓ Generation Elapsed Time: {t_elapsed:.2f} seconds")
        print(f"  ✓ Real-Time Factor (RTF): {rtf:.2f}x ({'Faster' if rtf < 1.0 else 'Near'} Real-Time)")
        print(f"  ✓ Total Chunks Processed: {result['total_chunks']}")
        print(f"  ✓ Peak RAM Allocation: {peak_ram / (1024 * 1024):.2f} MB")
        print(f"  ✓ Exported WAV Size: {wav_size:.2f} MB")
        print(f"  ✓ Exported MP3 Size: {mp3_size:.1f} KB")

    tracemalloc.stop()
    print("\n" + "=" * 70)
    print(" BENCHMARK COMPLETED SUCCESSFULLY")
    print("=" * 70)

if __name__ == "__main__":
    run_benchmark()
