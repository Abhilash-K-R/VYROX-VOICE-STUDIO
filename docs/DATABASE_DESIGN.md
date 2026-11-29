# DATABASE DESIGN — VYROX VOICE STUDIO

## 1. Storage Engine

VYROX Voice Studio uses an embedded **SQLite 3** database located at `data/history.db`.

To guarantee high responsiveness and concurrency:
- **Journal Mode**: `WAL` (Write-Ahead Logging) allows concurrent reads while writing.
- **Synchronous Mode**: `NORMAL` ensures high throughput on SSD storage.
- **Foreign Keys**: Enforced via `PRAGMA foreign_keys = ON;`.
- **Thread Safety**: Thread-local connection pool via Python's `threading.local()`.

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    PROJECTS ||--o{ CHUNKS : contains
    PROJECTS ||--o{ AUDIO_HISTORY : generates
    
    PROJECTS {
        string id PK
        string name
        string script
        string voice
        float speed
        string created_at
        string updated_at
        string last_audio_path
        float duration
        integer word_count
        integer char_count
        string status
    }

    AUDIO_HISTORY {
        string id PK
        string project_id FK
        string title
        string file_path
        string format
        float duration
        integer file_size_bytes
        string voice_used
        float speed_used
        string created_at
    }

    CHUNKS {
        string id PK
        string project_id FK
        integer chunk_index
        string text_content
        string audio_path
        string status
        float duration
        string created_at
    }
```

---

## 3. Schema Definitions

### 3.1 Table: `projects`
Stores YouTube script sessions and metadata.
- `id` (TEXT, PRIMARY KEY): UUID v4 identifier.
- `name` (TEXT, NOT NULL): User-defined project title.
- `script` (TEXT, NOT NULL): Complete script text.
- `voice` (TEXT, NOT NULL): Voice identifier (e.g. `af_bella`).
- `speed` (REAL, DEFAULT 1.0): Speaking rate multiplier.
- `created_at` (TEXT, ISO-8601): Project creation timestamp.
- `updated_at` (TEXT, ISO-8601): Last modification timestamp.
- `last_audio_path` (TEXT): Path to latest generated master audio file.
- `duration` (REAL): Duration of master audio in seconds.
- `word_count` (INTEGER): Number of words in script.
- `char_count` (INTEGER): Number of characters in script.
- `status` (TEXT): `draft`, `generating`, `completed`, or `failed`.

### 3.2 Table: `audio_history`
Maintains a log of all synthesized audio files.
- `id` (TEXT, PRIMARY KEY): UUID v4 identifier.
- `project_id` (TEXT, FOREIGN KEY): Associated project ID (NULL if standalone).
- `title` (TEXT, NOT NULL): Track title.
- `file_path` (TEXT, NOT NULL): Absolute path to audio file on disk.
- `format` (TEXT, NOT NULL): `wav` or `mp3`.
- `duration` (REAL): Audio duration in seconds.
- `file_size_bytes` (INTEGER): File size on disk.
- `voice_used` (TEXT): AI voice identifier used.
- `speed_used` (REAL): Speed factor used.
- `created_at` (TEXT, ISO-8601): Synthesis timestamp.

### 3.3 Table: `chunks`
Tracks individual sentence chunks during long script generation.
- `id` (TEXT, PRIMARY KEY): UUID v4 identifier.
- `project_id` (TEXT, FOREIGN KEY): Owning project.
- `chunk_index` (INTEGER): 0-indexed order of chunk in script.
- `text_content` (TEXT): Text segment synthesized in chunk.
- `audio_path` (TEXT): Temporary WAV chunk file path.
- `status` (TEXT): `pending`, `done`, or `failed`.
- `duration` (REAL): Chunk audio duration.
- `created_at` (TEXT, ISO-8601): Generation timestamp.
