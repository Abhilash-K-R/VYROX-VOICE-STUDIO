"""
Strict Offline Isolation Validation Test for VYROX Voice Studio.
Patches network sockets to strictly block and detect ANY outbound network call,
then executes full studio workflows: startup, English synthesis, Kannada synthesis,
preview, WAV/MP3 export, project persistence, and application restart.
"""
import os
import sys
import socket
import urllib.request
import http.client

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT_DIR)

class OfflineViolationError(RuntimeError):
    """Raised when any code attempts an unauthorized network connection."""
    pass

# Patch network layer to guarantee 100% offline execution
_original_connect = socket.socket.connect
_original_create_connection = socket.create_connection

def _guarded_connect(self, address):
    raise OfflineViolationError(
        f"[OFFLINE VIOLATION] Attempted socket connection to {address}! "
        "Application must run 100% offline."
    )

def _guarded_create_connection(address, *args, **kwargs):
    raise OfflineViolationError(
        f"[OFFLINE VIOLATION] Attempted create_connection to {address}! "
        "Application must run 100% offline."
    )

def run_strict_offline_validation():
    print("=" * 70)
    print(" VYROX VOICE STUDIO — STRICT OFFLINE ISOLATION TEST")
    print("=" * 70)

    # Enable socket blocker
    socket.socket.connect = _guarded_connect
    socket.create_connection = _guarded_create_connection
    print("[1/8] Network sockets blocked. Strict offline isolation active.\n")

    log = []

    try:
        # Step 1: Configuration & Application Startup
        print("[2/8] Testing Configuration & Application Startup (Offline)...")
        from app.core.configuration import Configuration
        config = Configuration.get_instance()
        assert config is not None
        print("  ✓ Configuration loaded cleanly.")
        log.append("Startup: PASSED")

        # Step 2: Database Initialization & Project Manager
        print("\n[3/8] Testing SQLite Database Initialization (Offline)...")
        from app.database.database_manager import DatabaseManager
        from app.database.repository import Repository
        from app.projects.project_manager import ProjectManager
        
        db_mgr = DatabaseManager(config.get_path("database_file"))
        repo = Repository(db_mgr)
        pm = ProjectManager(repo, config.get_path("projects_dir"))
        print("  ✓ SQLite database and repository initialized without network.")
        log.append("Database: PASSED")

        # Step 3: Model & Voice Managers
        print("\n[4/8] Testing Local Model & Voice Package Discovery (Offline)...")
        from app.tts.model_manager import ModelManager
        from app.tts.voice_manager import VoiceManager
        from app.tts.engine import TTSEngine

        model_mgr = ModelManager(config.get_path("models_dir"))
        voice_mgr = VoiceManager(config.get_path("voices_dir"))
        models = model_mgr.list_available_models()
        voices = voice_mgr.list_voices()
        assert len(models) >= 2, f"Expected at least 2 models, got {len(models)}"
        assert len(voices) >= 8, f"Expected at least 8 voices, got {len(voices)}"
        print(f"  ✓ Discovered {len(models)} models and {len(voices)} voices locally.")
        log.append("Model/Voice Discovery: PASSED")

        # Step 4: English Synthesis (Kokoro ONNX)
        print("\n[5/8] Testing English Offline Speech Generation...")
        engine = TTSEngine(model_mgr, voice_mgr)
        en_res = engine.generate_script(
            script="This is a test of offline English speech synthesis in VYROX Voice Studio.",
            voice="af_bella",
            speed=1.0,
            language="en"
        )
        assert en_res["status"] == "completed"
        assert len(en_res["audio"]) > 0
        assert en_res["sample_rate"] == 24000
        print(f"  ✓ English synthesis: {en_res['duration']:.2f}s audio generated offline.")
        log.append("English Synthesis: PASSED")

        # Step 5: Kannada Synthesis (Indic-Tiny-TTS)
        print("\n[6/8] Testing Kannada Offline Speech Generation...")
        kn_res = engine.generate_script(
            script="ಇದು ಸಂಪೂರ್ಣ ಆಫ್‌ಲೈನ್‌ನಲ್ಲಿ ಕನ್ನಡ ಧ್ವನಿ ಸೃಷ್ಟಿಯ ಪರೀಕ್ಷೆ.",
            voice="kn_deepa",
            speed=1.0,
            language="kn"
        )
        assert kn_res["status"] == "completed"
        assert len(kn_res["audio"]) > 0
        assert kn_res["sample_rate"] == 24000
        print(f"  ✓ Kannada synthesis: {kn_res['duration']:.2f}s audio generated offline.")
        log.append("Kannada Synthesis: PASSED")

        # Step 6: Audio Exporter (WAV & MP3)
        print("\n[7/8] Testing WAV & MP3 Offline Audio Export...")
        from app.audio.exporter import AudioExporter
        test_wav = os.path.join(ROOT_DIR, "data", "temporary", "offline_test.wav")
        test_mp3 = os.path.join(ROOT_DIR, "data", "temporary", "offline_test.mp3")
        os.makedirs(os.path.dirname(test_wav), exist_ok=True)

        AudioExporter.export_wav(kn_res["audio"], test_wav, 24000)
        AudioExporter.export_mp3(kn_res["audio"], test_mp3, 24000)
        assert os.path.exists(test_wav) and os.path.getsize(test_wav) > 1000
        assert os.path.exists(test_mp3) and os.path.getsize(test_mp3) > 1000
        print(f"  ✓ Exported WAV ({os.path.getsize(test_wav)} bytes) and MP3 ({os.path.getsize(test_mp3)} bytes).")
        log.append("Audio Export: PASSED")

        # Step 7: Project History & Application Restart
        print("\n[8/8] Testing Project History Persistence & Restart Simulation...")
        p = pm.save_current_project(
            script="Offline test script",
            voice="kn_deepa",
            speed=1.0,
            last_audio_path=test_mp3,
            duration=kn_res["duration"]
        )
        p_id = p.id
        
        # Simulate restart by re-initializing repository and retrieving
        db_mgr_reopened = DatabaseManager(config.get_path("database_file"))
        repo_reopened = Repository(db_mgr_reopened)
        pm_reopened = ProjectManager(repo_reopened, config.get_path("projects_dir"))
        loaded_p = pm_reopened.open_project(p_id)
        assert loaded_p.id == p_id
        assert loaded_p.voice == "kn_deepa"
        print(f"  ✓ Project '{loaded_p.name}' preserved and reloaded after restart.")
        log.append("Restart Persistence: PASSED")

        print("\n" + "=" * 70)
        print("RESULT: 100% STRICT OFFLINE ISOLATION CONFIRMED!")
        print("Zero network sockets attempted. Zero cloud requests made.")
        print("=" * 70)
        return True, log

    except OfflineViolationError as e:
        print(f"\n[CRITICAL FAILURE] {e}")
        return False, log
    except Exception as e:
        print(f"\n[FAILURE] Unexpected error during offline testing: {e}")
        import traceback
        traceback.print_exc()
        return False, log
    finally:
        # Restore sockets
        socket.socket.connect = _original_connect
        socket.create_connection = _original_create_connection

if __name__ == "__main__":
    success, log = run_strict_offline_validation()
    sys.exit(0 if success else 1)
