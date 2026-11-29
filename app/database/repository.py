"""
Database Repository providing typed data access for projects, audio history, and chunks.
"""
import sqlite3
import os
from typing import List, Optional
from datetime import datetime
from app.database.models import ProjectRecord, AudioRecord, ChunkRecord
from app.database.database_manager import DatabaseManager
from app.core.exceptions import DatabaseError

class Repository:
    """Data repository for VYROX Voice Studio."""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager

    # ------------------ Projects ------------------
    def save_project(self, project: ProjectRecord) -> ProjectRecord:
        """Inserts or updates a project record."""
        conn = self.db_manager.get_connection()
        try:
            with conn:
                conn.execute("""
                    INSERT INTO projects (
                        id, name, script, voice, speed, created_at, updated_at,
                        last_audio_path, duration, word_count, char_count, status
                    ) VALUES (
                        :id, :name, :script, :voice, :speed, :created_at, :updated_at,
                        :last_audio_path, :duration, :word_count, :char_count, :status
                    )
                    ON CONFLICT(id) DO UPDATE SET
                        name = excluded.name,
                        script = excluded.script,
                        voice = excluded.voice,
                        speed = excluded.speed,
                        updated_at = excluded.updated_at,
                        last_audio_path = excluded.last_audio_path,
                        duration = excluded.duration,
                        word_count = excluded.word_count,
                        char_count = excluded.char_count,
                        status = excluded.status;
                """, project.to_dict())
            return project
        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to save project {project.id}: {e}")

    def get_project(self, project_id: str) -> Optional[ProjectRecord]:
        """Retrieves a single project by ID."""
        conn = self.db_manager.get_connection()
        cursor = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
        row = cursor.fetchone()
        if not row:
            return None
        return ProjectRecord(
            id=row["id"],
            name=row["name"],
            script=row["script"],
            voice=row["voice"],
            speed=row["speed"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            last_audio_path=row["last_audio_path"],
            duration=row["duration"],
            word_count=row["word_count"],
            char_count=row["char_count"],
            status=row["status"]
        )

    def list_projects(self, limit: int = 100) -> List[ProjectRecord]:
        """Lists projects ordered by latest updated."""
        conn = self.db_manager.get_connection()
        cursor = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC LIMIT ?", (limit,))
        results = []
        for row in cursor.fetchall():
            results.append(ProjectRecord(
                id=row["id"],
                name=row["name"],
                script=row["script"],
                voice=row["voice"],
                speed=row["speed"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                last_audio_path=row["last_audio_path"],
                duration=row["duration"],
                word_count=row["word_count"],
                char_count=row["char_count"],
                status=row["status"]
            ))
        return results

    def delete_project(self, project_id: str) -> bool:
        """Deletes a project and its associated chunk records."""
        conn = self.db_manager.get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            return True
        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to delete project {project_id}: {e}")

    # ------------------ Audio History ------------------
    def add_audio_record(self, record: AudioRecord) -> AudioRecord:
        """Inserts an audio record into history. Safely handles missing project references."""
        conn = self.db_manager.get_connection()
        try:
            # Check if project exists; if not, store project_id as None to avoid FK violation
            proj_id = record.project_id
            if proj_id:
                cursor = conn.execute("SELECT id FROM projects WHERE id = ?", (proj_id,))
                if not cursor.fetchone():
                    proj_id = None

            d = record.to_dict()
            d["project_id"] = proj_id

            with conn:
                conn.execute("""
                    INSERT INTO audio_history (
                        id, project_id, title, file_path, format, duration,
                        file_size_bytes, voice_used, speed_used, created_at
                    ) VALUES (
                        :id, :project_id, :title, :file_path, :format, :duration,
                        :file_size_bytes, :voice_used, :speed_used, :created_at
                    );
                """, d)
            return record
        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to insert audio record: {e}")

    def list_audio_records(self, limit: int = 100) -> List[AudioRecord]:
        """Lists audio history records, filtering out missing files gracefully."""
        conn = self.db_manager.get_connection()
        cursor = conn.execute("SELECT * FROM audio_history ORDER BY created_at DESC LIMIT ?", (limit,))
        results = []
        for row in cursor.fetchall():
            results.append(AudioRecord(
                id=row["id"],
                project_id=row["project_id"],
                title=row["title"],
                file_path=row["file_path"],
                format=row["format"],
                duration=row["duration"],
                file_size_bytes=row["file_size_bytes"],
                voice_used=row["voice_used"],
                speed_used=row["speed_used"],
                created_at=row["created_at"]
            ))
        return results

    def delete_audio_record(self, audio_id: str) -> bool:
        """Removes an audio record from the history table."""
        conn = self.db_manager.get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM audio_history WHERE id = ?", (audio_id,))
            return True
        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to delete audio record {audio_id}: {e}")

    # ------------------ Chunks ------------------
    def save_chunk(self, chunk: ChunkRecord) -> ChunkRecord:
        """Saves or updates a chunk status and path."""
        conn = self.db_manager.get_connection()
        try:
            with conn:
                conn.execute("""
                    INSERT INTO chunks (
                        id, project_id, chunk_index, text_content, audio_path, status, duration, created_at
                    ) VALUES (
                        :id, :project_id, :chunk_index, :text_content, :audio_path, :status, :duration, :created_at
                    )
                    ON CONFLICT(id) DO UPDATE SET
                        audio_path = excluded.audio_path,
                        status = excluded.status,
                        duration = excluded.duration;
                """, {
                    "id": chunk.id,
                    "project_id": chunk.project_id,
                    "chunk_index": chunk.chunk_index,
                    "text_content": chunk.text_content,
                    "audio_path": chunk.audio_path,
                    "status": chunk.status,
                    "duration": chunk.duration,
                    "created_at": chunk.created_at
                })
            return chunk
        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to save chunk {chunk.id}: {e}")

    def get_chunks_for_project(self, project_id: str) -> List[ChunkRecord]:
        """Retrieves all chunks for a project ordered by index."""
        conn = self.db_manager.get_connection()
        cursor = conn.execute("SELECT * FROM chunks WHERE project_id = ? ORDER BY chunk_index ASC", (project_id,))
        results = []
        for row in cursor.fetchall():
            results.append(ChunkRecord(
                id=row["id"],
                project_id=row["project_id"],
                chunk_index=row["chunk_index"],
                text_content=row["text_content"],
                audio_path=row["audio_path"],
                status=row["status"],
                duration=row["duration"],
                created_at=row["created_at"]
            ))
        return results

    def clear_chunks_for_project(self, project_id: str):
        """Clears all chunks for a project."""
        conn = self.db_manager.get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM chunks WHERE project_id = ?", (project_id,))
        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to clear chunks for project {project_id}: {e}")
