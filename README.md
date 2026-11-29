# VYROX VOICE STUDIO

> **Professional Windows Desktop AI Text-to-Speech Studio for YouTube Content Creators.**  
> Convert complete video scripts into natural, broadcast-ready AI voiceovers in **English** and native **Kannada (ಕನ್ನಡ)** completely **offline** on your local Intel CPU.

[![Python](https://img.shields.io/badge/Python-3.10%20--%203.14-blue.svg)](https://python.org)
[![PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt%206)-brightgreen.svg)](https://pypi.org/project/PySide6/)
[![English TTS](https://img.shields.io/badge/English%20TTS-Kokoro--82M%20ONNX-violet.svg)](https://github.com/thewh1teagle/kokoro-onnx)
[![Kannada TTS](https://img.shields.io/badge/Kannada%20TTS-Indic--Tiny--TTS%20(SYSPIN)-orange.svg)](https://huggingface.co/sulabhkatiyar/indic-tiny-tts-kannada)
[![Platform](https://img.shields.io/badge/Platform-Windows%2011%20(64--bit)-lightgrey.svg)]()
[![Offline First](https://img.shields.io/badge/Network-100%25%20Offline-green.svg)]()

---

## 🌟 Overview

Online TTS tools impose character limitations, monthly recurring subscription charges, free-tier tokens, and privacy concerns. **VYROX Voice Studio** is an independent, offline-first Windows 11 desktop application designed to solve this problem for YouTube creators, documentary producers, and educators.

Instead of dozens of robotic voices, VYROX focuses exclusively on **two high-quality languages**:
1. **🇬🇧 English**: Native-sounding American and British voices (Bella, Sarah, Nicole, Adam, Michael, George) with natural prosody and cadence.
2. **🇮🇳 Kannada (ಕನ್ನಡ)**: Genuine native Karnataka pronunciation, rhythm, and intonation (Deepa / ದೀಪಾ - Female, Ravi / ರವಿ - Male) trained on AI4Bharat SYSPIN.

Paste your entire script—whether 100 words or 5,000+ words—select an AI voice, customize speech parameters, and synthesize natural human-like voiceovers directly on your laptop with **zero cloud dependencies**.

---

## 🚀 Key Highlights

- **100% Offline-First**: Operates without any internet connection after initial model setup. Zero telemetries, no cloud accounts, no subscriptions.
- **Hardware-Optimized CPU Inference**: Tuned specifically for **Intel Core i5-12500H** (12 Cores, 16 Threads) with 16 GB RAM using ONNX Runtime and PyTorch CPU.
  - **Kannada RTF**: **0.078x** (>12x faster than real-time on CPU!).
  - **English RTF**: **0.48x - 0.58x** (over 2x faster than real-time on CPU).
- **Unified 24 kHz Studio Sample Rate**: Both English and Kannada engines generate lossless 24,000 Hz float32 audio, eliminating resampling artifacts and latency.
- **Language Auto-Detection & Switching**: Automatically detects Kannada script (`\u0C80-\u0CFF`) in the editor and switches to the Kannada engine seamlessly.
- **Danda & Punctuation Support**: Chunker intelligently recognizes Western punctuation (`.`, `!`, `?`) and Indian dandas (`।`, `॥`) for natural sentence boundaries.
- **One-Click Audio Extraction & Export**: Export generated speech to **MP3** or **WAV** directly into any folder of your choice using standard Windows File Explorer dialogs.
- **Non-Blocking Multithreaded GUI**: Asynchronous background generation (`SpeechGenerationWorker`) keeps the dark-first PySide6 UI smooth, responsive, and cancellable.
- **Built-in Offline Diagnostics**: In-app verification tool tests ONNX runtime, PyTorch CPU provider, voice embeddings, database integrity, and audio encoders with a single click.

---

## 🖥️ System Requirements

- **Operating System**: Windows 11, 64-bit (or Windows 10 build 19041+)
- **Processor**: Intel Core i5-12500H or equivalent x86_64 CPU (AVX2 supported)
- **RAM**: 8 GB minimum (16 GB recommended)
- **Disk Space**: ~1.5 GB for application, models, and audio cache
- **Graphics**: Intel Integrated Graphics (No discrete NVIDIA GPU or CUDA required)

---

## 📊 Benchmark Results

Measured on **Intel Core i5-12500H CPU @ 2.50GHz, 16 GB RAM**:

| Engine & Model | Language | Voice | Audio Length | Synthesis Time | RTF | Speed vs Real-Time | Sample Rate |
|---|---|---|---|---|---|---|---|
| **Kokoro-82M ONNX** | English | Bella (`af_bella` - Female) | 36.89 s | 19.82 s | **0.537x** | ~1.9x faster | 24,000 Hz |
| **Kokoro-82M ONNX** | English | Adam (`am_adam` - Male) | 34.27 s | 19.69 s | **0.575x** | ~1.7x faster | 24,000 Hz |
| **Indic-Tiny-TTS** | Kannada | Deepa (`kn_deepa` - Female) | 44.98 s | 3.60 s | **0.080x** | **12.5x faster** | 24,000 Hz |
| **Indic-Tiny-TTS** | Kannada | Ravi (`kn_ravi` - Male) | 32.50 s | 2.52 s | **0.078x** | **12.8x faster** | 24,000 Hz |

*Detailed benchmark report and audio samples available in `docs/MODEL_BENCHMARK_REPORT.md` and `benchmark_samples/`.*

---

## 🛠️ Technology Stack

| Layer | Component | Technology |
|---|---|---|
| **GUI Framework** | Presentation | PySide6 (Qt 6.12 for Python) |
| **English TTS Model** | Speech Synthesis | Kokoro-82M ONNX (StyleTTS 2) |
| **Kannada TTS Model** | Speech Synthesis | Indic-Tiny-TTS (Matcha-TTS + Vocos on AI4Bharat SYSPIN) |
| **Inference Runtime** | ML Execution | ONNX Runtime CPU & PyTorch CPU |
| **Audio Processing** | Waveform & IO | SoundFile, SciPy, NumPy, libsndfile |
| **Audio Playback** | Media Player | Qt Multimedia (`QMediaPlayer` & `QAudioOutput`) |
| **Database** | Storage & History | SQLite 3 (WAL Journal Mode) |
| **Packaging** | Windows Release | PyInstaller Standalone Windows Executable |
| **Testing** | QA & Verification | Pytest (36 Automated Unit & Integration Tests) |

---

## 📦 Installation & Quick Start

### Option 1: Running Standalone Windows Release
1. Build or download the standalone release directory `dist/VYROX-Voice-Studio/`.
2. Double-click `VYROX-Voice-Studio.exe`.
3. Select your language (English or Kannada), paste your script, and click **⚡ Generate Speech**.

### Option 2: Running from Source
```powershell
# 1. Clone or navigate to the workspace
cd "E:\GITHUB\VYROX VOICE STUDIO"

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Launch the studio
python run.py
```

---

## 🧪 Automated Testing

Run the automated test suite verifying both English and Kannada engines:

```powershell
python -m pytest -v
```

All 36 unit and integration tests run offline on CPU in under 30 seconds.
