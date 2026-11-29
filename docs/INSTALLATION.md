# INSTALLATION & SETUP GUIDE — VYROX VOICE STUDIO

## 1. System Requirements

- **Operating System**: Windows 11 (64-bit) or Windows 10 (Version 2004 or later).
- **Processor**: Intel Core i5-12500H or equivalent 64-bit multi-core CPU.
- **Memory (RAM)**: 8 GB minimum, 16 GB recommended.
- **Storage**: At least 2 GB of free disk space.
- **Python**: Python 3.10 to 3.14 (64-bit).

---

## 2. Installation from Source

### Step 1: Clone or Open the Repository
```powershell
cd "E:\GITHUB\VYROX VOICE STUDIO"
```

### Step 2: Install Python Dependencies
```powershell
pip install -r requirements.txt
```

### Step 3: Download Offline AI Model & Voice Assets
Run the automated downloader script to fetch the Kokoro-82M ONNX model and speaker embeddings:
```powershell
python scripts/download_models.py
```
This downloads:
- `models/kokoro-v1.0.onnx` (Full Precision Model ~310 MB)
- `voices/voices-v1.0.bin` (Voice Embeddings Package ~27 MB)

*(Optional: Download the INT8 Quantized model for low-disk environments)*:
```powershell
python -c "import urllib.request; urllib.request.urlretrieve('https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx', 'models/kokoro-v1.0.int8.onnx')"
```

### Step 4: Launch VYROX Voice Studio
```powershell
python run.py
```

---

## 3. First-Time Offline Verification

After completing Step 3, you can disconnect your computer from the internet and run the application.

To verify offline isolation:
1. Open the application.
2. Navigate to **Settings** from the sidebar.
3. Scroll to **Offline Verification & Diagnostics**.
4. Click **🛡️ Run Offline Diagnostic Test**.
5. All checks (Models, Voices, ONNX Runtime CPU provider, Audio encoders, and Database) will pass with green checkmarks.
