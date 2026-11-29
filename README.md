# VYROX VOICE STUDIO

> **Professional Windows Desktop AI Text-to-Speech Software for YouTube Content Creators.**  
> Convert complete video scripts into natural, broadcast-ready AI voiceovers completely **offline** on your local Intel CPU.

[![Python](https://img.shields.io/badge/Python-3.10%20--%203.14-blue.svg)](https://python.org)
[![PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt%206)-brightgreen.svg)](https://pypi.org/project/PySide6/)
[![Kokoro TTS](https://img.shields.io/badge/TTS%20Engine-Kokoro--82M%20ONNX-violet.svg)](https://github.com/thewh1teagle/kokoro-onnx)
[![Platform](https://img.shields.io/badge/Platform-Windows%2011%20(64--bit)-lightgrey.svg)]()
[![Offline First](https://img.shields.io/badge/Network-100%25%20Offline-green.svg)]()

---

## 🌟 Overview

Online TTS tools impose character limitations, monthly recurring subscription charges, free-tier tokens, and privacy concerns. **VYROX Voice Studio** is an independent, offline-first Windows 11 desktop application designed to solve this problem for YouTube creators, documentary producers, and educators.

Paste your entire script—whether 100 words or 5,000+ words—select an AI voice, customize speech parameters, and synthesize natural human-like voiceovers directly on your laptop with **zero cloud dependencies**.

---

## 🚀 Key Highlights

- **100% Offline-First**: Operates without any internet connection after initial model setup. Zero telemetries, no cloud accounts, no subscriptions.
- **Hardware-Optimized CPU Inference**: Tuned specifically for **Intel Core i5-12500H** (12 Cores, 16 Threads) with 16 GB RAM using ONNX Runtime. Achieves **0.48x Real-Time Factor** (over 2x faster than real-time) on CPU.
- **Sentence-Aware Long Script Chunking**: Intelligently segments long YouTube scripts at natural punctuation boundaries (`.`, `!`, `?`, `;`) with configurable pause durations, ensuring seamless concatenation without mid-sentence cuts.
- **Multiple English AI Voices**: Over 20 American and British English voices (Bella, Sarah, Nicole, Adam, Michael, Eric, Emma, Isabella, George, Daniel, etc.).
- **Interactive Audition Previews**: Preview any voice instantly before committing to a full synthesis.
- **Non-Blocking Multithreaded GUI**: Asynchronous background generation keeps the modern dark-first PySide6 user interface smooth, responsive, and cancellable.
- **Lossless & Compressed Audio Export**: Export directly to 16-bit PCM **WAV** and high-bitrate **MP3** formats with master retention.
- **SQLite Project & Audio Management**: Built-in SQLite database stores project histories, word counts, generated audio track metadata, and auto-saves scripts in the background.

---

## 🖥️ System Requirements

- **Operating System**: Windows 11, 64-bit (or Windows 10 build 19041+)
- **Processor**: Intel Core i5-12500H or equivalent x86_64 CPU (AVX2 supported)
- **RAM**: 8 GB minimum (16 GB recommended)
- **Disk Space**: ~1.5 GB for application, models, and audio cache
- **Graphics**: Intel Integrated Graphics (No discrete NVIDIA GPU or CUDA required)

---

## 📦 Installation & Quick Start

### Option 1: Running from Source
```powershell
# 1. Clone or navigate to the workspace
cd "E:\GITHUB\VYROX VOICE STUDIO"

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Download offline models & voices (one-time setup)
python scripts/download_models.py

# 4. Launch the application
python run.py
```

### Option 2: Running Standalone Windows Release
1. Build or download the standalone release folder `dist/VYROX-Voice-Studio/`.
2. Double-click `VYROX-Voice-Studio.exe`.
3. Enjoy offline AI voice generation.

---

## 🛠️ Technology Stack

| Layer | Component | Technology |
|---|---|---|
| **GUI Framework** | Presentation | PySide6 (Qt 6.12 for Python) |
| **TTS Neural Model** | Speech Synthesis | Kokoro-82M (FP32 & INT8 Quantized) |
| **Inference Runtime** | ML Execution | ONNX Runtime (CPUExecutionProvider) |
| **Audio Processing** | Waveform & IO | SoundFile, NumPy, libsndfile |
| **Audio Playback** | Media Player | Qt Multimedia (QMediaPlayer & QAudioOutput) |
| **Database** | Storage & History | SQLite 3 (WAL Journal Mode) |
| **Packaging** | Windows Release | PyInstaller |
| **Testing** | QA & Verification | Pytest (30 Automated Test Suites) |

---

## 📊 Benchmark Results

Measured on **Intel Core i5-12500H CPU @ 2.50GHz, 16 GB RAM**:

| Model Engine | Audio Generated | Generation Time | Real-Time Factor (RTF) | Peak RAM Usage |
|---|---|---|---|---|
| **Kokoro v1.0 FP32** | 34.23 seconds | 16.57 seconds | **0.48x (2.06x faster than real-time)** | 10.66 MB |
| **Kokoro v1.0 INT8** | 34.17 seconds | 57.90 seconds | **1.69x (Near Real-Time)** | 14.04 MB |

*Exported 34s WAV file size: 1.57 MB | Exported MP3 file size: 272 KB*

---

## 📁 Repository Structure

```text
VYROX-Voice-Studio/
├── app/                      # Application core package
│   ├── core/                 # Configuration, exceptions, tokens
│   ├── database/             # SQLite database manager & repository
│   ├── tts/                  # Kokoro ONNX engine, voice manager, chunker
│   ├── audio/                # Generator worker, player, audio exporter
│   ├── projects/             # Project lifecycle & persistence manager
│   ├── ui/                   # PySide6 desktop views & components
│   │   ├── dashboard/        # Dashboard view
│   │   ├── studio/           # Voice Studio workspace
│   │   ├── voice_library/    # Voice cards gallery
│   │   ├── audio_library/    # Generated tracks table & player
│   │   ├── history/          # Project history management
│   │   ├── settings/         # Preferences & offline diagnostics
│   │   └── components/       # Sidebar, player bar, toast notifications
│   └── main.py               # Application bootstrap entrypoint
├── models/                   # Local ONNX models (kokoro-v1.0.onnx, etc.)
├── voices/                   # Local voice embeddings (voices-v1.0.bin)
├── data/                     # Projects, audio outputs, history.db
├── config/                   # Default and user settings JSON
├── tests/                    # Pytest test suite (30 passing tests)
├── docs/                     # Full project documentation suite
├── scripts/                  # Downloader, benchmark, and build scripts
├── run.py                    # One-click launcher
├── requirements.txt          # Python dependencies
└── README.md                 # Project documentation
```

---

## 🛡️ License

This project is licensed under the Apache 2.0 License. Kokoro weights and voice embeddings are distributed in accordance with their respective open licenses.
