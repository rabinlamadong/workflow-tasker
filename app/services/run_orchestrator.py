from __future__ import annotations

from app.api.deps import get_broker
from app.infrastructure.db.session import SessionLocal, init_db
from app.infrastructure.db.repositories import Repositories
from app.services.orchestrator_service import OrchestratorService, orchestrator_main
from app.services.template_resolver import TemplateResolver


def main() -> None:  # pragma: no cover
    init_db()
    broker = get_broker()
    session = SessionLocal()
    repos = Repositories(session)
    resolver = TemplateResolver(repos)
    orchestrator = OrchestratorService(repos, broker, resolver)
    try:
        orchestrator_main(orchestrator, broker)
    finally:
        session.close()


if __name__ == "__main__":  # pragma: no cover
    main()
