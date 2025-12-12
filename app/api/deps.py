from __future__ import annotations

from functools import lru_cache
from typing import Generator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.infrastructure.db.session import SessionLocal
from app.infrastructure.broker.base import Broker
from app.infrastructure.broker.redis_broker import RedisBroker
from app.services.workflow_service import WorkflowService
from app.services.orchestrator_service import OrchestratorService
from app.services.template_resolver import TemplateResolver
from app.infrastructure.db.repositories import Repositories
from app.config import get_settings


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@lru_cache(maxsize=1)
def get_broker() -> Broker:
    # Prefer Pydantic settings; falls back to env in RedisBroker
    settings = get_settings()
    return RedisBroker.from_url(settings.redis_url)


def get_workflow_service(db: Session = Depends(get_db)) -> WorkflowService:  # type: ignore[valid-type]
    repos = Repositories(db)
    return WorkflowService(repos)


def get_orchestrator_service(db: Session = Depends(get_db)) -> OrchestratorService:  # type: ignore[valid-type]
    repos = Repositories(db)
    broker = get_broker()
    resolver = TemplateResolver(repos)
    return OrchestratorService(repos, broker, resolver)


# Wiring helpers no longer needed; routes use get_* directly
