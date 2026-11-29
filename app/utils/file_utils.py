"""
File and system utility functions for VYROX Voice Studio.
"""
import os
import shutil
import string
import hashlib
from typing import Optional

def sanitize_filename(name: str) -> str:
    """Sanitizes a string to be safely used as a filename on Windows."""
    valid_chars = f"-_.() {string.ascii_letters}{string.digits}"
    cleaned = "".join(c for c in name if c in valid_chars)
    cleaned = cleaned.strip()
    return cleaned if cleaned else "unnamed_project"

def get_file_size_formatted(path: str) -> str:
    """Returns human-readable file size."""
    if not os.path.exists(path):
        return "0 KB"
    bytes_size = os.path.getsize(path)
    if bytes_size < 1024:
        return f"{bytes_size} B"
    elif bytes_size < 1024 * 1024:
        return f"{bytes_size / 1024:.1f} KB"
    else:
        return f"{bytes_size / (1024 * 1024):.1f} MB"

def format_duration(seconds: float) -> str:
    """Formats seconds into MM:SS or HH:MM:SS."""
    if seconds < 0:
        seconds = 0
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"

def calculate_checksum(file_path: str) -> str:
    """Computes SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            sha256.update(chunk)
    return sha256.hexdigest()

def check_disk_space(path: str, min_mb: int = 200) -> bool:
    """Checks if there is enough free disk space at path."""
    try:
        usage = shutil.disk_usage(path)
        free_mb = usage.free / (1024 * 1024)
        return free_mb >= min_mb
    except Exception:
        return True
