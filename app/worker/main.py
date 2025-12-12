from __future__ import annotations

import logging
import time
from typing import Any, Dict

from app.infrastructure.broker.base import WORKER_TASKS_CHANNEL, WORKFLOW_EVENTS_CHANNEL
from app.infrastructure.broker.redis_broker import RedisBroker
from app.infrastructure.db.session import SessionLocal, init_db
from app.infrastructure.db.repositories import Repositories
from app.schemas.common import ExecStatus
from .handlers import execute_handler
from app.config import get_settings
from app.logging_utils import setup_logging


def worker_main() -> None:
    setup_logging()
    log = logging.getLogger("worker")
    init_db()
    settings = get_settings()
    broker = RedisBroker.from_url(settings.redis_url)
    session = SessionLocal()
    repos = Repositories(session)
    log.info("Worker started. Redis=%s ENV=%s LOG_LEVEL=%s", settings.redis_url, settings.env, settings.log_level)
    try:
        for task in broker.subscribe(WORKER_TASKS_CHANNEL):
            if task.get("type") != "Task":
                continue
            execution_id = task.get("execution_id", "")
            node_id = task.get("node_id", "")
            handler = task.get("handler", "")
            config: Dict[str, Any] = task.get("config", {}) or {}
            log.info("Task received: exe=%s node=%s handler=%s", execution_id, node_id, handler)
            # Idempotent claim: only execute if transitioned from PENDING to RUNNING
            claimed = repos.atomic_update_node_status(
                execution_id, node_id, ExecStatus.PENDING, ExecStatus.RUNNING
            )
            if not claimed:
                log.info("Task duplicate or already running/completed: exe=%s node=%s", execution_id, node_id)
                continue

            try:
                t0 = time.time()
                output = execute_handler(handler, config)
                broker.publish(
                    WORKFLOW_EVENTS_CHANNEL,
                    {
                        "type": "NodeCompleted",
                        "execution_id": execution_id,
                        "node_id": node_id,
                        "output": output,
                    },
                )
                log.info(
                    "Task completed: exe=%s node=%s duration=%.3fs",
                    execution_id,
                    node_id,
                    time.time() - t0,
                )
            except Exception as e:  # pragma: no cover - best-effort
                log.exception("Task failed: exe=%s node=%s error=%s", execution_id, node_id, e)
                broker.publish(
                    WORKFLOW_EVENTS_CHANNEL,
                    {
                        "type": "NodeFailed",
                        "execution_id": execution_id,
                        "node_id": node_id,
                        "error": str(e),
                    },
                )
    finally:
        session.close()
        log.info("Worker shutdown")


if __name__ == "__main__":  # pragma: no cover
    worker_main()
