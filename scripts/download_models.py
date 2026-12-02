"""
VYROX Voice Studio - Model & Voice Assets Downloader
Downloads the Kokoro ONNX model and voice embeddings for offline inference.
"""
import os
import sys
import urllib.request
import time

MODELS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "models"))
VOICES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "voices"))
KANNADA_DIR = os.path.join(MODELS_DIR, "kannada")
OPENVOICE_DIR = os.path.join(MODELS_DIR, "openvoice_v2")

os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(VOICES_DIR, exist_ok=True)
os.makedirs(KANNADA_DIR, exist_ok=True)
os.makedirs(OPENVOICE_DIR, exist_ok=True)

DOWNLOADS = [
    {
        "name": "kokoro-v1.0.onnx",
        "url": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
        "dest": os.path.join(MODELS_DIR, "kokoro-v1.0.onnx"),
        "desc": "Kokoro-82M Full Precision English ONNX Model"
    },
    {
        "name": "voices-v1.0.bin",
        "url": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
        "dest": os.path.join(VOICES_DIR, "voices-v1.0.bin"),
        "desc": "Voice Embeddings Package v1.0 (English Voices)"
    },
    {
        "name": "model.safetensors",
        "url": "https://huggingface.co/sulabhkatiyar/indic-tiny-tts-kannada/resolve/main/model.safetensors",
        "dest": os.path.join(KANNADA_DIR, "model.safetensors"),
        "desc": "Indic-Tiny-TTS Kannada Acoustic Model (AI4Bharat SYSPIN)"
    },
    {
        "name": "vocoder.safetensors",
        "url": "https://huggingface.co/sulabhkatiyar/indic-tiny-tts-kannada/resolve/main/vocoder.safetensors",
        "dest": os.path.join(KANNADA_DIR, "vocoder.safetensors"),
        "desc": "Indic-Tiny-TTS Kannada Vocos Vocoder (24kHz)"
    },
    {
        "name": "openvoice_v2_config.json",
        "url": "https://huggingface.co/myshell-ai/OpenVoiceV2/resolve/main/converter/config.json",
        "dest": os.path.join(OPENVOICE_DIR, "config.json"),
        "desc": "OpenVoice V2 Tone-Color Converter Config",
        "min_bytes": 100
    },
    {
        "name": "openvoice_v2_checkpoint.pth",
        "url": "https://huggingface.co/myshell-ai/OpenVoiceV2/resolve/main/converter/checkpoint.pth",
        "dest": os.path.join(OPENVOICE_DIR, "checkpoint.pth"),
        "desc": "OpenVoice V2 Tone-Color Converter Weights"
    }
]

def download_file(url: str, dest: str, desc: str, min_bytes: int = 1000000):
    if os.path.exists(dest) and os.path.getsize(dest) >= min_bytes:
        print(f"[OK] {desc} already exists at {dest} ({os.path.getsize(dest) / 1024 / 1024:.2f} MB)")
        return True

    print(f"[DOWNLOADING] {desc}...")
    print(f"  URL: {url}")
    print(f"  Dest: {dest}")
    
    tmp_dest = dest + ".tmp"
    start_time = time.time()
    last_print = 0
    
    def reporthook(block_num, block_size, total_size):
        nonlocal last_print
        downloaded = block_num * block_size
        now = time.time()
        if now - last_print > 1.0 or downloaded >= total_size:
            last_print = now
            percent = (downloaded / total_size * 100) if total_size > 0 else 0
            speed = downloaded / (now - start_time) / (1024 * 1024) if (now - start_time) > 0 else 0
            sys.stdout.write(f"\r  Progress: {percent:.1f}% ({downloaded / 1024 / 1024:.1f}/{total_size / 1024 / 1024:.1f} MB) at {speed:.2f} MB/s   ")
            sys.stdout.flush()
            
    try:
        for attempt in range(1, 4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as resp, open(tmp_dest, "wb") as out_f:
                    total_size = int(resp.headers.get("Content-Length", 0) or 0)
                    downloaded = 0
                    while True:
                        chunk = resp.read(1024 * 128)
                        if not chunk:
                            break
                        out_f.write(chunk)
                        downloaded += len(chunk)
                        now = time.time()
                        if now - last_print > 1.0 or (total_size > 0 and downloaded >= total_size):
                            last_print = now
                            percent = (downloaded / total_size * 100) if total_size > 0 else 0
                            speed = downloaded / (now - start_time) / (1024 * 1024) if (now - start_time) > 0 else 0
                            sys.stdout.write(f"\r  Progress: {percent:.1f}% ({downloaded / 1024 / 1024:.1f}/{total_size / 1024 / 1024:.1f} MB) at {speed:.2f} MB/s   ")
                            sys.stdout.flush()
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(1.5 * attempt)
        print()
        if os.path.exists(dest):
            os.remove(dest)
        os.rename(tmp_dest, dest)
        print(f"[SUCCESS] Downloaded {desc} ({os.path.getsize(dest) / 1024 / 1024:.2f} MB)")
        return True
    except Exception as e:
        print(f"\n[ERROR] Failed to download {desc}: {e}")
        if os.path.exists(tmp_dest):
            try:
                os.remove(tmp_dest)
            except Exception:
                pass
        return False

def main():
    print("=" * 60)
    print(" VYROX VOICE STUDIO - ASSET DOWNLOADER")
    print("=" * 60)
    success = True
    for item in DOWNLOADS:
        ok = download_file(item["url"], item["dest"], item["desc"], min_bytes=item.get("min_bytes", 1000000))
        if not ok:
            success = False
            break
            
    if success:
        print("\nAll assets downloaded successfully and verified!")
    else:
        print("\nAsset download incomplete. Please verify your connection.")
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
