"""
Windows Release Packaging Automation Script for VYROX Voice Studio.
Builds the standalone executable and creates a ready-to-run release directory.
"""
import os
import sys
import shutil
import subprocess

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DIST_DIR = os.path.join(ROOT_DIR, "dist")
RELEASE_DIR = os.path.join(DIST_DIR, "VYROX-Voice-Studio")

def build_package():
    print("=" * 60)
    print(" BUILDING VYROX VOICE STUDIO WINDOWS RELEASE")
    print("=" * 60)

    # Terminate any running instances to avoid file lock errors on Windows
    if sys.platform == "win32":
        try:
            subprocess.run(["taskkill", "/F", "/IM", "VYROX-Voice-Studio.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    # 1. Run PyInstaller
    spec_path = os.path.join(ROOT_DIR, "vyrox.spec")
    print(f"\n[1/4] Running PyInstaller with {spec_path}...")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", spec_path]
    res = subprocess.run(cmd, cwd=ROOT_DIR)
    if res.returncode != 0:
        print("\n[ERROR] PyInstaller build failed!")
        return False

    print("\n[2/4] Verifying executable output...")
    exe_path = os.path.join(RELEASE_DIR, "VYROX-Voice-Studio.exe")
    if not os.path.exists(exe_path):
        print(f"[ERROR] Executable not found at {exe_path}")
        return False
    print(f"  ✓ Found executable: {exe_path} ({os.path.getsize(exe_path) / 1024 / 1024:.2f} MB)")

    # 3. Copy models, voices, config, and data templates
    print("\n[3/4] Copying offline AI models, voices, and directories...")
    
    # Models
    dest_models = os.path.join(RELEASE_DIR, "models")
    os.makedirs(dest_models, exist_ok=True)
    src_models = os.path.join(ROOT_DIR, "models")
    if os.path.exists(src_models):
        for f in os.listdir(src_models):
            src_f = os.path.join(src_models, f)
            dest_f = os.path.join(dest_models, f)
            if f.endswith(".onnx"):
                if not os.path.exists(dest_f):
                    print(f"  Copying model: {f}...")
                    shutil.copy2(src_f, dest_f)
            elif os.path.isdir(src_f) and f == "kannada":
                if not os.path.exists(dest_f):
                    print(f"  Copying Kannada model package: {f}...")
                    shutil.copytree(src_f, dest_f)
            elif os.path.isdir(src_f) and f == "openvoice_v2":
                if not os.path.exists(dest_f):
                    print(f"  Copying OpenVoice V2 converter package: {f}...")
                    shutil.copytree(src_f, dest_f)

    # Voices
    dest_voices = os.path.join(RELEASE_DIR, "voices")
    os.makedirs(dest_voices, exist_ok=True)
    src_voices = os.path.join(ROOT_DIR, "voices")
    if os.path.exists(src_voices):
        for f in os.listdir(src_voices):
            src_f = os.path.join(src_voices, f)
            dest_f = os.path.join(dest_voices, f)
            if not os.path.exists(dest_f):
                print(f"  Copying voice package: {f}...")
                shutil.copy2(src_f, dest_f)

    # Config
    dest_config = os.path.join(RELEASE_DIR, "config")
    os.makedirs(dest_config, exist_ok=True)
    src_cfg = os.path.join(ROOT_DIR, "config", "default_settings.json")
    if os.path.exists(src_cfg):
        shutil.copy2(src_cfg, os.path.join(dest_config, "default_settings.json"))

    # Data folders
    for sub in ["projects", "generated_audio", "temporary", "custom_voices"]:
        os.makedirs(os.path.join(RELEASE_DIR, "data", sub), exist_ok=True)

    # 4. Write Quick-Start README
    print("\n[4/4] Writing distribution Quick-Start README...")
    readme_content = """======================================================================
 VYROX VOICE STUDIO v1.1.0 — NATURAL ENGLISH & KANNADA AI VOICE STUDIO
======================================================================

QUICK START:
  1. Double click 'VYROX-Voice-Studio.exe' to launch the studio.
  2. The application is 100% offline and requires no internet.
  3. Choose your language:
     - 🇬🇧 English: Native voices (Bella, Sarah, Nicole, Adam, Michael, George)
     - 🇮🇳 Kannada (ಕನ್ನಡ): Native voices (ದೀಪಾ / Deepa, ರವಿ / Ravi)
  4. Paste your script into the Script Editor (Kannada script auto-detects!).
  5. Select an AI Voice and adjust speaking speed (0.5x - 2.0x).
  6. Click '⚡ Generate Speech' to synthesize your voiceover.
  7. Extract or Export to MP3 or lossless WAV at any location on your PC!

DIRECTORY STRUCTURE:
  - VYROX-Voice-Studio.exe : The main application binary.
  - models/                : Kokoro ONNX (English) & Indic-Tiny-TTS (Kannada).
  - voices/                : AI Voice embeddings package.
  - data/generated_audio/  : Your exported voiceover tracks.
  - data/projects/         : Saved YouTube script projects.
  - config/                : Studio configuration and defaults.

HARDWARE OPTIMIZATION:
  Optimized for Intel 12th Gen Core i5-12500H CPU / 16 GB RAM.
  Operates completely on CPU inference with zero GPU/CUDA requirements.
======================================================================
"""
    with open(os.path.join(RELEASE_DIR, "README.txt"), "w", encoding="utf-8") as f:
        f.write(readme_content)

    print("\n" + "=" * 60)
    print(f" BUILD COMPLETE! Release is ready at:")
    print(f" {RELEASE_DIR}")
    print("=" * 60)
    return True

if __name__ == "__main__":
    success = build_package()
    sys.exit(0 if success else 1)
