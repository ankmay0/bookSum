"""The Celery app: its queue, its timetable, and the request ID that follows a job from the API to the logs."""

from typing import Any
from uuid import UUID

from celery import Celery
from celery.signals import beat_init, before_task_publish, setup_logging, task_prerun, worker_process_init

from app.core.config import get_settings
from app.core.logging import request_id
from app.core.logging import setup_logging as json_logging

TWO_HOURS = 7200

celery_app = Celery(
    "booksum", broker=get_settings().broker_url, include=["app.workers.tasks.jobs", "app.workers.tasks.outbox"]
)
celery_app.conf.update(
    task_ignore_result=True,  # PostgreSQL knows how every job is doing
    task_acks_late=True,  # a job of a worker that stopped goes to the next one
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=TWO_HOURS,
    task_time_limit=TWO_HOURS + 60,
    broker_transport_options={"visibility_timeout": TWO_HOURS + 600, "socket_timeout": 30},
    broker_connection_retry_on_startup=True,
    timezone="UTC",
    beat_schedule={
        "process-outbox": {"task": "process_outbox", "schedule": 60, "options": {"expires": 55}},
        "requeue-silent-jobs": {"task": "requeue_silent_jobs", "schedule": 60, "options": {"expires": 55}},
    },
)


def enqueue_job(job_id: UUID) -> None:
    """Call this only after the job is committed. If Redis is away, Beat finds the job later."""
    celery_app.send_task("run_job", args=[str(job_id)], retry=True, retry_policy={"max_retries": 2})


@setup_logging.connect
def logs_as_json(**_: Any) -> None:  # noqa: ANN401
    json_logging("booksum-worker")


@beat_init.connect
def beat_logs_as_json(**_: Any) -> None:  # noqa: ANN401
    json_logging("booksum-beat")


@before_task_publish.connect
def send_request_id(headers: dict[str, Any], **_: Any) -> None:  # noqa: ANN401
    headers["booksum_request_id"] = request_id.get()


@task_prerun.connect
def take_request_id(task_id: str, task: Any, **_: Any) -> None:  # noqa: ANN401
    request_id.set(getattr(task.request, "booksum_request_id", None) or task_id)


@worker_process_init.connect
def start_process(**_: Any) -> None:  # noqa: ANN401
    from app.core.observability import setup_tracing
    from app.providers.tracing import setup_langfuse

    setup_tracing("booksum-worker")
    setup_langfuse()
