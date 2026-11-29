"""
Exceptions definitions for VYROX Voice Studio
"""

class VyroxError(Exception):
    """Base exception for all Vyrox Voice Studio errors."""
    pass

class TTSError(VyroxError):
    """Raised when TTS generation or model loading encounters an error."""
    pass

class ModelNotFoundError(TTSError):
    """Raised when the specified ONNX model file cannot be found."""
    pass

class VoiceNotFoundError(TTSError):
    """Raised when the specified voice embedding cannot be found."""
    pass

class ScriptValidationError(VyroxError):
    """Raised when script validation fails (e.g. empty, invalid encoding)."""
    pass

class AudioProcessingError(VyroxError):
    """Raised when audio conversion, saving, or chunk concatenation fails."""
    pass

class DatabaseError(VyroxError):
    """Raised when database operations encounter an error."""
    pass

class ProjectError(VyroxError):
    """Raised when project creation, loading, or saving fails."""
    pass

class ExportError(VyroxError):
    """Raised when exporting audio to WAV or MP3 fails."""
    pass
