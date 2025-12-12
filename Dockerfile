FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*

COPY README.md ./
COPY app ./app

# Install latest runtime deps directly to avoid build backend tooling
RUN pip install --upgrade pip \
    && pip install --upgrade \
        fastapi \
        "uvicorn[standard]" \
        pydantic \
        pydantic-settings \
        SQLAlchemy \
        "psycopg[binary]" \
        alembic \
        redis \
        orjson

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
