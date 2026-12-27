from celery import Celery, bootsteps
from celery.exceptions import WorkerLostError
from celery.signals import task_retry, worker_process_init
from sqlalchemy.exc import OperationalError

from app.config import BROKER_URL
from app.db import engine
from app.jobs import JobBusy, record_crash, run_job, unfinished_job_ids

celery = Celery("worker", broker=BROKER_URL)
celery.conf.update(
    task_ignore_result=True,
    # 処理が終わってから受領を返し、workerの子プロセスが落ちたら再実行する。
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_retry_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    # キューに接続できないとき、APIの応答を長く待たせない。
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 5},
    task_publish_retry=False,
)


@celery.task(
    name="run_job",
    autoretry_for=(OperationalError, JobBusy),
    default_retry_delay=10,
    max_retries=None,
)
def run_job_task(job_id: str) -> None:
    run_job(job_id)


def enqueue(job_id: str) -> None:
    run_job_task.delay(job_id)


@celery.task(
    name="requeue_unfinished_jobs",
    autoretry_for=(OperationalError,),
    default_retry_delay=10,
    max_retries=None,
)
def requeue_unfinished_jobs() -> None:
    for job_id in unfinished_job_ids():
        enqueue(job_id)


class RequeueOnConnect(bootsteps.StartStopStep):
    """キューに接続するたびに、終わっていないジョブを入れ直す。

    状態の正はDB。workerの停止で途中になったジョブと、キューの再起動で消えたジョブを救う。
    重複して入っても、終わったジョブは実行されず、実行中のジョブは終わるまで待つ。
    """

    requires = ("celery.worker.consumer.tasks:Tasks",)

    def start(self, consumer) -> None:
        requeue_unfinished_jobs.apply_async(retry=True)


celery.steps["consumer"].add(RequeueOnConnect)


@worker_process_init.connect
def discard_inherited_connections(**_) -> None:
    engine.dispose(close=False)


@task_retry.connect(sender=run_job_task)
def record_worker_lost(request, reason, **_) -> None:
    # 子プロセスが落ちたときは、親プロセスがここを呼ぶ。DBの切断などによる再試行は数えない。
    if isinstance(reason.exc, WorkerLostError):
        record_crash(request.args[0])
