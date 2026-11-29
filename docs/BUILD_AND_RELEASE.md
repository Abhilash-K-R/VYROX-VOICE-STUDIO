# BUILD & RELEASE GUIDE — VYROX VOICE STUDIO

## 1. Release Architecture

VYROX Voice Studio is packaged as a standalone Windows 11 desktop distribution using **PyInstaller**.

To keep the application executable fast to launch and easy to update, large neural network weights (`models/`) and voice packages (`voices/`) are kept **external** alongside the binary rather than bundled inside the monolithic EXE.

```text
dist/VYROX-Voice-Studio/
├── VYROX-Voice-Studio.exe    # Compiled application executable
├── models/                   # Kokoro ONNX model files (.onnx)
├── voices/                   # Speaker embeddings package (.bin)
├── config/                   # Default configuration JSON
├── data/                     # Local projects and audio directory
└── README.txt                # Quick launch instructions
```

---

## 2. Automated Build Instructions

To build the complete standalone Windows distribution:

```powershell
python scripts/build_windows.py
```

The script will:
1. Invoke PyInstaller using `vyrox.spec`.
2. Compile and link all Qt 6 (PySide6) and ONNX Runtime dynamic libraries.
3. Validate the generated `VYROX-Voice-Studio.exe`.
4. Copy the verified local models from `models/` into `dist/VYROX-Voice-Studio/models/`.
5. Copy the voice package from `voices/` into `dist/VYROX-Voice-Studio/voices/`.
6. Initialize the runtime data directories (`data/projects/`, `data/generated_audio/`).
7. Write the release `README.txt`.

---

## 3. Testing the Standalone Release

Once built, launch the standalone binary:
```powershell
.\dist\VYROX-Voice-Studio\VYROX-Voice-Studio.exe
```

The application runs independently without requiring an active Python installation or Antigravity session.
