"""
Project Manager for VYROX Voice Studio.
Coordinates project lifecycle: creation, autosaving, opening, renaming, deleting,
and managing associated audio outputs.
"""
import os
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from app.database.models import ProjectRecord, AudioRecord
from app.database.repository import Repository
from app.core.exceptions import ProjectError
from app.tts.text_preprocessor import TextPreprocessor

class ProjectManager:
    """Manages active project and coordinates with the SQLite repository."""

    def __init__(self, repository: Repository, projects_dir: str):
        self.repository = repository
        self.projects_dir = os.path.abspath(projects_dir)
        os.makedirs(self.projects_dir, exist_ok=True)
        self.active_project: Optional[ProjectRecord] = None

    def create_project(self, name: str = "Untitled Project", voice: str = "af_bella", speed: float = 1.0) -> ProjectRecord:
        """Initializes a new project record and sets it as active."""
        project_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        project = ProjectRecord(
            id=project_id,
            name=name.strip() or "Untitled Project",
            script="",
            voice=voice,
            speed=speed,
            created_at=now,
            updated_at=now,
            status="draft"
        )
        self.repository.save_project(project)
        self.active_project = project
        return project

    def open_project(self, project_id: str) -> ProjectRecord:
        """Loads a project from the database and sets it as active."""
        project = self.repository.get_project(project_id)
        if not project:
            raise ProjectError(f"Project with ID '{project_id}' not found.")
        self.active_project = project
        return project

    def save_current_project(
        self,
        name: Optional[str] = None,
        script: Optional[str] = None,
        voice: Optional[str] = None,
        speed: Optional[float] = None,
        status: Optional[str] = None,
        last_audio_path: Optional[str] = None,
        duration: Optional[float] = None
    ) -> ProjectRecord:
        """Updates and persists the active project."""
        if not self.active_project:
            self.create_project(name=name or "Untitled Project")

        p = self.active_project
        if name is not None:
            p.name = name.strip() or p.name
        if script is not None:
            p.script = script
            p.word_count = TextPreprocessor.get_word_count(script)
            p.char_count = TextPreprocessor.get_char_count(script)
        if voice is not None:
            p.voice = voice
        if speed is not None:
            p.speed = speed
        if status is not None:
            p.status = status
        if last_audio_path is not None:
            p.last_audio_path = last_audio_path
        if duration is not None:
            p.duration = duration

        p.updated_at = datetime.now().isoformat()
        self.repository.save_project(p)
        return p

    def rename_project(self, project_id: str, new_name: str) -> bool:
        """Renames a project."""
        p = self.repository.get_project(project_id)
        if not p:
            return False
        p.name = new_name.strip() or "Untitled Project"
        p.updated_at = datetime.now().isoformat()
        self.repository.save_project(p)
        if self.active_project and self.active_project.id == project_id:
            self.active_project.name = p.name
        return True

    def delete_project(self, project_id: str) -> bool:
        """Deletes a project and its records."""
        if self.active_project and self.active_project.id == project_id:
            self.active_project = None
        return self.repository.delete_project(project_id)

    def list_recent_projects(self, limit: int = 20) -> List[ProjectRecord]:
        """Returns list of recent projects."""
        return self.repository.list_projects(limit=limit)

    def record_generated_audio(
        self,
        title: str,
        file_path: str,
        format_type: str,
        duration: float,
        voice: str,
        speed: float
    ) -> AudioRecord:
        """Records a generated audio file in the audio history repository."""
        file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        audio_id = str(uuid.uuid4())
        record = AudioRecord(
            id=audio_id,
            project_id=self.active_project.id if self.active_project else None,
            title=title,
            file_path=file_path,
            format=format_type,
            duration=duration,
            file_size_bytes=file_size,
            voice_used=voice,
            speed_used=speed,
            created_at=datetime.now().isoformat()
        )
        self.repository.add_audio_record(record)
        return record
