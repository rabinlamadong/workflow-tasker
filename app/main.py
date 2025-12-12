from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.api.routes_workflows import router as workflows_router
from app.config import get_settings
from app.infrastructure.broker.redis_broker import RedisBroker
from app.infrastructure.db.session import init_db
from app.logging_utils import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup
    setup_logging()
    log = logging.getLogger("app.main")
    settings = get_settings()
    # Initialize database schema (dev convenience; production via Alembic)
    init_db()
    # Optionally test broker connectivity (non-fatal if Redis not available yet)
    try:
        RedisBroker.from_url(settings.redis_url)
        log.info("Connected to Redis broker")
    except Exception as e:
        # Do not crash on startup if broker not available yet (e.g., orchestrator/worker handle it)
        log.warning("Redis broker not available yet: %s", e)
    log.info("API startup complete; ENV=%s LOG_LEVEL=%s", settings.env, settings.log_level)
    yield
    # Shutdown (nothing to cleanup thanks to scoped sessions)
    log.info("API shutdown")


app = FastAPI(title="Workflow Tasker", lifespan=lifespan)

# Routers
app.include_router(workflows_router)
