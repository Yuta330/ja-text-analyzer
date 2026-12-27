"""ジョブの実行。Celeryには依存させない。"""

import json
import logging
import time
import uuid
from dataclasses import asdict

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError

from app.db import Job, Session
from app.readers import InputError, iter_texts
from app.storage import result_path, upload_path
from app.tokenizer import tokenize

# workerが落ちるたびに同じジョブを実行し続けないための上限。
MAX_ATTEMPTS = 3
PROGRESS_INTERVAL = 1.0

logger = logging.getLogger(__name__)


def unfinished_job_ids() -> list[str]:
    with Session() as session:
        query = select(Job.id).where(Job.status.in_(["queued", "running"])).order_by(Job.created_at)
        return list(session.scalars(query))


def _update_running(job_id: str, **values) -> None:
    # 重複した実行が、先に終わった方の状態を上書きしないようにする。
    with Session.begin() as session:
        session.execute(update(Job).where(Job.id == job_id, Job.status == "running").values(**values))


def _remove_temporary_files(job_id: str) -> None:
    path = result_path(job_id)
    for temporary in path.parent.glob(f"{job_id}.*.tmp"):
        temporary.unlink(missing_ok=True)


def _start(job_id: str) -> tuple[str, str, int | None] | None:
    """ジョブをrunningにし、読み込みに必要な値を返す。実行しない場合はNoneを返す。"""
    with Session.begin() as session:
        job = session.get(Job, job_id, with_for_update=True)
        if job is None or job.status in ("succeeded", "failed"):
            return None
        if job.attempts < MAX_ATTEMPTS:
            job.attempts += 1
            job.status = "running"
            job.done_rows = 0
            return job.file_id, job.encoding, job.column_index
        job.status = "failed"
        job.error = "処理が繰り返し中断されました。1行が長すぎて、メモリが足りない可能性があります"
    _remove_temporary_files(job_id)
    return None


def run_job(job_id: str) -> None:
    started = _start(job_id)
    if started is None:
        return
    file_id, encoding, column_index = started
    source = upload_path(file_id)
    target = result_path(job_id)
    temporary = target.with_name(f"{job_id}.{uuid.uuid4().hex}.tmp")
    try:
        # 先に最後まで読み、行数を数えると同時に入力の誤りを見つける。
        total = sum(1 for _ in iter_texts(source, encoding, column_index))
        _update_running(job_id, total_rows=total)

        target.parent.mkdir(parents=True, exist_ok=True)
        reported = time.monotonic()
        with temporary.open("w", encoding="utf-8") as out:
            for row, text in enumerate(iter_texts(source, encoding, column_index), start=1):
                tokens = [asdict(token) for token in tokenize(text)]
                out.write(json.dumps({"row": row, "tokens": tokens}, ensure_ascii=False) + "\n")
                if time.monotonic() - reported >= PROGRESS_INTERVAL:
                    _update_running(job_id, done_rows=row)
                    reported = time.monotonic()
        temporary.replace(target)
        _update_running(job_id, status="succeeded", done_rows=total)
    except OperationalError:
        # DBに接続できない間は状態を書けない。呼び出し側で再試行する。
        raise
    except InputError as e:
        _update_running(job_id, status="failed", error=str(e))
    except Exception:
        logger.exception("ジョブ %s が失敗しました", job_id)
        _update_running(job_id, status="failed", error="解析中に予期しないエラーが起きました")
    _remove_temporary_files(job_id)
