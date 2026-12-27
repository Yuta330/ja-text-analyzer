from celery import Celery
from celery.signals import worker_process_init, worker_ready
from sqlalchemy.exc import OperationalError

from app.config import BROKER_URL
from app.db import engine
from app.jobs import run_job, unfinished_job_ids

celery = Celery("worker", broker=BROKER_URL)
celery.conf.update(
    task_ignore_result=True,
    # 処理が終わってから受領を返し、workerの子プロセスが落ちたら再実行する。
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    # キューに接続できないとき、APIの応答を長く待たせない。
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 5},
    task_publish_retry=False,
)


@celery.task(
    name="run_job",
    autoretry_for=(OperationalError,),
    default_retry_delay=10,
    max_retries=None,
)
def run_job_task(job_id: str) -> None:
    run_job(job_id)


def enqueue(job_id: str) -> None:
    run_job_task.delay(job_id)


@worker_process_init.connect
def discard_inherited_connections(**_) -> None:
    engine.dispose(close=False)


@worker_ready.connect
def requeue_unfinished_jobs(**_) -> None:
    # 状態の正はDB。前回の停止で途中になったジョブや、キューから消えたジョブを入れ直す。
    # キューに残っていて重複しても、終わったジョブは実行されない。
    for job_id in unfinished_job_ids():
        enqueue(job_id)
