# AGENTS.md — VYROX VOICE STUDIO AGENT GUIDELINES

This document provides system knowledge, architectural boundaries, coding rules, and development guidelines for autonomous AI agents working on the **VYROX Voice Studio** codebase.

---

## 1. PROJECT PHILOSOPHY

1. **Offline-First Above All**: No component of normal execution may require internet access after initial setup. Never introduce network calls or cloud TTS fallbacks.
2. **CPU-Optimized Inference**: All inference runs on local CPU via ONNX Runtime `CPUExecutionProvider`. Do not introduce dependencies that require CUDA, GPU drivers, or cloud APIs.
3. **Responsive GUI**: Long tasks (TTS inference, model downloads, file exporting) must run in background threads (`QThread` / `SpeechGenerationWorker`) to ensure the PySide6 UI never freezes.
4. **Data Integrity**: Never discard user scripts or partially generated audio. If a long script chunk fails, preserve completed chunks and allow retry without re-generating everything.

---

## 2. REPOSITORY ARCHITECTURE

- `app/core/`: Application settings (`Configuration`), typed exceptions, and cancellation primitives.
- `app/database/`: SQLite abstraction layer (`DatabaseManager` and `Repository`) with thread-local connections and WAL mode.
- `app/tts/`:
  - `model_manager.py`: Discovers `.onnx` models in `models/` directory.
  - `voice_manager.py`: Discovers and categorizes speaker embeddings in `voices/`.
  - `text_preprocessor.py`: Normalizes text, calculates word/char counts, estimates duration.
  - `chunk_processor.py`: Sentence-aware intelligent chunking.
  - `engine.py`: Kokoro-82M ONNX wrapper with speed modulation and multi-chunk concatenation.
- `app/audio/`:
  - `generator.py`: `SpeechGenerationWorker` PySide6 QThread.
  - `processor.py`: Audio normalization, silence insertion, and fading.
  - `exporter.py`: Lossless WAV and MP3 export using SoundFile with optional FFmpeg fallback.
  - `player.py`: `QMediaPlayer` controller for UI transport.
- `app/ui/`: Modern dark-first PySide6 views (Dashboard, Studio, Voices, Audio Library, History, Settings).

---

## 3. CODING STANDARDS & PRACTICES

1. **Path Handling**: Use `os.path` or `pathlib.Path`. Never hardcode absolute file paths; use `Configuration.get_path()` or paths relative to repository root.
2. **Audio Sample Rates**: Kokoro operates natively at **24,000 Hz** (24 kHz) mono. All audio buffers are 1D float32 NumPy arrays normalized between -1.0 and 1.0.
3. **Database Concurrency**: Connections are thread-local. Do not share raw `sqlite3.Connection` instances across threads. Always execute writes within a `with conn:` context.
4. **Speech Speeds**: Kokoro requires speed between `0.5` and `2.0`. Always clamp values: `max(0.5, min(2.0, speed))`.

---

## 4. RUNNING TESTS & BENCHMARKS

```powershell
# Run the automated test suite
python -m pytest -v

# Run hardware performance benchmarks
python scripts/benchmark_performance.py

# Run offline diagnostic check
python -c "from app.core.configuration import Configuration; from app.ui.settings.settings_view import SettingsView; s = SettingsView(Configuration(), None, None); s._run_offline_diagnostics()"
```
