"""
Unit tests for SQLite Database, Project & Audio Repository, and Restart Persistence
"""
import os
import tempfile
import pytest
from app.database.database_manager import DatabaseManager
from app.database.repository import Repository
from app.database.models import ProjectRecord, AudioRecord, ChunkRecord
from app.projects.project_manager import ProjectManager

@pytest.fixture
def temp_db():
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_history.db")
    db_manager = DatabaseManager(db_path)
    repo = Repository(db_manager)
    yield db_path, db_manager, repo
    db_manager.close()
    if os.path.exists(temp_dir):
        try:
            import shutil
            shutil.rmtree(temp_dir)
        except Exception:
            pass

def test_project_crud(temp_db):
    db_path, db_manager, repo = temp_db
    project = ProjectRecord(
        id="proj-123",
        name="Top 10 Space Discoveries",
        script="In this video we explore deep space anomalies.",
        voice="af_bella",
        speed=1.1,
        word_count=8,
        char_count=45
    )
    
    # Save
    repo.save_project(project)
    
    # Retrieve
    loaded = repo.get_project("proj-123")
    assert loaded is not None
    assert loaded.name == "Top 10 Space Discoveries"
    assert loaded.script == "In this video we explore deep space anomalies."
    assert loaded.voice == "af_bella"
    assert loaded.speed == 1.1

    # Update
    loaded.script = "Updated space script."
    loaded.status = "completed"
    repo.save_project(loaded)
    
    updated = repo.get_project("proj-123")
    assert updated.script == "Updated space script."
    assert updated.status == "completed"

    # List
    projects = repo.list_projects()
    assert len(projects) == 1

    # Delete
    assert repo.delete_project("proj-123")
    assert repo.get_project("proj-123") is None

def test_audio_record_and_history(temp_db):
    db_path, db_manager, repo = temp_db
    audio_rec = AudioRecord(
        id="aud-999",
        project_id="proj-123",
        title="Top 10 Space Discoveries - Part 1",
        file_path="data/generated_audio/space_part1.mp3",
        format="mp3",
        duration=145.5,
        file_size_bytes=3400000,
        voice_used="am_adam",
        speed_used=1.0
    )
    
    repo.add_audio_record(audio_rec)
    records = repo.list_audio_records()
    assert len(records) == 1
    assert records[0].title == "Top 10 Space Discoveries - Part 1"
    assert records[0].format == "mp3"
    assert records[0].duration == 145.5

    assert repo.delete_audio_record("aud-999")
    assert len(repo.list_audio_records()) == 0

def test_application_restart_persistence(temp_db):
    db_path, db_manager, repo = temp_db
    project = ProjectRecord(
        id="persist-1",
        name="Persistent YouTube Project",
        script="This script must persist across restarts.",
        voice="bf_emma"
    )
    repo.save_project(project)
    db_manager.close()

    # Reopen database as if app restarted
    new_db_manager = DatabaseManager(db_path)
    new_repo = Repository(new_db_manager)
    reopened = new_repo.get_project("persist-1")
    assert reopened is not None
    assert reopened.name == "Persistent YouTube Project"
    assert reopened.voice == "bf_emma"
    new_db_manager.close()
