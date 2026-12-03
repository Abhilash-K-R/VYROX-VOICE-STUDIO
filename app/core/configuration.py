"""
Configuration Manager for VYROX Voice Studio
Handles loading, updating, persisting user preferences and application paths.
"""
import os
import sys
import json
from pathlib import Path
from typing import Any, Dict

class Configuration:
    """Manages application settings and paths."""
    
    _instance = None
    
    def __init__(self, config_dir: str = None, root_dir: str = None):
        if root_dir:
            self.root_dir = os.path.abspath(root_dir)
        elif getattr(sys, "frozen", False):
            self.root_dir = os.path.dirname(os.path.abspath(sys.executable))
        else:
            self.root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
            
        self.config_dir = config_dir or os.path.join(self.root_dir, "config")
        self.config_path = os.path.join(self.config_dir, "settings.json")
        self.default_config_path = os.path.join(self.config_dir, "default_settings.json")
        self._data: Dict[str, Any] = {}
        self.load()

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = Configuration()
        return cls._instance

    def load(self):
        """Loads configuration from settings.json or defaults."""
        os.makedirs(self.config_dir, exist_ok=True)
        defaults = self._load_defaults()
        
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    user_config = json.load(f)
                    self._data = self._deep_merge(defaults, user_config)
            except Exception:
                self._data = defaults
        else:
            self._data = defaults
            self.save()
            
        self._ensure_directories()

    def _load_defaults(self) -> Dict[str, Any]:
        if os.path.exists(self.default_config_path):
            try:
                with open(self.default_config_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "application": {
                "name": "VYROX Voice Studio",
                "version": "1.0.0",
                "theme": "dark",
                "auto_save_interval_sec": 30
            },
            "tts": {
                "model_name": "kokoro-v1.0.onnx",
                "voice_name": "af_bella",
                "default_speed": 1.0,
                "sample_rate": 24000,
                "chunk_word_threshold": 40,
                "pause_between_sentences_sec": 0.25,
                "pause_between_paragraphs_sec": 0.55,
                "openvoice_tau": 0.3,
                "use_legacy_clone_pipeline": False,
                "enable_breath_pauses": True
            },
            "audio": {
                "default_export_format": "mp3",
                "default_export_quality": 320,
                "keep_wav_on_export": true
            },
            "paths": {
                "models_dir": "models",
                "voices_dir": "voices",
                "data_dir": "data",
                "custom_voices_dir": "data/custom_voices",
                "projects_dir": "data/projects",
                "generated_audio_dir": "data/generated_audio",
                "temp_dir": "data/temporary",
                "database_file": "data/history.db"
            }
        }

    def _deep_merge(self, base: dict, overlay: dict) -> dict:
        merged = base.copy()
        for k, v in overlay.items():
            if k in merged and isinstance(merged[k], dict) and isinstance(v, dict):
                merged[k] = self._deep_merge(merged[k], v)
            else:
                merged[k] = v
        return merged

    def _ensure_directories(self):
        """Ensures all configured data directories exist."""
        for path_key in ["models_dir", "voices_dir", "data_dir", "custom_voices_dir", "projects_dir", "generated_audio_dir", "temp_dir"]:
            full_path = self.get_path(path_key)
            os.makedirs(full_path, exist_ok=True)

    def save(self):
        """Persists settings to disk."""
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
        except Exception as e:
            print(f"Warning: Failed to save config: {e}")

    def get(self, key_path: str, default: Any = None) -> Any:
        """Retrieves a config value by dot-separated path (e.g. 'tts.default_speed')."""
        parts = key_path.split(".")
        current = self._data
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return default
        return current

    def set(self, key_path: str, value: Any, auto_save: bool = True):
        """Sets a config value by dot-separated path."""
        parts = key_path.split(".")
        current = self._data
        for part in parts[:-1]:
            if part not in current or not isinstance(current[part], dict):
                current[part] = {}
            current = current[part]
        current[parts[-1]] = value
        if auto_save:
            self.save()

    def get_path(self, path_key: str) -> str:
        """Resolves relative path keys against project root dir."""
        rel = self.get(f"paths.{path_key}", "")
        if os.path.isabs(rel):
            return rel
        return os.path.abspath(os.path.join(self.root_dir, rel))
