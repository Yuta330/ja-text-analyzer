from pathlib import Path

from app.config import FILES_DIR


def upload_path(file_id: str) -> Path:
    return FILES_DIR / "uploads" / file_id


def result_path(job_id: str) -> Path:
    return FILES_DIR / "results" / f"{job_id}.jsonl"
