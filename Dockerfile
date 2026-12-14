# syntax=docker/dockerfile:1.7

# ---- Build stage: install Python dependencies into an isolated virtualenv ----
FROM python:3.12-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# ---- Runtime stage -----------------------------------------------------------
FROM python:3.12-slim AS runtime

LABEL org.opencontainers.image.title="SpendWise" \
      org.opencontainers.image.description="FastAPI expense tracker with a server-rendered UI" \
      org.opencontainers.image.source="https://github.com/your-github-user/spendwise"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8000

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY app ./app

# Non-root runtime user. /app/data is created here so Docker named volumes inherit
# the correct ownership on first mount (needed for the SQLite local setup).
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, sys, urllib.request; port = os.environ.get('PORT', '8000'); sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=4).status == 200 else 1)"

# Render injects $PORT (10000 by default); locally it falls back to 8000.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
