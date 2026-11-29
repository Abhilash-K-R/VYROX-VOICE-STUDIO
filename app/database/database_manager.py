"""
SQLite Database Manager for VYROX Voice Studio.
Handles thread-safe connections, schema creation, migrations, and transactions.
"""
import sqlite3
import os
import threading
from typing import Optional
from app.core.exceptions import DatabaseError

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    script TEXT NOT NULL,
    voice TEXT NOT NULL,
    speed REAL DEFAULT 1.0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_audio_path TEXT,
    duration REAL DEFAULT 0.0,
    word_count INTEGER DEFAULT 0,
    char_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'draft'
);

CREATE TABLE IF NOT EXISTS audio_history (
    id TEXT PRIMARY KEY,
    project_id TEXT,
    title TEXT NOT NULL,
    file_path TEXT NOT NULL,
    format TEXT NOT NULL,
    duration REAL DEFAULT 0.0,
    file_size_bytes INTEGER DEFAULT 0,
    voice_used TEXT NOT NULL,
    speed_used REAL DEFAULT 1.0,
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    text_content TEXT NOT NULL,
    audio_path TEXT,
    status TEXT DEFAULT 'pending',
    duration REAL DEFAULT 0.0,
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_projects_updated ON projects(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_audio_history_created ON audio_history(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_chunks_project ON chunks(project_id, chunk_index);
"""

class DatabaseManager:
    """Provides thread-local SQLite connections and manages migrations."""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._local = threading.local()
        self._init_db()

    def _init_db(self):
        """Initializes database schema."""
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
            
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.executescript(SCHEMA_SQL)
            conn.commit()

    def get_connection(self) -> sqlite3.Connection:
        """Returns a thread-local SQLite connection with dictionary row access."""
        if not hasattr(self._local, "conn") or self._local.conn is None:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            self._local.conn = conn
        return self._local.conn

    def close(self):
        """Closes the thread-local connection if open."""
        if hasattr(self._local, "conn") and self._local.conn is not None:
            try:
                self._local.conn.close()
            except Exception:
                pass
            self._local.conn = None
