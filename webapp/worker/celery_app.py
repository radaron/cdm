import logging
from typing import Any

from celery import Celery
from celery.schedules import crontab
from celery.signals import after_setup_logger, after_setup_task_logger

from service.util.configuration import settings
from service.util.logger import configure_logging


@after_setup_logger.connect
@after_setup_task_logger.connect
def configure_worker_logging(logger: logging.Logger, **kwargs: Any) -> None:
    configure_logging()
    logger.setLevel(settings.log_level)


broker_url = f"redis://{settings.redis_host}:{settings.redis_port}/0"

app = Celery(
    "cdm_worker", broker=broker_url, backend=broker_url, include=["worker.tasks"]
)
app.conf.task_serializer = "json"
app.conf.result_serializer = "json"
app.conf.accept_content = ["json"]
app.conf.timezone = "UTC"

app.conf.beat_schedule = {
    "revoke-inactive-sessions-daily": {
        "task": "worker.tasks.revoke_inactive_sessions",
        "schedule": crontab(hour=4, minute=0),
    },
    "scan-wishlist-weekly": {
        "task": "worker.tasks.scan_all_wishlist",
        "schedule": crontab(hour=3, minute=0, day_of_week=5),
    },
}
