FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt


# Development: test tooling, the whole source tree (docker-compose.yml bind-mounts it over /app) and reload.
FROM base AS dev

ENV \
    # Bind mounts from Windows/macOS hosts don't deliver file events; poll instead.
    WATCHFILES_FORCE_POLLING=true

COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]


# Production (docker-compose.prod.yml): runtime dependencies and application code only, no root.
FROM base AS prod

RUN useradd --system --no-create-home app
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./
USER app

EXPOSE 8000
# Migrations are idempotent, so running them on every start keeps a single-instance deployment simple.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]
