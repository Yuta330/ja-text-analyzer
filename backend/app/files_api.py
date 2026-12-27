"""ファイルとジョブのエンドポイント。"""

import logging
import re
import shutil
import uuid
from pathlib import PurePath
from typing import Annotated, Literal

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import db, readers, worker
from app.config import MAX_FILE_BYTES
from app.storage import result_path, upload_path

Encoding = Literal["utf-8", "cp932"]

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/v1")


class FileRegistered(BaseModel):
    file_id: str
    filename: str
    format: str
    size_bytes: int


class PreviewResponse(BaseModel):
    encoding: Encoding
    columns: list[str]
    rows: list[list[str]]


class JobRequest(BaseModel):
    file_id: str
    text_column: str | None = None
    encoding: Encoding | None = None


class JobAccepted(BaseModel):
    job_id: str
    status: str


class JobResponse(JobAccepted):
    done_rows: int
    total_rows: int | None
    error: str | None


def _find(session, model, id: str, message: str):
    record = session.get(model, id) if re.fullmatch("[0-9a-f]{32}", id) else None
    if record is None:
        raise HTTPException(404, message)
    return record


def _get_file(file_id: str) -> db.File:
    with db.Session() as session:
        return _find(session, db.File, file_id, "ファイルがありません")


def _get_job(job_id: str) -> db.Job:
    with db.Session() as session:
        return _find(session, db.Job, job_id, "ジョブがありません")


@router.post("/files", status_code=201, response_model=FileRegistered)
def post_file(file: Annotated[list[UploadFile], File()]) -> dict:
    if len(file) != 1:
        raise HTTPException(422, "ファイルは1つだけ送ってください")
    upload = file[0]
    filename = upload.filename or ""
    format = readers.FORMATS.get(PurePath(filename).suffix.lower())
    if format is None:
        raise HTTPException(415, "対応している形式は.txtと.csvです")
    if len(filename) > 255:
        raise HTTPException(422, "ファイル名は255文字以下にしてください")
    if upload.size > MAX_FILE_BYTES:
        raise HTTPException(413, f"ファイルは{MAX_FILE_BYTES}バイト以下にしてください")
    if upload.size == 0:
        raise HTTPException(422, "ファイルが空です")

    # 受信した内容は、大きければ一時ファイルに置かれている。少しずつ写す。
    file_id = uuid.uuid4().hex
    path = upload_path(file_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"filename": filename, "format": format, "size_bytes": upload.size}
    try:
        with path.open("wb") as out:
            shutil.copyfileobj(upload.file, out)
        with db.Session.begin() as session:
            session.add(db.File(id=file_id, **record))
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {"file_id": file_id, **record}


@router.get("/files/{file_id}/preview", response_model=PreviewResponse)
def get_preview(file_id: str, encoding: Encoding | None = None) -> dict:
    file = _get_file(file_id)
    path = upload_path(file.id)
    encoding = encoding or readers.detect_encoding(path)
    columns, rows = readers.preview(path, file.format, encoding)
    return {"encoding": encoding, "columns": columns, "rows": rows}


@router.post("/jobs", status_code=202, response_model=JobAccepted)
def post_job(body: JobRequest, response: Response) -> dict:
    file = _get_file(body.file_id)
    path = upload_path(file.id)
    encoding = body.encoding or readers.detect_encoding(path)
    column_index = None
    if file.format == "csv":
        if body.text_column is None:
            raise HTTPException(422, "CSVではtext_columnを指定してください")
        columns = readers.read_columns(path, encoding)
        if body.text_column not in columns:
            raise HTTPException(422, "text_columnに指定した列がありません")
        column_index = columns.index(body.text_column)

    job_id = uuid.uuid4().hex
    # 先にコミットし、workerが必ずジョブを見つけられるようにする。
    with db.Session.begin() as session:
        session.add(
            db.Job(id=job_id, file_id=file.id, column_index=column_index, encoding=encoding, status="queued")
        )
    try:
        worker.enqueue(job_id)
    except Exception:
        logger.exception("ジョブ %s をキューに入れられません", job_id)
        with db.Session.begin() as session:
            job = session.get(db.Job, job_id)
            job.status = "failed"
            job.error = "キューに接続できませんでした"
        raise HTTPException(503, "ジョブを受け付けられませんでした。時間をおいて試してください") from None
    response.headers["Location"] = f"/v1/jobs/{job_id}"
    return {"job_id": job_id, "status": "queued"}


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: str) -> dict:
    job = _get_job(job_id)
    return {
        "job_id": job.id,
        "status": job.status,
        "done_rows": job.done_rows,
        "total_rows": job.total_rows,
        "error": job.error,
    }


@router.get("/jobs/{job_id}/result")
def get_result(job_id: str) -> FileResponse:
    job = _get_job(job_id)
    if job.status != "succeeded":
        raise HTTPException(409, "ジョブが完了していません")
    return FileResponse(result_path(job.id), media_type="application/x-ndjson", filename=f"{job.id}.jsonl")
