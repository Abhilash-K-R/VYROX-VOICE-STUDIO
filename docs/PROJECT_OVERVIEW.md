# PROJECT OVERVIEW — VYROX VOICE STUDIO

## 1. Executive Summary

**VYROX Voice Studio** is an offline-first Windows 11 desktop text-to-speech workstation engineered for YouTube content creators, video editors, and audio producers.

The application allows users to paste full YouTube scripts, select from a library of natural, human-like AI voices, adjust pacing and speed, generate broadcast-quality speech, audition playback, and export master audio files in both **WAV** and **MP3** formats.

---

## 2. Core Value Proposition

- **No Subscriptions or Credit Walls**: Unlike ElevenLabs, Murf, or Play.ht, VYROX Voice Studio runs 100% locally on your computer with zero monthly fees or character caps.
- **Privacy & Ownership**: Scripts, voices, and audio never leave the creator's machine.
- **High Performance on Standard Hardware**: Runs on an Intel Core i5-12500H laptop using CPU inference at **0.48x Real-Time Factor** (generating 34 seconds of speech in just 16 seconds).
- **Long Script Handling**: Automatically processes scripts of 100, 1,000, or 5,000+ words through intelligent sentence-aware chunking without memory spikes or robotic artifacts.

---

## 3. Product Scope (Version 1.0)

- Offline English TTS using Kokoro-82M ONNX (FP32 & INT8 Quantized).
- Over 20 English voices (American and British accents, Female and Male).
- Script editor with real-time word counter, character counter, and estimated duration.
- Sentence-aware chunking with pause insertion between paragraphs.
- Integrated audio playback with scrubber slider, timecode, and volume control.
- One-click WAV and MP3 export.
- Project manager with autosave and SQLite persistence.
- Audio Library with playback, folder exploration, and metadata.
- System diagnostics for verifying 100% offline isolation.
