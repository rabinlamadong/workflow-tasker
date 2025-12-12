PYTHON := python3
UVICORN := uvicorn

.PHONY: help install lint typecheck test run-api run-worker run-orchestrator docker-up docker-down docker-logs migrate upgrade downgrade

help:
	@echo "Common commands:"
	@echo "  make install            # install deps via poetry (or pip fallback)"
	@echo "  make lint               # run ruff"
	@echo "  make typecheck          # run mypy"
	@echo "  make test               # run pytest"
	@echo "  make run-api            # start FastAPI locally"
	@echo "  make run-worker         # start worker locally"
	@echo "  make run-orchestrator   # start orchestrator locally"
	@echo "  make docker-up          # build and run docker-compose"
	@echo "  make docker-down        # stop docker-compose"
	@echo "  make docker-logs        # tail docker logs"
	@echo "  make migrate            # create alembic migration (requires MSG=message)"
	@echo "  make upgrade            # alembic upgrade head"
	@echo "  make downgrade          # alembic downgrade -1"

install:
	@if command -v poetry >/dev/null 2>&1; then \
		poetry install; \
	else \
		$(PYTHON) -m pip install -U pip && $(PYTHON) -m pip install -r <(echo "fastapi uvicorn[standard] pydantic pydantic-settings SQLAlchemy psycopg[binary] alembic redis orjson pytest ruff mypy httpx pytest-asyncio"); \
	fi

lint:
	@if command -v poetry >/dev/null 2>&1; then \
		poetry run ruff check .; \
	else \
		ruff check .; \
	fi

typecheck:
	@if command -v poetry >/dev/null 2>&1; then \
		poetry run mypy app; \
	else \
		mypy app; \
	fi

test:
	@if command -v poetry >/dev/null 2>&1; then \
		poetry run pytest -q; \
	else \
		pytest -q; \
	fi

run-api:
	$(UVICORN) app.main:app --host 0.0.0.0 --port 8000 --reload

run-worker:
	$(PYTHON) -m app.worker.main

run-orchestrator:
	$(PYTHON) -m app.services.run_orchestrator

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down -v

docker-logs:
	docker compose logs -f --tail=200

alembic-cmd = alembic -c alembic.ini

migrate:
	@if [ -z "$(MSG)" ]; then echo "Usage: make migrate MSG=your_message" && exit 1; fi
	$(alembic-cmd) revision -m "$(MSG)" --autogenerate

upgrade:
	$(alembic-cmd) upgrade head

downgrade:
	$(alembic-cmd) downgrade -1
