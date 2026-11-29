"""
Database models and types for VYROX Voice Studio.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any

@dataclass
class ProjectRecord:
    id: str
    name: str
    script: str
    voice: str
    speed: float = 1.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_audio_path: Optional[str] = None
    duration: float = 0.0
    word_count: int = 0
    char_count: int = 0
    status: str = "draft"  # draft, generating, completed, failed

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "script": self.script,
            "voice": self.voice,
            "speed": self.speed,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_audio_path": self.last_audio_path,
            "duration": self.duration,
            "word_count": self.word_count,
            "char_count": self.char_count,
            "status": self.status
        }

@dataclass
class AudioRecord:
    id: str
    project_id: Optional[str]
    title: str
    file_path: str
    format: str  # wav, mp3
    duration: float
    file_size_bytes: int
    voice_used: str
    speed_used: float
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "title": self.title,
            "file_path": self.file_path,
            "format": self.format,
            "duration": self.duration,
            "file_size_bytes": self.file_size_bytes,
            "voice_used": self.voice_used,
            "speed_used": self.speed_used,
            "created_at": self.created_at
        }

@dataclass
class ChunkRecord:
    id: str
    project_id: str
    chunk_index: int
    text_content: str
    audio_path: Optional[str] = None
    status: str = "pending"  # pending, done, failed
    duration: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
