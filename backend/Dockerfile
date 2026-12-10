FROM ghcr.io/astral-sh/uv:0.13.13 AS uv
FROM python:3.14-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    uv sync --locked --no-dev --no-cache
COPY argent ./argent
COPY alembic.ini ./
COPY migrations ./migrations

RUN useradd --system argent && mkdir /var/lib/argent-staging && chown argent /var/lib/argent-staging
USER argent
EXPOSE 8000
CMD ["uvicorn", "argent.main:create_app", "--factory", "--host", "0.0.0.0", "--no-access-log"]
