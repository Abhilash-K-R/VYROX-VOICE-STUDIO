"""
Model Manager for VYROX Voice Studio.
Discovers local ONNX models, handles model loading, caching, and runtime selection.
"""
import os
import onnxruntime as ort
from typing import List, Dict, Optional, Any
from app.core.exceptions import ModelNotFoundError

class ModelManager:
    """Manages local ONNX model discovery and validation."""
    
    def __init__(self, models_dir: str):
        self.models_dir = os.path.abspath(models_dir)
        os.makedirs(self.models_dir, exist_ok=True)

    def list_available_models(self, language: Optional[str] = None) -> List[Dict[str, Any]]:
        """Scans the models directory and returns metadata about installed TTS models.
        
        Args:
            language: Optional language filter ('en' or 'kn').
        """
        models = []
        if not os.path.exists(self.models_dir):
            return models

        # English Kokoro models
        if language is None or language == "en":
            for file in os.listdir(self.models_dir):
                if file.endswith(".onnx"):
                    full_path = os.path.join(self.models_dir, file)
                    size_mb = os.path.getsize(full_path) / (1024 * 1024)
                    
                    is_quantized = "int8" in file.lower() or "quant" in file.lower()
                    precision = "INT8 Quantized" if is_quantized else ("FP16" if "fp16" in file.lower() else "FP32 Full Precision")
                    
                    models.append({
                        "filename": file,
                        "path": full_path,
                        "size_mb": round(size_mb, 2),
                        "precision": precision,
                        "is_quantized": is_quantized,
                        "language": "en",
                        "display_name": f"Kokoro v1.0 English ({precision} - {size_mb:.1f} MB)"
                    })

        # Kannada Indic-Tiny-TTS model
        if language is None or language == "kn":
            kannada_dir = os.path.join(self.models_dir, "kannada")
            if os.path.isdir(kannada_dir):
                model_safetensors = os.path.join(kannada_dir, "model.safetensors")
                vocoder_safetensors = os.path.join(kannada_dir, "vocoder.safetensors")
                if os.path.exists(model_safetensors) and os.path.exists(vocoder_safetensors):
                    size_mb = (os.path.getsize(model_safetensors) + os.path.getsize(vocoder_safetensors)) / (1024 * 1024)
                    models.append({
                        "filename": "indic-tiny-tts-kannada",
                        "path": kannada_dir,
                        "size_mb": round(size_mb, 2),
                        "precision": "Matcha-Vocos (AI4Bharat SYSPIN)",
                        "is_quantized": False,
                        "language": "kn",
                        "display_name": f"Indic-Tiny-TTS Kannada (SYSPIN - {size_mb:.1f} MB)"
                    })

        return models

    def get_model_path(self, model_name: str) -> str:
        """Returns the full path to a model file, raising ModelNotFoundError if missing."""
        path = os.path.join(self.models_dir, model_name)
        if not os.path.exists(path):
            # Check if any onnx model exists as fallback
            models = self.list_available_models()
            if models:
                return models[0]["path"]
            raise ModelNotFoundError(f"Model file '{model_name}' not found in {self.models_dir}")
        return path

    def validate_model(self, model_path: str) -> bool:
        """Verifies that an ONNX model file can be loaded by ONNX Runtime."""
        if not os.path.exists(model_path) or os.path.getsize(model_path) < 1000000:
            return False
        try:
            # Quick session inspection test
            opts = ort.SessionOptions()
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
            sess = ort.InferenceSession(model_path, sess_options=opts, providers=["CPUExecutionProvider"])
            return sess is not None
        except Exception:
            return False
