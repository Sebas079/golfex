# syntax=docker/dockerfile:1.7
# Backend FastAPI GoFlex (multi-stage, usuario no root, healthcheck).
# Contexto de build: ./backend (ver docker-compose*.yml).
# Las migraciones se montan en /app/migrations desde el host en compose.
ARG PYTHON_VERSION=3.11.10

FROM python:${PYTHON_VERSION}-slim-bookworm AS builder
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY pyproject.toml ./pyproject.toml
COPY app ./app
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade "pip==24.2" "setuptools==75.1.0" "wheel==0.44.0" \
    && /opt/venv/bin/pip install --no-cache-dir .

FROM python:${PYTHON_VERSION}-slim-bookworm AS runtime
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --gid 10001 goflex \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin goflex

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
RUN mkdir -p /app/migrations && chown root:root /app/migrations

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import socket; s = socket.create_connection(('127.0.0.1', 8000), 2); s.close()"]

CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
