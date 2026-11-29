# SOFTWARE ARCHITECTURE — VYROX VOICE STUDIO

## 1. Architectural Style

VYROX Voice Studio is built as a **Modular Monolithic Desktop Application** in Python and PySide6 (Qt 6). It enforces strict separation of concerns across presentation, business logic, neural speech synthesis, audio processing, and local database management.

```mermaid
graph TD
    UI[PySide6 Desktop UI] --> PM[Project Manager]
    UI --> AP[Audio Player Controller]
    UI --> SGW[Speech Generation Worker (QThread)]
    SGW --> TE[TTS Engine (Kokoro ONNX)]
    TE --> MM[Model Manager]
    TE --> VM[Voice Manager]
    TE --> CP[Chunk Processor]
    TE --> TP[Text Preprocessor]
    SGW --> AProc[Audio Processor]
    UI --> AExp[Audio Exporter (WAV & MP3)]
    PM --> Repo[Repository]
    Repo --> DM[Database Manager (SQLite WAL)]
```

---

## 2. Layer Decomposition

### 2.1 Presentation Layer (`app/ui/`)
- **MainWindow**: Coordinates the sidebar navigation, views stack (`QStackedWidget`), docked player bar, and floating toast notifications.
- **DashboardView**: High-level metrics, active project status, and quick launcher.
- **StudioView**: Core creator workspace containing the script editor, voice selector, speed slider, model selector, progress bar, and generation controls.
- **VoiceLibraryView**: Grid gallery of installed voices with filter chips and live audition preview buttons.
- **AudioLibraryView**: History table of generated audio files with in-app playback and file management.
- **HistoryView**: Management table for saved projects with search, rename, and deletion.
- **SettingsView**: User preferences, default paths, cache cleaner, and offline diagnostics.

### 2.2 Neural Inference Layer (`app/tts/`)
- **ModelManager**: Discovers and validates ONNX models (`kokoro-v1.0.onnx`, `kokoro-v1.0.int8.onnx`) in `models/`.
- **VoiceManager**: Inspects `voices/voices-v1.0.bin` and catalogs speaker embeddings with metadata (Bella, Adam, Emma, etc.).
- **TextPreprocessor**: Cleans raw text, handles smart punctuation, normalizes whitespace, calculates word and character counts, and estimates audio durations.
- **ChunkProcessor**: Splits multi-paragraph YouTube scripts into sentence-aware chunks respecting word thresholds (35-50 words).
- **TTSEngine**: Orchestrates Kokoro-82M ONNX model loading, tokenization, speed modulation (0.5x to 2.0x), chunk-by-chunk generation, and audio concatenation with pauses.

### 2.3 Audio Layer (`app/audio/`)
- **SpeechGenerationWorker**: `QThread` subclass that executes long-script generation asynchronously and communicates with UI via Qt Signals (`progress_updated`, `generation_finished`, `generation_failed`).
- **AudioProcessor**: Normalizes peak audio levels, generates silent pause segments, and applies subtle fades to prevent audio pops.
- **AudioPlayer**: Wraps Qt 6 `QMediaPlayer` and `QAudioOutput` to provide robust playback, seeking, and volume control.
- **AudioExporter**: Exports 1D float32 audio buffers into lossless WAV and compressed MP3 using `soundfile` with optional FFmpeg fallback.

### 2.4 Persistence Layer (`app/database/` & `app/projects/`)
- **DatabaseManager**: Manages SQLite connections with WAL (Write-Ahead Logging) journaling, timeout management, and schema initialization.
- **Repository**: Data access layer for `projects`, `audio_history`, and `chunks`.
- **ProjectManager**: High-level domain manager handling project creation, auto-saving, reopening, and renaming.
