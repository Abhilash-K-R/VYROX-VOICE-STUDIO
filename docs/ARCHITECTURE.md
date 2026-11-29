# SOFTWARE ARCHITECTURE — VYROX VOICE STUDIO

## 1. Architectural Style

VYROX Voice Studio is built as a **Modular Monolithic Desktop Application** in Python and PySide6 (Qt 6). It enforces strict separation of concerns across presentation, business logic, neural speech synthesis, audio processing, and local database management.

```mermaid
graph TD
    UI[PySide6 Desktop UI] --> PM[Project Manager]
    UI --> AP[Audio Player Controller]
    UI --> SGW[Speech Generation Worker - QThread]
    SGW --> TE[Unified TTS Engine]
    TE --> |English Request| Kokoro[Kokoro-82M ONNX Engine]
    TE --> |Kannada Request| Kannada[Indic-Tiny-TTS Engine]
    TE --> MM[Model Manager]
    TE --> VM[Voice Manager]
    TE --> CP[Chunk Processor]
    TE --> TP[Text Preprocessor]
    SGW --> AProc[Audio Processor - 24kHz Unified]
    UI --> AExp[Audio Exporter - WAV & MP3 Direct Extract]
    PM --> Repo[Repository]
    Repo --> DM[Database Manager - SQLite WAL]
```

---

## 2. Layer Decomposition

### 2.1 Presentation Layer (`app/ui/`)
- **MainWindow**: Coordinates the sidebar navigation, views stack (`QStackedWidget`), docked player bar, and floating toast notifications.
- **DashboardView**: High-level metrics, active project status, and quick launcher.
- **StudioView**: Core creator workstation with dual-engine language toggle (`🇬🇧 English` / `🇮🇳 Kannada`), script editor with auto-detection, voice selector, speed slider (0.5x - 2.0x), progress bar, generation controls, and one-click Extract & Export buttons.
- **VoiceLibraryView**: Grid gallery of curated voices with language filter chips (`All`, `🇬🇧 English`, `🇮🇳 Kannada (ಕನ್ನಡ)`) and live audition preview playback.
- **AudioLibraryView**: History table of generated audio files with in-app playback and file management.
- **HistoryView**: Management table for saved projects with search, rename, and deletion.
- **SettingsView**: User preferences, default paths, installed speech engine matrix, cache cleaner, and full offline diagnostics.

### 2.2 Neural Inference Layer (`app/tts/`)
- **TTSEngine**: Unified speech synthesis router. Analyzes request language and voice ID, dispatching to either `kokoro_onnx` (English) or `KannadaTTSEngine` (Kannada) at a unified 24,000 Hz float32 mono stream.
- **KannadaTTSEngine**: Wraps Indic-Tiny-TTS (Matcha-TTS + Vocos trained on AI4Bharat SYSPIN) for 100% offline native Kannada speech synthesis with speed control.
- **ModelManager**: Discovers and validates ONNX models (`kokoro-v1.0.onnx`, `kokoro-v1.0.int8.onnx`) and Kannada safetensors (`models/kannada/`).
- **VoiceManager**: Catalogs curated English voices (Bella, Sarah, Nicole, Adam, Michael, George) and native Kannada voices (Deepa / ದೀಪಾ, Ravi / ರವಿ).
- **TextPreprocessor**: Language-aware normalization. Detects Kannada Unicode (`\u0C80-\u0CFF`), calculates language-specific word/char counts, and estimates audio durations.
- **ChunkProcessor**: Splits multi-paragraph YouTube scripts into sentence-aware chunks respecting Western punctuation (`.`, `!`, `?`) and Indian dandas (`।`, `॥`).

### 2.3 Audio Layer (`app/audio/`)
- **SpeechGenerationWorker**: `QThread` subclass that executes long-script generation asynchronously off the UI thread and communicates via Qt Signals (`progress_updated`, `generation_finished`, `generation_failed`, `generation_cancelled`).
- **AudioProcessor**: Normalizes peak audio levels to -0.95 dBFS, generates silent pause segments, and applies subtle fades to prevent pops.
- **AudioPlayer**: Wraps Qt 6 `QMediaPlayer` and `QAudioOutput` to provide robust playback, seeking, and volume control.
- **AudioExporter**: Exports 1D float32 audio buffers into lossless 24kHz WAV and high-quality MP3 using `soundfile` with native dialogs to extract to any PC directory.

### 2.4 Persistence Layer (`app/database/` & `app/projects/`)
- **DatabaseManager**: Manages SQLite connections with WAL (Write-Ahead Logging) journaling, timeout management, and schema initialization.
- **Repository**: Data access layer for `projects`, `audio_history`, and `chunks`.
- **ProjectManager**: High-level domain manager handling project creation, auto-saving, reopening, and renaming.
