# REQUIREMENTS SPECIFICATION — VYROX VOICE STUDIO

## 1. Functional Requirements

### 1.1 Dashboard (FR-01)
- **FR-01.1**: Display summary statistics: Total Projects, Total Audio Generated, Active Voice, and Offline Status.
- **FR-01.2**: Quick action button to create a new project with custom title.
- **FR-01.3**: Table of recent projects with direct "Open in Studio" navigation.

### 1.2 Script Editor (FR-02)
- **FR-02.1**: Multi-line editor supporting large YouTube scripts (up to 10,000+ words).
- **FR-02.2**: Real-time word counter and character counter.
- **FR-02.3**: Estimated duration calculation based on configurable speaking rate (~150 wpm).
- **FR-02.4**: Actions for "Paste from Clipboard", "Clear Script", and "Save Project".
- **FR-02.5**: Input validation preventing synthesis on empty or whitespace-only scripts.

### 1.3 AI Voice Library (FR-03)
- **FR-03.1**: Display all installed local voices (American & British, Male & Female).
- **FR-03.2**: Instant audition preview button generating 2-3 seconds of sample speech.
- **FR-03.3**: Search filter by name or speaking style.
- **FR-03.4**: Accent and gender dropdown filter chips.
- **FR-03.5**: "Use in Studio" action to select a voice and switch to editor.

### 1.4 Speech Generation & Long-Script Processing (FR-04)
- **FR-04.1**: Asynchronous multithreaded generation (`QThread`) that never blocks the GUI.
- **FR-04.2**: Sentence-aware chunking breaking scripts at punctuation boundaries (`.`, `!`, `?`, `;`).
- **FR-04.3**: Configurable chunk word thresholds (30-50 words per chunk).
- **FR-04.4**: Natural silence pause insertion between chunks (0.25s).
- **FR-04.5**: Progress bar and status indicator showing current chunk number and word counts.
- **FR-04.6**: Cancellation token allowing instant cancellation by user.
- **FR-04.7**: Retry capability for failed chunks without re-synthesizing completed chunks.

### 1.5 Audio Player (FR-05)
- **FR-05.1**: Media playback using Qt 6 Multimedia (`QMediaPlayer` & `QAudioOutput`).
- **FR-05.2**: Transport controls: Play, Pause, Resume, Stop.
- **FR-05.3**: Scrubber slider with seek capability.
- **FR-05.4**: Current position and total duration timecode display (`MM:SS / MM:SS`).
- **FR-05.5**: Master volume slider (0% to 100%).

### 1.6 Audio Export (FR-06)
- **FR-06.1**: Lossless 16-bit PCM WAV export.
- **FR-06.2**: High-bitrate MP3 export (up to 320 kbps).
- **FR-06.3**: Dual export retaining master WAV file when MP3 is generated.
- **FR-06.4**: User-selectable destination file dialog with automatic sanitization.

### 1.7 Project Management & Storage (FR-07)
- **FR-07.1**: SQLite database persistence with WAL journaling.
- **FR-07.2**: Auto-save timer saving active script every 30 seconds.
- **FR-07.3**: Rename, open, and delete project capabilities with confirmation dialogs.
- **FR-07.4**: Audio history tracking associating generated files with projects.

---

## 2. Non-Functional Requirements

### 2.1 Performance
- **NFR-01**: Generation speed must achieve an RTF under 1.0x on Intel Core i5-12500H CPU (measured: 0.48x).
- **NFR-02**: Peak memory usage during generation must not exceed 250 MB (measured: ~11-14 MB).
- **NFR-03**: Application startup time under 2.5 seconds on Windows 11.

### 2.2 Offline Independence
- **NFR-04**: 100% functionality without internet connection. Socket attempts blocked in test suite.
- **NFR-05**: Local storage of all models, voice embeddings, database records, and audio outputs.
