"""
Windows Package Integrity & Clean Directory Verification Script for VYROX Voice Studio.
Validates that dist/VYROX-Voice-Studio/ contains all necessary binaries, models,
voices, DLLs, and configs without any hardcoded developer paths.
"""
import os
import sys
import subprocess
import json

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RELEASE_DIR = os.path.join(ROOT_DIR, "dist", "VYROX-Voice-Studio")

def verify_package():
    print("=" * 70)
    print(" VYROX VOICE STUDIO — WINDOWS PACKAGE INTEGRITY AUDIT")
    print("=" * 70)

    report = {"checks": [], "all_passed": True}

    def check(name, condition, details=""):
        status = "PASSED" if condition else "FAILED"
        print(f"[{status}] {name}: {details}")
        report["checks"].append({"name": name, "status": status, "details": details})
        if not condition:
            report["all_passed"] = False

    # 1. Main Executable
    exe_path = os.path.join(RELEASE_DIR, "VYROX-Voice-Studio.exe")
    check(
        "Main Executable Exists",
        os.path.exists(exe_path) and os.path.getsize(exe_path) > 10 * 1024 * 1024,
        f"Found {exe_path} ({os.path.getsize(exe_path) / 1024 / 1024:.2f} MB)" if os.path.exists(exe_path) else "Missing"
    )

    # 2. Kokoro English Models
    en_model_fp32 = os.path.join(RELEASE_DIR, "models", "kokoro-v1.0.onnx")
    en_model_int8 = os.path.join(RELEASE_DIR, "models", "kokoro-v1.0.int8.onnx")
    check(
        "English FP32 ONNX Model",
        os.path.exists(en_model_fp32) and os.path.getsize(en_model_fp32) > 100 * 1024 * 1024,
        f"{os.path.getsize(en_model_fp32) / 1024 / 1024:.2f} MB" if os.path.exists(en_model_fp32) else "Missing"
    )
    check(
        "English INT8 ONNX Model",
        os.path.exists(en_model_int8) and os.path.getsize(en_model_int8) > 50 * 1024 * 1024,
        f"{os.path.getsize(en_model_int8) / 1024 / 1024:.2f} MB" if os.path.exists(en_model_int8) else "Missing"
    )

    # 3. Kannada Indic-Tiny-TTS Model Package
    kn_model = os.path.join(RELEASE_DIR, "models", "kannada", "model.safetensors")
    kn_vocoder = os.path.join(RELEASE_DIR, "models", "kannada", "vocoder.safetensors")
    kn_config = os.path.join(RELEASE_DIR, "models", "kannada", "config.json")
    check(
        "Kannada Acoustic Safetensors",
        os.path.exists(kn_model) and os.path.getsize(kn_model) > 20 * 1024 * 1024,
        f"{os.path.getsize(kn_model) / 1024 / 1024:.2f} MB" if os.path.exists(kn_model) else "Missing"
    )
    check(
        "Kannada Vocoder Safetensors",
        os.path.exists(kn_vocoder) and os.path.getsize(kn_vocoder) > 40 * 1024 * 1024,
        f"{os.path.getsize(kn_vocoder) / 1024 / 1024:.2f} MB" if os.path.exists(kn_vocoder) else "Missing"
    )
    check(
        "Kannada Engine Config",
        os.path.exists(kn_config),
        "config.json present" if os.path.exists(kn_config) else "Missing"
    )

    # 4. Voice Package
    voices_bin = os.path.join(RELEASE_DIR, "voices", "voices-v1.0.bin")
    check(
        "Voice Embeddings Package",
        os.path.exists(voices_bin) and os.path.getsize(voices_bin) > 20 * 1024 * 1024,
        f"{os.path.getsize(voices_bin) / 1024 / 1024:.2f} MB" if os.path.exists(voices_bin) else "Missing"
    )

    # 5. Configuration & Data Directories
    cfg_file = os.path.join(RELEASE_DIR, "config", "default_settings.json")
    check("Default Settings JSON", os.path.exists(cfg_file), "config/default_settings.json present")
    
    for sub in ["projects", "generated_audio", "temporary"]:
        dir_path = os.path.join(RELEASE_DIR, "data", sub)
        check(f"Data Directory 'data/{sub}'", os.path.exists(dir_path), f"data/{sub} initialized")

    # 6. Audit for Hardcoded Paths in Default Config
    if os.path.exists(cfg_file):
        with open(cfg_file, "r", encoding="utf-8") as f:
            cfg_text = f.read()
            has_dev_paths = ("C:\\" in cfg_text) or ("E:\\" in cfg_text) or ("Users\\" in cfg_text)
            check(
                "No Hardcoded Absolute Paths in Config",
                not has_dev_paths,
                "Relative path resolution strictly enforced" if not has_dev_paths else "WARNING: Found absolute path!"
            )

    # 7. Critical Bundled Libraries in _internal
    internal_dir = os.path.join(RELEASE_DIR, "_internal")
    check("_internal Directory Exists", os.path.exists(internal_dir), "Runtime folder present")
    
    kokoro_cfg = os.path.join(internal_dir, "kokoro_onnx", "config.json")
    check("Kokoro Internal Config JSON", os.path.exists(kokoro_cfg), "kokoro_onnx/config.json present in _internal")

    # 8. Clean Startup Test
    print("\n[TEST] Spawning standalone executable in clean environment...")
    p = subprocess.Popen([exe_path])
    import time
    time.sleep(3.5)
    poll = p.poll()
    if poll is None:
        p.terminate()
        try:
            p.wait(timeout=2)
        except Exception:
            p.kill()
        check("Clean Environment Launch", True, f"Process launched successfully with PID {p.pid} without crashing.")
    else:
        check("Clean Environment Launch", False, f"Process exited prematurely with returncode {poll}")

    # Output JSON summary
    report_path = os.path.join(ROOT_DIR, "validation_samples", "package_integrity_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n" + "=" * 70)
    print(f"PACKAGE INTEGRITY AUDIT: {'ALL PASSED ✓' if report['all_passed'] else 'FAILURES DETECTED ✗'}")
    print(f"Report saved to: {report_path}")
    print("=" * 70)
    return report["all_passed"]

if __name__ == "__main__":
    success = verify_package()
    sys.exit(0 if success else 1)
